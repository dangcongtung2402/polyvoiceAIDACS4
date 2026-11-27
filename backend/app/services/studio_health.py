import json
import socket
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen

from app.core.config import settings


def studio_health():
    def n8n():
        try:
            with urlopen(settings.N8N_BASE_URL.rstrip("/") + "/healthz", timeout=1) as response:
                return response.status == 200
        except (OSError, ValueError):
            return False

    def websocket():
        try:
            with urlopen(f"http://{settings.NETWORK_STATUS_HOST}:{settings.WATCH_ROOM_PORT}/health", timeout=1) as response:
                return json.load(response).get("service") == "polyvoice-watch-room"
        except (OSError, ValueError):
            return False

    def udp():
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
                client.settimeout(1)
                client.sendto(b"POLYVOICE_HEALTH_V1", (settings.NETWORK_STATUS_HOST, settings.LAN_DISCOVERY_PORT))
                packet, _ = client.recvfrom(4096)
                return json.loads(packet).get("protocol") == "polyvoice-lan-v1"
        except (OSError, ValueError):
            return False

    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = [pool.submit(check) for check in (n8n, websocket, udp)]
        results = [task.result() for task in tasks]
    return {name: {"status": "connected" if ok else "offline", "port": port}
            for name, ok, port in zip(("n8n", "websocket", "udp"), results,
                (5678, settings.WATCH_ROOM_PORT, settings.LAN_DISCOVERY_PORT))}
