from fastapi import APIRouter

from app.api.v1 import auth, users

# Router goc cua auth-service, mount duoi /api/auth trong main.py.
router = APIRouter()
router.include_router(auth.router)
router.include_router(users.router)
