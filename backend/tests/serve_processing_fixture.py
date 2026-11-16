"""Temporary browser QA: rejection -> status read -> successful cached retry.

No real DB/media/cloud changes; outputs of this fixture are not AI results.
Run from backend: .venv/Scripts/python.exe tests/serve_processing_fixture.py
"""
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings

settings.CORS_ORIGINS = 'http://127.0.0.1:5176'
from app.api.dependencies import get_processing_service, get_tts_service, get_voice_service
from app.core.exceptions import ServiceConfigurationError
from app.core.security import hash_password
from app.main import app
from app.models import User, Video
from test_processing_retry_api import ProcessingRetryAPITests


def main():
    case = ProcessingRetryAPITests()
    case.setUp()
    service = app.dependency_overrides[get_processing_service]()

    class FixtureVoices:
        async def list_voices(self, language=None):
            return []

    class FixturePreview:
        async def create_preview(self, **kwargs):
            raise ServiceConfigurationError('QA fixture không gọi Azure Speech')

    app.dependency_overrides[get_voice_service] = FixtureVoices
    app.dependency_overrides[get_tts_service] = FixturePreview

    class RejectOnce:
        rejected = False
        status_response = staticmethod(service.status_response)

        def queue(self, *args, **kwargs):
            if not self.rejected:
                self.rejected = True
                raise ServiceConfigurationError('QA: thử lại bị từ chối lần đầu')
            return service.queue(*args, **kwargs)

        async def run(self, *args, **kwargs):
            return await service.run(*args, **kwargs)

    wrapper = RejectOnce()
    app.dependency_overrides[get_processing_service] = lambda: wrapper
    with case.Session() as db:
        user = db.get(User, case.owner.id)
        user.password_hash = hash_password('UI-test-password-2026')
        video = db.get(Video, case.video_id)
        video.title = 'QA — kiểm tra thử lại, không phải kết quả AI'
        video.overall_progress = 100  # Legacy failed job shown as 48% by the UI.
        video.current_step = 'Xử lý thất bại'
        video.target_languages[0].progress = 5
        video.target_languages[0].current_step = 'Xử lý thất bại'
        video.target_languages[0].error_message = 'Azure Translator HTTP 502 Bad Gateway — QA fixture'
        db.commit()
    print(f'QA processing URL: /processing/{case.video_id}', flush=True)
    try:
        uvicorn.run(app, host='127.0.0.1', port=8007, log_level='warning')
    finally:
        case.tearDown()


if __name__ == '__main__':
    main()
