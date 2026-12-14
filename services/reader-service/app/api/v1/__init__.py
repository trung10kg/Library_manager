# Router goc cua reader-service, mount duoi /api/readers trong main.py.
# Chi co mot nhom route: dung thang router cua readers (FastAPI khong cho
# include mot router co path rong vao router cung khong co prefix).
from app.api.v1.readers import router

__all__ = ["router"]
