import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
from app.core.config import settings
from app.main import app
from app.utils.file_utils import media_url


class MediaAccessTests(unittest.TestCase):
    def test_only_signed_media_urls_work_and_range_requests_survive(self):
        with tempfile.TemporaryDirectory(dir=settings.STORAGE_ROOT, prefix='media-access-test-') as directory:
            file = Path(directory) / 'sample.mp4'
            file.write_bytes(b'0123456789')
            signed = media_url(file)
            path = urlsplit(signed).path
            with TestClient(app) as client:
                self.assertEqual(client.get(path).status_code, 403)
                self.assertEqual(client.get(signed).content, b'0123456789')
                response = client.get(signed, headers={'Range': 'bytes=2-5'})
                self.assertEqual(response.status_code, 206)
                self.assertEqual(response.content, b'2345')
                self.assertEqual(client.get(signed.replace('sample.mp4', 'other.mp4')).status_code, 403)
                query = parse_qs(urlsplit(signed).query)
                expired = f"{path}?expires={int(time.time()) - 1}&signature={query['signature'][0]}"
                self.assertEqual(client.get(expired).status_code, 403)
