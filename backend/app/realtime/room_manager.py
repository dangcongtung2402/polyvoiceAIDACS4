import asyncio
import uuid
from collections.abc import Awaitable, Callable

from fastapi import WebSocket


class RoomConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, dict[uuid.UUID, set[WebSocket]]] = {}
        self._grace_tasks: dict[tuple[uuid.UUID, uuid.UUID], asyncio.Task] = {}
        self._lock = asyncio.Lock()

    async def connect(
        self, room_id: uuid.UUID, user_id: uuid.UUID, websocket: WebSocket
    ) -> bool:
        async with self._lock:
            users = self._connections.setdefault(room_id, {})
            sockets = users.setdefault(user_id, set())
            first_connection = not sockets
            sockets.add(websocket)
            task = self._grace_tasks.pop((room_id, user_id), None)
            if task is not None:
                task.cancel()
            return first_connection

    async def disconnect(
        self, room_id: uuid.UUID, user_id: uuid.UUID, websocket: WebSocket
    ) -> bool:
        async with self._lock:
            users = self._connections.get(room_id)
            if not users or user_id not in users:
                return True
            sockets = users[user_id]
            sockets.discard(websocket)
            if sockets:
                return False
            users.pop(user_id, None)
            if not users:
                self._connections.pop(room_id, None)
            return True

    async def members(self, room_id: uuid.UUID) -> set[uuid.UUID]:
        async with self._lock:
            return set(self._connections.get(room_id, {}))

    async def broadcast(self, room_id: uuid.UUID, event: dict) -> None:
        async with self._lock:
            sockets = [
                socket
                for user_sockets in self._connections.get(room_id, {}).values()
                for socket in user_sockets
            ]
        for socket in sockets:
            try:
                await socket.send_json(event)
            except Exception:
                # Disconnect cleanup owns registry mutation; one broken socket must
                # not prevent delivery to the rest of the room.
                continue

    async def schedule_grace_cancel(
        self,
        room_id: uuid.UUID,
        user_id: uuid.UUID,
        callback: Callable[[], Awaitable[None]],
        *,
        delay_seconds: float = 10.0,
    ) -> None:
        async def after_delay() -> None:
            try:
                await asyncio.sleep(delay_seconds)
                await callback()
            finally:
                async with self._lock:
                    self._grace_tasks.pop((room_id, user_id), None)

        async with self._lock:
            previous = self._grace_tasks.pop((room_id, user_id), None)
            if previous is not None:
                previous.cancel()
            self._grace_tasks[(room_id, user_id)] = asyncio.create_task(after_delay())

    async def cancel_grace(self, room_id: uuid.UUID, user_id: uuid.UUID) -> None:
        async with self._lock:
            task = self._grace_tasks.pop((room_id, user_id), None)
            if task is not None:
                task.cancel()
