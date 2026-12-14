from fastapi import APIRouter

from app.api.v1 import loans, reservations

# Router goc cua circulation-service, mount duoi /api/circulation trong main.py.
router = APIRouter()
router.include_router(loans.router)
router.include_router(reservations.router)
