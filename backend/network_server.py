import asyncio
import logging
import signal

from app.core.config import settings
from app.network.application import NetworkApplication
from app.network.tcp_server import TCPServer
from app.network.udp_discovery import DiscoveryProtocol
from app.network.udp_sync import PlaybackSyncProtocol
from app.network.tls import server_tls_context


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


async def main() -> None:
    application = NetworkApplication(settings)
    tcp = TCPServer(
        settings.NETWORK_HOST,
        settings.NETWORK_TCP_PORT,
        authenticate=application.authenticate,
        handler=application.handle,
        on_disconnect=application.on_disconnect,
        ssl_context=server_tls_context(settings),
    )
    await tcp.start()
    loop = asyncio.get_running_loop()
    discovery_transport, _ = await loop.create_datagram_endpoint(
        lambda: DiscoveryProtocol(
            advertised_host=settings.NETWORK_ADVERTISED_HOST,
            tcp_port=settings.NETWORK_TCP_PORT,
            https_port=settings.PUBLIC_HTTPS_PORT,
            udp_port=settings.NETWORK_SYNC_PORT,
            tcp_tls=settings.NETWORK_TLS_ENABLED,
        ),
        local_addr=(settings.NETWORK_HOST, settings.NETWORK_DISCOVERY_PORT),
        allow_broadcast=True,
    )

    async def persist(session, value):
        return await application.apply_udp(session, value, tcp)

    sync_transport, sync_protocol = await loop.create_datagram_endpoint(
        lambda: PlaybackSyncProtocol(session_lookup=tcp.session, on_packet=persist),
        local_addr=(settings.NETWORK_HOST, settings.NETWORK_SYNC_PORT),
    )
    application.playback_broadcast = sync_protocol.broadcast
    stop = asyncio.Event()
    for name in ("SIGINT", "SIGTERM"):
        if hasattr(signal, name):
            try:
                loop.add_signal_handler(getattr(signal, name), stop.set)
            except NotImplementedError:
                pass
    logging.info(
        "PolyVoice network server ready: TCP %s, discovery UDP %s, sync UDP %s",
        settings.NETWORK_TCP_PORT,
        settings.NETWORK_DISCOVERY_PORT,
        settings.NETWORK_SYNC_PORT,
    )
    try:
        await stop.wait()
    finally:
        discovery_transport.close()
        sync_protocol.close()
        sync_transport.close()
        await tcp.stop()


if __name__ == "__main__":
    asyncio.run(main())
