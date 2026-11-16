import asyncio
import shutil
import ssl
import subprocess
import tempfile
import unittest
from pathlib import Path

from app.core.config import Settings
from app.network.protocol import encode_frame
from app.network.tcp_server import TCPServer
from app.network.tls import client_tls_context, server_tls_context
from test_network_transport import read_frame


OPENSSL = shutil.which('openssl') or ('C:/Program Files/Git/usr/bin/openssl.exe'
    if Path('C:/Program Files/Git/usr/bin/openssl.exe').is_file() else None)


@unittest.skipUnless(OPENSSL, 'OpenSSL is required for the temporary TLS fixture')
class NetworkTLSTests(unittest.IsolatedAsyncioTestCase):
    async def test_raw_tcp_tls_auth_and_certificate_validation(self):
        with tempfile.TemporaryDirectory(prefix='polyvoice-tls-test-') as directory:
            cert, key = Path(directory) / 'cert.pem', Path(directory) / 'key.pem'
            subprocess.run([OPENSSL, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                '-keyout', str(key), '-out', str(cert), '-subj', '/CN=localhost',
                '-addext', 'subjectAltName=DNS:localhost,IP:127.0.0.1'], check=True, capture_output=True)
            configuration = Settings(_env_file=None, NETWORK_TLS_ENABLED=True,
                NETWORK_TLS_CERT_FILE=str(cert), NETWORK_TLS_KEY_FILE=str(key), NETWORK_TLS_CA_FILE=str(cert))
            async def handle(session, envelope, server):
                await server.send(session.id, {'version': 1, 'type': 'PONG', 'payload': {}})
            server = TCPServer('127.0.0.1', 0, authenticate=lambda token: 'user' if token == 'valid' else None,
                handler=handle, ssl_context=server_tls_context(configuration))
            await server.start()
            try:
                with self.assertRaises(ssl.SSLCertVerificationError):
                    await asyncio.open_connection('127.0.0.1', server.port,
                        ssl=ssl.create_default_context(), server_hostname='localhost')
                reader, writer = await asyncio.open_connection('127.0.0.1', server.port,
                    ssl=client_tls_context(configuration), server_hostname='localhost')
                self.assertIsNotNone(writer.get_extra_info('ssl_object'))
                writer.write(encode_frame({'version': 1, 'type': 'AUTH', 'payload': {'token': 'valid'}}))
                await writer.drain()
                self.assertEqual((await read_frame(reader))['type'], 'AUTH_OK')
                writer.close(); await writer.wait_closed()
            finally:
                await server.stop()
