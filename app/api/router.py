from fastapi import APIRouter

from app.api.auth.router import router as auth_router
from app.api.roles.router import permissions_router
from app.api.roles.router import router as roles_router
from app.api.users.router import router as users_router

router = APIRouter()

router.include_router(auth_router)
router.include_router(users_router)
router.include_router(roles_router)
router.include_router(permissions_router)


@router.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
