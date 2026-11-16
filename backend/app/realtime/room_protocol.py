import time
import uuid
from typing import Any


CLIENT_EVENT_TYPES = {"AUTH", "PLAY", "PAUSE", "SEEK", "SYNC", "CHAT", "LEAVE", "PING"}


def parse_client_event(value: Any, room_id: uuid.UUID) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Event must be an object")
    event_type = value.get("type")
    if event_type not in CLIENT_EVENT_TYPES:
        raise ValueError("Unsupported event type")
    if value.get("roomId") != str(room_id):
        raise ValueError("Event room does not match the connection")
    if not isinstance(value.get("payload"), dict):
        raise ValueError("Event payload must be an object")
    if not isinstance(value.get("sentAt"), (int, float)):
        raise ValueError("Event sentAt must be numeric")
    return {
        "type": event_type,
        "roomId": str(room_id),
        "payload": value["payload"],
        "sentAt": value["sentAt"],
    }


def server_event(
    event_type: str,
    room_id: uuid.UUID,
    payload: dict,
    *,
    user_id: uuid.UUID | None = None,
) -> dict:
    event = {
        "type": event_type,
        "roomId": str(room_id),
        "payload": payload,
        "sentAt": int(time.time() * 1000),
    }
    if user_id is not None:
        event["userId"] = str(user_id)
    return event
