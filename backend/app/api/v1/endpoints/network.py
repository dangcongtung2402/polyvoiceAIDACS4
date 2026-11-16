import asyncio

from fastapi import APIRouter, Depends, Request

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.models import User
from app.core.security import create_network_ticket
from app.services.network_status_service import tcp_reachable, udp_discovery_reachable


router = APIRouter(prefix="/network", tags=["network"])


@router.post("/ticket")
def network_ticket(current_user: User = Depends(get_current_user)) -> dict:
    return {
        "ticket": create_network_ticket(
            current_user.id, settings.SECRET_KEY, expires_seconds=120
        ),
        "expires_in": 120,
    }


@router.get("/status")
async def network_status(
    request: Request,
    _current_user: User = Depends(get_current_user),
) -> dict:
    check_host = settings.NETWORK_STATUS_HOST
    tcp, discovery = await asyncio.gather(
        asyncio.to_thread(tcp_reachable, check_host, settings.NETWORK_TCP_PORT),
        asyncio.to_thread(
            udp_discovery_reachable, check_host, settings.NETWORK_DISCOVERY_PORT
        ),
    )
    forwarded_proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return {
        "api": {"online": True, "protocol": forwarded_proto},
        "tcp": {
            "online": tcp,
            "host": settings.NETWORK_ADVERTISED_HOST,
            "port": settings.NETWORK_TCP_PORT,
        },
        "udp_discovery": {
            "online": discovery,
            "port": settings.NETWORK_DISCOVERY_PORT,
        },
        "udp_sync": {"port": settings.NETWORK_SYNC_PORT},
        "https": {"active": forwarded_proto == "https"},
    }
