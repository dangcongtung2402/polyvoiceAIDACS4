import json
import socket

from app.network.udp_discovery import DISCOVERY_REQUEST


def tcp_reachable(host: str, port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def udp_discovery_reachable(host: str, port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
            client.settimeout(timeout)
            client.sendto(DISCOVERY_REQUEST, (host, port))
            data, _ = client.recvfrom(8192)
            return json.loads(data).get("service") == "VIDEO_AI_SERVER"
    except (OSError, ValueError):
        return False
