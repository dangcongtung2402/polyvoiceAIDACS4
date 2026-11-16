import asyncio
import json
import logging


logger = logging.getLogger(__name__)
DISCOVERY_REQUEST = b"VIDEO_AI_SERVER_DISCOVERY"


class DiscoveryProtocol(asyncio.DatagramProtocol):
    def __init__(
        self,
        *,
        advertised_host: str,
        tcp_port: int,
        https_port: int,
        udp_port: int,
        tcp_tls: bool = False,
    ) -> None:
        self._advertised_host = advertised_host
        self._tcp_port = tcp_port
        self._https_port = https_port
        self._udp_port = udp_port
        self._tcp_tls = tcp_tls
        self._transport = None

    def connection_made(self, transport) -> None:
        self._transport = transport

    def datagram_received(self, data: bytes, address) -> None:
        if data.strip() != DISCOVERY_REQUEST or self._transport is None:
            return
        response = {
            "service": "VIDEO_AI_SERVER",
            "version": 1,
            "ip": self._advertised_host,
            "tcpPort": self._tcp_port,
            "httpsPort": self._https_port,
            "udpPort": self._udp_port,
            "tcpTls": self._tcp_tls,
        }
        self._transport.sendto(json.dumps(response).encode("utf-8"), address)
        logger.info("Answered LAN discovery", extra={"client": address})
