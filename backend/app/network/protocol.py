import json
import re
from typing import Any


PROTOCOL_VERSION = 1
DEFAULT_MAX_FRAME_BYTES = 1_048_576
MESSAGE_TYPE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")


def validate_envelope(value: Any) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Message envelope must be an object")
    if value.get("version") != PROTOCOL_VERSION:
        raise ValueError("Unsupported protocol version")
    message_type = value.get("type")
    if not isinstance(message_type, str) or not MESSAGE_TYPE.fullmatch(message_type):
        raise ValueError("Invalid message type")
    if not isinstance(value.get("payload", {}), dict):
        raise ValueError("Message payload must be an object")
    return value


def encode_frame(envelope: dict, *, max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES) -> bytes:
    validate_envelope(envelope)
    body = json.dumps(envelope, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(body) > max_frame_bytes:
        raise ValueError("Message exceeds maximum frame size")
    return len(body).to_bytes(4, "big") + body


class FrameDecoder:
    def __init__(self, *, max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES) -> None:
        self._buffer = bytearray()
        self._max_frame_bytes = max_frame_bytes

    def feed(self, data: bytes) -> list[dict]:
        self._buffer.extend(data)
        output: list[dict] = []
        while len(self._buffer) >= 4:
            size = int.from_bytes(self._buffer[:4], "big")
            if size > self._max_frame_bytes:
                raise ValueError("Message exceeds maximum frame size")
            if len(self._buffer) < 4 + size:
                break
            body = bytes(self._buffer[4 : 4 + size])
            del self._buffer[: 4 + size]
            try:
                decoded = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError("Message frame is not valid UTF-8 JSON") from error
            output.append(validate_envelope(decoded))
        return output
