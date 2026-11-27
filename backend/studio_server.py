"""One process/one worker: REST 8000, Watch Room WS 8765, UDP discovery 41234."""
import asyncio
import json
import logging
import time

import uvicorn
from fastapi import FastAPI
from sqlalchemy import select

from app.api.v1.endpoints.watch_room_ws import router
from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models import WatchRoom
from app.models.watch_room import ROOM_ACTIVE

logger = logging.getLogger(__name__)


class DiscoveryProtocol(asyncio.DatagramProtocol):
    def __init__(self):
        self.transport = None
        self.last_request = {}
        self.tasks = set()

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, address):
        if data == b"POLYVOICE_HEALTH_V1":
            self.transport.sendto(b'{"protocol":"polyvoice-lan-v1","status":"running"}', address)
            return
        if data != b"POLYVOICE_DISCOVER_V1":
            return
        now = time.monotonic()
        if now - self.last_request.get(address[0], -10) < 0.5:
            return
        if len(self.last_request) > 1024:
            self.last_request.clear()
        self.last_request[address[0]] = now
        task = asyncio.create_task(self.respond(address))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def respond(self, address):
        def rooms():
            with SessionLocal() as db:
                return [{"code": room.code, "name": room.title[:80]} for room in
                        db.scalars(select(WatchRoom).where(WatchRoom.status == ROOM_ACTIVE).limit(12))]
        try:
            packet = {"protocol": "polyvoice-lan-v1", "http_port": 8000,
                      "websocket_port": settings.WATCH_ROOM_PORT, "rooms": await asyncio.to_thread(rooms)}
            self.transport.sendto(json.dumps(packet, ensure_ascii=False).encode(), address)
        except Exception:
            logger.exception("LAN discovery query failed")


async def main():
    websocket_app = FastAPI(title="PolyVoice Watch Room")
    @websocket_app.get("/health")
    def health():
        return {"status": "running", "service": "polyvoice-watch-room"}
    websocket_app.include_router(router, prefix=settings.API_V1_PREFIX)
    rest = uvicorn.Server(uvicorn.Config(app, host=settings.NETWORK_HOST, port=8000))
    websocket = uvicorn.Server(uvicorn.Config(websocket_app, host=settings.NETWORK_HOST, port=settings.WATCH_ROOM_PORT))
    # The outer asyncio runner handles shutdown once for both listeners.
    rest_task = asyncio.create_task(rest.serve())
    transport = None
    try:
        while not rest.started:
            if rest_task.done():
                await rest_task
                return
            await asyncio.sleep(0.1)
        transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
            DiscoveryProtocol, local_addr=(settings.NETWORK_HOST, settings.LAN_DISCOVERY_PORT), allow_broadcast=True)
        websocket_task = asyncio.create_task(websocket.serve())
        await asyncio.wait([rest_task, websocket_task], return_when=asyncio.FIRST_COMPLETED)
        rest.should_exit = websocket.should_exit = True
        await asyncio.gather(rest_task, websocket_task)
    finally:
        rest.should_exit = websocket.should_exit = True
        if transport:
            transport.close()
        if not rest_task.done():
            await rest_task


if __name__ == "__main__":
    asyncio.run(main())
