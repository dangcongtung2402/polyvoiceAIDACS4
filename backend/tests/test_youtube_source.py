import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core.config import Settings
from app.services.video_source import (
    ProtectedSourceError,
    SourceLimitExceededError,
    SourceUnavailableError,
)
from app.services.video_source.youtube import YouTubeSourceProvider


class FakeYoutubeDL:
    instances = []
    info = {}
    download_error = None

    def __init__(self, options):
        self.options = options
        self.download_flags = []
        type(self).instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def extract_info(self, _url, download=False):
        self.download_flags.append(download)
        if self.download_error:
            raise self.download_error
        if download:
            hook = self.options["progress_hooks"][0]
            hook({"status": "downloading", "downloaded_bytes": 25, "total_bytes": 100})
        return dict(self.info)


def public_info(**updates):
    info = {
        "id": "dQw4w9WgXcQ",
        "title": "Public test video",
        "webpage_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "duration": 30,
        "thumbnail": "https://i.ytimg.com/vi/test/hqdefault.jpg",
        "availability": "public",
        "live_status": "not_live",
        "age_limit": 0,
        "filesize_approx": 1000,
        "formats": [
            {"vcodec": "avc1", "acodec": "none"},
            {"vcodec": "none", "acodec": "mp4a"},
        ],
    }
    info.update(updates)
    return info


class YouTubeSourceProviderTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        FakeYoutubeDL.instances.clear()
        FakeYoutubeDL.info = public_info()
        FakeYoutubeDL.download_error = None
        self.temp = tempfile.TemporaryDirectory()
        self.settings = Settings(
            _env_file=None,
            STORAGE_ROOT=Path(self.temp.name),
            MAX_VIDEO_SIZE_BYTES=2048,
            MAX_VIDEO_DURATION_SECONDS=60,
        )
        self.provider = YouTubeSourceProvider(
            self.settings,
            ydl_factory=FakeYoutubeDL,
        )
        self.validated = patch(
            "app.services.video_source.youtube.validate_public_youtube_url"
        )
        validator = self.validated.start()
        validator.return_value.canonical_url = (
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        )
        validator.return_value.provider_id = "dQw4w9WgXcQ"
        validator.return_value.source_type = "youtube"
        validator.return_value.source_platform = "YouTube"

    def tearDown(self):
        self.validated.stop()
        self.temp.cleanup()

    async def test_analysis_is_metadata_only_and_hardened(self):
        metadata = await self.provider.analyze("https://youtu.be/dQw4w9WgXcQ")
        instance = FakeYoutubeDL.instances[-1]
        self.assertEqual(instance.download_flags, [False])
        self.assertEqual(metadata.title, "Public test video")
        self.assertTrue(metadata.has_video)
        self.assertTrue(metadata.has_audio)
        options = instance.options
        self.assertTrue(options["noplaylist"])
        self.assertTrue(options["ignoreconfig"])
        self.assertFalse(options["usenetrc"])
        self.assertFalse(options["writesubtitles"])
        self.assertFalse(options["writeautomaticsub"])
        self.assertNotIn("cookiefile", options)
        self.assertNotIn("proxy", options)
        self.assertEqual(options["js_runtimes"], {"node": {}})

    async def test_rejects_unusable_or_over_limit_metadata(self):
        cases = [
            (public_info(_type="playlist", entries=[{}]), SourceUnavailableError),
            (public_info(is_live=True), SourceUnavailableError),
            (public_info(availability="private"), ProtectedSourceError),
            (public_info(age_limit=18), ProtectedSourceError),
            (public_info(duration=61), SourceLimitExceededError),
            (public_info(filesize_approx=2049), SourceLimitExceededError),
            (
                public_info(formats=[{"vcodec": "none", "acodec": "mp4a"}]),
                SourceUnavailableError,
            ),
            (
                public_info(formats=[{"vcodec": "avc1", "acodec": "none"}]),
                SourceUnavailableError,
            ),
        ]
        for info, error_type in cases:
            FakeYoutubeDL.info = info
            with self.subTest(info=info), self.assertRaises(error_type):
                await self.provider.analyze("https://youtu.be/dQw4w9WgXcQ")

    async def test_acquire_reports_real_progress_and_returns_merged_path(self):
        destination = Path(self.temp.name) / "video"
        destination.mkdir()
        output = destination / "source.mp4"
        output.write_bytes(b"x" * 100)
        FakeYoutubeDL.info = public_info(
            requested_downloads=[{"filepath": str(output)}],
        )
        updates = []
        acquired = await self.provider.acquire(
            "https://youtu.be/dQw4w9WgXcQ",
            destination,
            updates.append,
        )
        self.assertEqual(acquired.path, output)
        self.assertEqual(acquired.size, 100)
        self.assertEqual(updates[-1].percent, 25)
        self.assertEqual(FakeYoutubeDL.instances[-1].download_flags, [True])

    async def test_acquire_cleans_partial_files_on_failure(self):
        destination = Path(self.temp.name) / "failed"
        destination.mkdir()
        (destination / "source.mp4.part").write_bytes(b"partial")
        FakeYoutubeDL.download_error = RuntimeError("private diagnostics")
        with self.assertRaises(SourceUnavailableError):
            await self.provider.acquire(
                "https://youtu.be/dQw4w9WgXcQ", destination
            )
        self.assertEqual(list(destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
