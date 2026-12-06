from fastapi import APIRouter

from app.api.v1.endpoints import counsellors, health, me, messages, peer

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(me.router)
api_router.include_router(counsellors.router)
api_router.include_router(messages.router)
api_router.include_router(peer.router)
