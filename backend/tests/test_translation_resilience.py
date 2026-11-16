import asyncio
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from app.core.config import Settings
from app.core.exceptions import TranslationProviderError
from app.services.translation import AzureTranslatorProvider


class AzureTranslationTransportTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.requests = 0
        self.failures = 0
        self.failure_status = 502
        self.delay_first = 0
        self.received = []
        case = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers.get('Content-Length', '0'))))
                case.received.append((self.path, payload))
                inputs = payload['inputs'] if isinstance(payload, dict) else payload
                case.requests += 1
                index = case.requests
                if index == 1 and case.delay_first:
                    time.sleep(case.delay_first)
                failed = index <= case.failures
                results = [{'translations': [{'text': '你好', 'to': 'zh-Hans'}]} for _ in inputs]
                response = {'error': {'code': case.failure_status, 'message': 'Gateway unavailable'}} if failed else (
                    {'value': results} if isinstance(payload, dict) else results
                )
                body = json.dumps(response).encode('utf-8')
                self.send_response(case.failure_status if failed else 200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass  # The timeout test deliberately closes the first socket.

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.settings = Settings(
            _env_file=None,
            AZURE_TRANSLATOR_KEY='test-key',
            AZURE_TRANSLATOR_REGION='test-region',
            AZURE_TRANSLATOR_ENDPOINT=f'http://127.0.0.1:{self.server.server_port}',
            AZURE_MAX_RETRIES=2,
            AZURE_RETRY_BASE_SECONDS=0,
            AZURE_TRANSLATOR_READ_TIMEOUT_SECONDS=0.2,
        )
        self.provider = AzureTranslatorProvider(self.settings)
        # Exercise production client construction and real HTTP serialization.
        self.client = self.provider._get_client()

    def tearDown(self):
        self.client.close()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    async def test_persistent_503_has_three_wire_attempts_not_nested_sdk_retries(self):
        self.failures = 100
        self.failure_status = 503
        with self.assertRaises(TranslationProviderError):
            await self.provider.translate('Hello', 'en', 'zh-Hans')
        self.assertEqual(self.requests, 3)

    async def test_video_sized_batch_uses_v3_array_contract_not_the_new_api(self):
        texts = [f'Xin chào, đây là đoạn kiểm tra {index}.' for index in range(119)]
        result = await self.provider.translate_batch(texts, 'vi', 'zh-Hans')
        self.assertEqual(result, ['你好'] * 119)
        self.assertEqual(self.requests, 1)
        path, payload = self.received[0]
        url = urlsplit(path)
        self.assertEqual(url.path, '/translate')
        self.assertEqual(parse_qs(url.query)['api-version'], ['3.0'])
        self.assertEqual(parse_qs(url.query)['from'], ['vi'])
        self.assertEqual(parse_qs(url.query)['to'], ['zh-Hans'])
        self.assertIsInstance(payload, list)
        self.assertEqual([item.get('text', item.get('Text')) for item in payload], texts)

    async def test_one_502_recovers_without_losing_the_translation(self):
        self.failures = 1
        result = await self.provider.translate('Hello', 'en', 'zh-Hans')
        self.assertEqual(result, '你好')
        self.assertEqual(self.requests, 2)

    async def test_read_timeout_retries_a_slow_socket_instead_of_waiting_for_it(self):
        self.delay_first = 1
        result = await self.provider.translate('Hello', 'en', 'zh-Hans')
        self.assertEqual(result, '你好')
        self.assertEqual(self.requests, 2)

