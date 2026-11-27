from fastapi import APIRouter

from app.api.v1.endpoints import ai, auth, network, rooms, users, videos, voices, watch_room_ws
from app.api.v1.endpoints import orchestrator


api_router = APIRouter()
api_router.include_router(orchestrator.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(voices.router)
api_router.include_router(videos.router)
api_router.include_router(ai.router)
api_router.include_router(rooms.router)
api_router.include_router(watch_room_ws.router)
api_router.include_router(network.router)
