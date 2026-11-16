import asyncio
import inspect
import logging
import uuid
import secrets
import ssl
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from app.network.protocol import DEFAULT_MAX_FRAME_BYTES, encode_frame, validate_envelope


logger = logging.getLogger(__name__)


@dataclass
class ClientSession:
    id: str
    user_id: str
    writer: asyncio.StreamWriter
    room_id: str | None = None
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    udp_secret: str = field(default_factory=lambda: secrets.token_hex(32))


Authenticate = Callable[[str], str | None | Awaitable[str | None]]
MessageHandler = Callable[[ClientSession, dict, "TCPServer"], Awaitable[None]]
DisconnectHandler = Callable[[ClientSession], Awaitable[None]]


class TCPServer:
    def __init__(
        self,
        host: str,
        port: int,
        *,
        authenticate: Authenticate,
        handler: MessageHandler,
        on_disconnect: DisconnectHandler | None = None,
        max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES,
        auth_timeout_seconds: float = 10.0,
        ssl_context: ssl.SSLContext | None = None,
    ) -> None:
        self._host = host
        self._requested_port = port
        self._authenticate = authenticate
        self._handler = handler
        self._on_disconnect = on_disconnect
        self._max_frame_bytes = max_frame_bytes
        self._auth_timeout_seconds = auth_timeout_seconds
        self._ssl_context = ssl_context
        self._server: asyncio.Server | None = None
        self._sessions: dict[str, ClientSession] = {}
        self._client_tasks: set[asyncio.Task] = set()
        self._writers: set[asyncio.StreamWriter] = set()

    @property
    def port(self) -> int:
        if self._server and self._server.sockets:
            return int(self._server.sockets[0].getsockname()[1])
        return self._requested_port

    @property
    def connection_count(self) -> int:
        return len(self._sessions)

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._accept, self._host, self._requested_port,
                                                 ssl=self._ssl_context)
        logger.info("TCP server started", extra={"host": self._host, "port": self.port})

    async def stop(self) -> None:
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        writers = list(self._writers)
        for writer in writers:
            writer.close()
        await asyncio.gather(
            *(writer.wait_closed() for writer in writers),
            return_exceptions=True,
        )
        await asyncio.gather(*list(self._client_tasks), return_exceptions=True)

    async def _read_frame(self, reader: asyncio.StreamReader) -> dict:
        header = await reader.readexactly(4)
        size = int.from_bytes(header, "big")
        if size > self._max_frame_bytes:
            raise ValueError("Message exceeds maximum frame size")
        import json

        body = await reader.readexactly(size)
        try:
            value = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("Message frame is not valid UTF-8 JSON") from error
        return validate_envelope(value)

    async def _accept(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        self._client_tasks.add(task)
        self._writers.add(writer)
        session: ClientSession | None = None
        peer = writer.get_extra_info("peername")
        try:
            envelope = await asyncio.wait_for(
                self._read_frame(reader), timeout=self._auth_timeout_seconds
            )
            if envelope["type"] not in {"AUTH", "LOGIN"}:
                raise PermissionError("AUTH must be the first message")
            token = envelope.get("payload", {}).get("token")
            if not isinstance(token, str) or not token:
                raise PermissionError("Authentication token is required")
            authenticated = self._authenticate(token)
            user_id = await authenticated if inspect.isawaitable(authenticated) else authenticated
            if not user_id:
                raise PermissionError("Authentication failed")
            session = ClientSession(id=str(uuid.uuid4()), user_id=str(user_id), writer=writer)
            self._sessions[session.id] = session
            await self.send(
                session.id,
                {"version": 1, "type": "AUTH_OK", "payload": {
                    "userId": session.user_id, "sessionId": session.id,
                    "udpSecret": session.udp_secret}},
            )
            logger.info("TCP client authenticated", extra={"peer": peer, "user_id": session.user_id})
            while True:
                envelope = await asyncio.wait_for(self._read_frame(reader), timeout=90)
                try:
                    await self._handler(session, envelope, self)
                except Exception as error:
                    await self.send(
                        session.id,
                        {
                            "version": 1,
                            "type": "ERROR",
                            "payload": {
                                "requestId": envelope.get("requestId"),
                                "message": str(error),
                            },
                        },
                    )
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        except Exception as error:
            if session is not None:
                try:
                    await self.send(
                        session.id,
                        {"version": 1, "type": "ERROR", "payload": {"message": str(error)}},
                    )
                except Exception:
                    pass
            logger.warning("TCP client closed after error: %s", error, extra={"peer": peer})
        finally:
            if session is not None:
                self._sessions.pop(session.id, None)
                if self._on_disconnect is not None:
                    try:
                        await self._on_disconnect(session)
                    except Exception:
                        logger.exception("TCP disconnect cleanup failed")
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
            self._client_tasks.discard(task)
            self._writers.discard(writer)

    async def send(self, session_id: str, envelope: dict) -> None:
        session = self._sessions.get(session_id)
        if session is None:
            return
        frame = encode_frame(envelope, max_frame_bytes=self._max_frame_bytes)
        async with session.send_lock:
            session.writer.write(frame)
            try:
                await asyncio.wait_for(session.writer.drain(), timeout=5)
            except (OSError, asyncio.TimeoutError):
                session.writer.close()

    async def broadcast(self, room_id: str, envelope: dict) -> None:
        targets = [item.id for item in self._sessions.values() if item.room_id == room_id]
        await asyncio.gather(*(self.send(target, envelope) for target in targets), return_exceptions=True)

    def session(self, session_id: str) -> ClientSession | None:
        return self._sessions.get(session_id)

    def sessions_in_room(self, room_id: str) -> list[ClientSession]:
        return [item for item in self._sessions.values() if item.room_id == room_id]
