"""Isolated browser QA fixture, not demo data or a production AI implementation.

Run from backend: python -m tests.serve_browser_fixture (or PYTHONPATH=. python tests/serve_browser_fixture.py).
The generated users/media/database are confined to a temporary directory; no real user data is touched.
"""
import asyncio
import tempfile
from pathlib import Path

import uvicorn
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.models import AudioTrack, SubtitleTrack, User, Video
from app.network.application import NetworkApplication
from app.network.tcp_server import TCPServer
from app.network.udp_discovery import DiscoveryProtocol
from app.network.udp_sync import PlaybackSyncProtocol
from app.services.media import FFmpegService
from app.services.subtitle_service import SubtitleSegment, SubtitleService


async def main():
    settings.CORS_ORIGINS = 'http://127.0.0.1:5174,http://localhost:5174'
    settings.NETWORK_STATUS_HOST = '127.0.0.1'
    settings.NETWORK_TCP_PORT = 5008
    settings.NETWORK_DISCOVERY_PORT = 5009
    settings.NETWORK_SYNC_PORT = 5010
    from app.main import app
    import app.main as main_module
    with tempfile.TemporaryDirectory(dir=settings.STORAGE_ROOT, prefix='browser-fixture-') as directory:
        root = Path(directory)
        engine = create_engine(f'sqlite:///{(root / "qa.db").as_posix()}', connect_args={'check_same_thread': False})
        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine, expire_on_commit=False)
        main_module.engine = engine
        def override_db():
            with Session() as db:
                yield db
        app.dependency_overrides[get_db] = override_db
        sample = root / 'video.mp4'
        process = await asyncio.create_subprocess_exec(settings.FFMPEG_PATH, '-y', '-f', 'lavfi', '-i',
            'color=c=0x1e293b:s=640x360:r=10:d=30', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=30',
            '-shortest', '-c:v', 'libx264', '-c:a', 'aac', str(sample),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        if await process.wait() != 0:
            raise RuntimeError('Could not generate browser test media')
        subtitles = SubtitleService(FFmpegService(settings))
        tracks = []
        for language, text in [('ja', 'これはブラウザーのテストです。'), ('vi', 'Đây là mẫu kiểm tra giao diện, không phải kết quả AI.')]:
            exported = await subtitles.generate(segments=[SubtitleSegment(0, 30, text)],
                language_code=language, output_directory=root / 'subtitles')
            tracks.append(SubtitleTrack(language_code=language, is_original=language == 'ja',
                srt_path=str(exported.srt_path), vtt_path=str(exported.vtt_path), status='ready'))
        with Session() as db:
            host = User(email='host@browser.test', display_name='QA Host', password_hash=hash_password('UI-test-password-2026'))
            guest = User(email='guest@browser.test', display_name='QA Guest', password_hash=hash_password('UI-test-password-2026'))
            db.add_all([host, guest]); db.flush()
            video = Video(user_id=host.id, title='Browser QA fixture — synthetic video',
                original_filename='video.mp4', source_path=str(sample), source_language='ja',
                detected_language='ja', duration_seconds=30, file_size=sample.stat().st_size,
                width=640, height=360, status='completed', overall_progress=100)
            video.audio_tracks.append(AudioTrack(language_code='ja', is_original=True, video_path=str(sample), status='ready'))
            video.subtitle_tracks.extend(tracks)
            db.add(video); db.commit()
        application = NetworkApplication(settings, session_factory=Session)
        tcp = TCPServer('127.0.0.1', 5008, authenticate=application.authenticate,
            handler=application.handle, on_disconnect=application.on_disconnect)
        await tcp.start()
        loop = asyncio.get_running_loop()
        discovery, _ = await loop.create_datagram_endpoint(lambda: DiscoveryProtocol(
            advertised_host='127.0.0.1', tcp_port=5008, https_port=8443, udp_port=5010), local_addr=('127.0.0.1', 5009))
        async def apply(session, value):
            return await application.apply_udp(session, value, tcp)
        transport, sync = await loop.create_datagram_endpoint(lambda: PlaybackSyncProtocol(
            session_lookup=tcp.session, on_packet=apply), local_addr=('127.0.0.1', 5010))
        application.playback_broadcast = sync.broadcast
        try:
            await uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=8000, log_level='warning')).serve()
        finally:
            sync.close(); transport.close(); discovery.close()
            await tcp.stop()
            app.dependency_overrides.clear(); engine.dispose()


if __name__ == '__main__':
    asyncio.run(main())
