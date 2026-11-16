"""Session-bound, signed UDP playback. No bearer JWT is ever broadcast."""
import asyncio
import hashlib
import hmac
import json
import logging
import math
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)
PLAYBACK_ACTIONS = {"REGISTER", "PLAY", "PAUSE", "SEEK"}


def sign_packet(value: dict, secret: str) -> dict:
    unsigned = {key: item for key, item in value.items() if key != "signature"}
    body = json.dumps(unsigned, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return {**unsigned, "signature": signature}


@dataclass(frozen=True)
class PlaybackPacket:
    room_id: str
    action: str
    position: float
    sequence: int
    sent_at: float
    session_id: str
    signature: str


def validate_playback_packet(value) -> PlaybackPacket:
    if not isinstance(value, dict) or value.get("version") != 1:
        raise ValueError("Unsupported playback packet version")
    for key in ("roomId", "sessionId", "signature"):
        if not isinstance(value.get(key), str) or not 0 < len(value[key]) <= 64:
            raise ValueError(f"Invalid {key}")
    if value.get("action") not in PLAYBACK_ACTIONS:
        raise ValueError("Invalid playback action")
    position = value.get("position", 0)
    if type(position) not in (int, float) or not math.isfinite(position) or not 0 <= position <= 86400:
        raise ValueError("Invalid playback position")
    if type(value.get("sequence")) is not int or value["sequence"] < 1:
        raise ValueError("Invalid playback sequence")
    sent_at = value.get("sentAt")
    if type(sent_at) not in (int, float) or not math.isfinite(sent_at):
        raise ValueError("Invalid playback timestamp")
    return PlaybackPacket(value["roomId"], value["action"], float(position),
                          value["sequence"], float(sent_at), value["sessionId"], value["signature"])


class PlaybackSequenceTracker:
    def __init__(self):
        self._last = {}

    def accept(self, packet: PlaybackPacket) -> bool:
        if packet.sequence <= self._last.get(packet.session_id, 0):
            return False
        self._last[packet.session_id] = packet.sequence
        return True

    def forget(self, session_id):
        self._last.pop(session_id, None)


class PlaybackSyncProtocol(asyncio.DatagramProtocol):
    def __init__(self, *, session_lookup, on_packet):
        self._lookup = session_lookup
        self._on_packet = on_packet
        self._tracker = PlaybackSequenceTracker()
        self._transport = None
        self._clients = {}  # session id -> (endpoint, last registration)
        self._tasks = set()

    def connection_made(self, transport):
        self._transport = transport

    def close(self):
        for task in self._tasks:
            task.cancel()
        self._clients.clear()

    def datagram_received(self, data, address):
        if self._transport is None or len(data) > 4096:
            return
        try:
            value = json.loads(data.decode("utf-8"))
            packet = validate_playback_packet(value)
            session = self._lookup(packet.session_id)
            if session is None or session.room_id != packet.room_id:
                return
            if abs(time.time() - packet.sent_at) > 30:
                return
            expected = sign_packet(value, session.udp_secret)["signature"]
            if not hmac.compare_digest(expected, packet.signature):
                return
            registered = self._clients.get(session.id)
            if packet.action != "REGISTER" and (registered is None or registered[0] != address):
                return
            if not self._tracker.accept(packet):
                return
            self._clients[session.id] = (address, time.monotonic())
            if packet.action == "REGISTER":
                self._transport.sendto(json.dumps(sign_packet({
                    "version": 1, "action": "REGISTERED", "sessionId": session.id,
                    "roomId": session.room_id, "sequence": packet.sequence, "sentAt": time.time()
                }, session.udp_secret)).encode(), address)
                return
            task = asyncio.create_task(self._apply(session, value))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
        except (ValueError, TypeError, KeyError):
            logger.debug("Ignored malformed UDP playback packet")

    async def _apply(self, session, value):
        try:
            state = await self._on_packet(session, value)
            self.broadcast(session.room_id, state)
        except Exception:
            logger.debug("Rejected UDP playback command", exc_info=True)

    def broadcast(self, room_id, state):
        for session_id, (address, registered_at) in list(self._clients.items()):
            session = self._lookup(session_id)
            if session is None or time.monotonic() - registered_at > 45:
                self._clients.pop(session_id, None)
                self._tracker.forget(session_id)
                continue
            if session.room_id != room_id:
                continue
            value = sign_packet({
                "version": 1, "roomId": room_id, "sessionId": session_id,
                "action": state["action"], "position": state["position"],
                "sequence": state["sequence"], "paused": state.get("paused", True),
                "sentAt": time.time(), "stateSentAt": state["sent_at"],
            }, session.udp_secret)
            self._transport.sendto(json.dumps(value, separators=(",", ":")).encode(), address)
