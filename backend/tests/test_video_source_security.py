import socket
import unittest
from unittest.mock import patch

from app.services.video_source.url_security import validate_public_youtube_url
from app.services.video_source.base import InvalidSourceUrlError


PUBLIC_DNS = [
    (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("142.250.72.206", 443)),
]


class PublicYouTubeUrlSecurityTests(unittest.TestCase):
    @patch("app.services.video_source.url_security.socket.getaddrinfo", return_value=PUBLIC_DNS)
    def test_canonicalizes_supported_watch_and_short_urls(self, _dns):
        cases = {
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ&utm_source=test#part": (
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
            ),
            "https://youtu.be/dQw4w9WgXcQ?t=20": (
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
            ),
            "https://m.youtube.com/shorts/dQw4w9WgXcQ": (
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
            ),
        }
        for raw, canonical in cases.items():
            with self.subTest(raw=raw):
                validated = validate_public_youtube_url(raw)
                self.assertEqual(validated.canonical_url, canonical)
                self.assertEqual(validated.provider_id, "dQw4w9WgXcQ")
                self.assertEqual(validated.source_type, "youtube")

    @patch("app.services.video_source.url_security.socket.getaddrinfo", return_value=PUBLIC_DNS)
    def test_rejects_malformed_or_unsupported_urls(self, _dns):
        invalid = [
            "",
            "not a url",
            "file:///etc/passwd",
            "ftp://youtube.com/video",
            "data:text/plain,hello",
            "javascript:alert(1)",
            "https://user:pass@youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtube.com:8443/watch?v=dQw4w9WgXcQ",
            "https://youtube.com.evil.test/watch?v=dQw4w9WgXcQ",
            "https://evil-youtube.com/watch?v=dQw4w9WgXcQ",
            "https://localhost/watch?v=dQw4w9WgXcQ",
            "https://127.0.0.1/watch?v=dQw4w9WgXcQ",
            "https://[::1]/watch?v=dQw4w9WgXcQ",
            "https://2130706433/watch?v=dQw4w9WgXcQ",
            "https://0x7f000001/watch?v=dQw4w9WgXcQ",
            "https://017700000001/watch?v=dQw4w9WgXcQ",
            "https://www.youtube.com/playlist?list=PL123",
            "https://www.youtube.com/watch?v=bad id",
        ]
        for raw in invalid:
            with self.subTest(raw=raw), self.assertRaises(InvalidSourceUrlError):
                validate_public_youtube_url(raw)

    def test_rejects_any_non_global_dns_result(self):
        unsafe_addresses = [
            "127.0.0.1",
            "10.0.0.1",
            "169.254.1.1",
            "224.0.0.1",
            "192.0.2.1",
            "0.0.0.0",
            "::1",
            "fe80::1",
            "fc00::1",
        ]
        for address in unsafe_addresses:
            family = socket.AF_INET6 if ":" in address else socket.AF_INET
            answer = [(family, socket.SOCK_STREAM, 6, "", (address, 443))]
            with self.subTest(address=address), patch(
                "app.services.video_source.url_security.socket.getaddrinfo",
                return_value=answer,
            ), self.assertRaises(InvalidSourceUrlError):
                validate_public_youtube_url(
                    "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
                )

    def test_rejects_mixed_public_and_private_dns_results(self):
        mixed = PUBLIC_DNS + [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))
        ]
        with patch(
            "app.services.video_source.url_security.socket.getaddrinfo",
            return_value=mixed,
        ), self.assertRaises(InvalidSourceUrlError):
            validate_public_youtube_url(
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
            )


if __name__ == "__main__":
    unittest.main()
