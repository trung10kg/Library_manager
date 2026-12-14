from fastapi import APIRouter

from app.api.v1 import books, copies, references

# Router goc cua catalog-service, mount duoi /api/catalog trong main.py.
router = APIRouter()
router.include_router(books.router)
router.include_router(copies.router)
router.include_router(references.authors)
router.include_router(references.publishers)
router.include_router(references.categories)
router.include_router(references.shelves)
