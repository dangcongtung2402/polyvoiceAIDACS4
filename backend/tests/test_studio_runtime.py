"""Opt-in socket smoke test of the actual Studio launcher, isolated from user data."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import AudioTrack, TranscriptSegmentModel, Video


@unittest.skipUnless(os.environ.get("POLYVOICE_RUN_STUDIO_SMOKE") == "1", "Opt-in real socket smoke test")
class StudioRuntimeTests(unittest.TestCase):
    def test_real_ports_demo_login_signed_media_discovery_and_two_peer_controls(self):
        from websockets.sync.client import connect
        # Never replace a user's running service.
        for port in (8000, 8765):
            with socket.socket() as probe:
                try:
                    probe.bind(("127.0.0.1", port))
                except OSError:
                    self.skipTest(f"Port {port} is already occupied")
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            try: probe.bind(("127.0.0.1", 41234))
            except OSError: self.skipTest("UDP 41234 is already occupied")
        with tempfile.TemporaryDirectory(prefix="polyvoice-studio-runtime-") as directory:
            root = Path(directory)
            database_url = f"sqlite:///{root / 'test.db'}"
            environment = {**os.environ, "POLYVOICE_ENV_FILE": str(root / "missing.env"),
                "DATABASE_URL": database_url, "STORAGE_ROOT": str(root), "APP_ENV": "development",
                "SECRET_KEY": "isolated-studio-smoke-secret", "DEMO_ACCOUNTS_ENABLED": "true", "N8N_ENABLED": "false",
                "NETWORK_HOST": "127.0.0.1", "NETWORK_STATUS_HOST": "127.0.0.1", "WATCH_ROOM_PORT": "8765",
                "LAN_DISCOVERY_PORT": "41234", "WATCH_ROOM_SHARED_CONTROLS": "true",
                "AZURE_TRANSLATOR_KEY": "", "AZURE_SPEECH_KEY": "", "LLM_API_KEY": ""}
            backend = Path(__file__).resolve().parents[1]
            def api(method, route, body=None, token=None):
                headers = {"Content-Type": "application/json"}
                if token: headers["Authorization"] = "Bearer " + token
                request = Request("http://127.0.0.1:8000" + route, method=method,
                    data=None if body is None else json.dumps(body).encode(), headers=headers)
                with urlopen(request, timeout=5) as response:
                    return json.load(response)
            with (root / "server.log").open("w+", encoding="utf-8") as log:
                process = subprocess.Popen([sys.executable, "-B", "studio_server.py"], cwd=backend,
                    env=environment, stdout=log, stderr=log,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
                engine = None
                try:
                    deadline = time.monotonic() + 25
                    while True:
                        try:
                            health = api("GET", "/api/health")
                            if health["websocket"]["status"] == "connected" and health["udp"]["status"] == "connected": break
                        except (URLError, OSError): pass
                        if process.poll() is not None or time.monotonic() > deadline:
                            log.flush(); log.seek(0); self.fail("Studio startup failed: " + log.read()[-4000:])
                        time.sleep(0.2)
                    self.assertEqual(health["database"]["engine"], "sqlite")
                    owner = api("POST", "/api/v1/auth/login", {"email": "anhnp.24it@vku.udn.vn", "password": "123456"})
                    guest = api("POST", "/api/v1/auth/login", {"email": "tungdc.24it@vku.udn.vn", "password": "123456"})
                    media = root / "outputs" / "fixture.mp4"
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=160x120:d=3",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-c:v", "libx264", "-c:a", "aac", str(media)], check=True)
                    engine = create_engine(database_url)
                    with Session(engine) as db:
                        video = Video(user_id=uuid.UUID(owner["user"]["id"]), title="Isolated socket fixture", original_filename="fixture.mp4",
                            source_path=str(media), source_language="vi", detected_language="vi", duration_seconds=3, status="completed")
                        video.audio_tracks.append(AudioTrack(language_code="vi", is_original=True, video_path=str(media), status="ready"))
                        video.transcript_segments.append(TranscriptSegmentModel(segment_index=1, start_time=0, end_time=2, text="Fixture transcript"))
                        db.add(video); db.commit(); video_id = str(video.id)
                    self.assertEqual(api("GET", "/api/v1/users/me/statistics", token=owner["access_token"])["video_count"], 1)
                    self.assertEqual(api("GET", "/api/v1/users/me/statistics", token=guest["access_token"])["video_count"], 0)
                    room = api("POST", "/api/v1/rooms", {"name": "Isolated smoke room", "video_id": video_id}, owner["access_token"])
                    self.assertEqual(len(room["code"]), 6)
                    api("POST", "/api/v1/rooms/join", {"code": room["code"]}, guest["access_token"])
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                        udp.settimeout(2); udp.sendto(b"POLYVOICE_DISCOVER_V1", ("127.0.0.1", 41234))
                        discovered = json.loads(udp.recvfrom(8192)[0])
                    self.assertIn(room["code"], [r["code"] for r in discovered["rooms"]])
                    uri = "ws://127.0.0.1:8765/api/v1/ws/rooms/" + room["id"]
                    def send(client, kind, payload):
                        client.send(json.dumps({"type": kind, "roomId": room["id"], "payload": payload, "sentAt": time.time() * 1000}))
                    def receive(client): return json.loads(client.recv(timeout=3))
                    with connect(uri) as host:
                        send(host, "AUTH", {"token": owner["access_token"]})
                        self.assertEqual(receive(host)["type"], "ROOM_STATE"); receive(host)
                        with connect(uri) as member:
                            send(member, "AUTH", {"token": guest["access_token"]})
                            receive(member); receive(member); receive(host)
                            send(member, "PLAY", {"position": 0.5})
                            self.assertEqual(receive(host)["type"], "PLAY")
                            self.assertTrue(receive(member)["payload"]["playing"])
                            send(host, "SEEK", {"position": 2})
                            receive(host); self.assertEqual(receive(member)["payload"]["position"], 2)
                            send(member, "PAUSE", {"position": 2.1})
                            self.assertFalse(receive(host)["payload"]["playing"]); receive(member)
                            send(member, "CHAT", {"message": "Socket fixture message"})
                            self.assertEqual(receive(host)["payload"]["message"], "Socket fixture message"); receive(member)
                            result = api("GET", f'/api/v1/rooms/{room["id"]}/video', token=guest["access_token"])
                            signed = result["audio_tracks"][0]["video_url"]
                            request = Request("http://127.0.0.1:8000" + signed, headers={"Range": "bytes=0-31"})
                            with urlopen(request, timeout=3) as response:
                                self.assertEqual(response.status, 206); self.assertEqual(len(response.read()), 32)
                            with self.assertRaises(HTTPError) as denied:
                                urlopen("http://127.0.0.1:8000" + signed.split("?", 1)[0], timeout=3)
                            self.assertEqual(denied.exception.code, 403)
                    with self.assertRaises(HTTPError) as denied:
                        api("GET", f"/api/v1/videos/{video_id}/transcript", token=guest["access_token"])
                    self.assertEqual(denied.exception.code, 404)
                finally:
                    process.terminate()
                    try: process.wait(timeout=10)
                    except subprocess.TimeoutExpired: process.kill(); process.wait(timeout=5)
                    if engine: engine.dispose()
