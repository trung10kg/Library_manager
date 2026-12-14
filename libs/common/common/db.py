"""Engine (connection pool) dung chung - KHONG ORM.

Ca 5 service noi vao MOT database `library_db`. Moi service chi doc/ghi bang
no so huu (quy uoc, test libs/common/tests/test_table_ownership.py canh gac).

Truy cap DB di qua common.sql.SqlDb: SQL viet tay, ket qua la dict. Khong co
model, khong co session ORM. Schema do db/*.sql quan ly - khong dung Alembic.
"""

from __future__ import annotations

import os

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

_engine: AsyncEngine | None = None


def configure_database(url: str, *, echo: bool = False) -> AsyncEngine:
    """Tao engine. Goi trong lifespan cua moi service. Goi lai la no-op.

    echo=True: in moi cau SQL dang chay ra log.
    """
    global _engine
    if _engine is not None:
        return _engine

    _engine = create_async_engine(
        url,
        echo=echo,
        pool_size=10,
        max_overflow=5,
        pool_pre_ping=True,
        # MySQL dong connection nhan roi sau wait_timeout (mac dinh 8 tieng);
        # khong co pool_recycle thi gap loi "server has gone away".
        pool_recycle=3600,
        # Ca he thong lam viec bang UTC. DATETIME cua MySQL khong luu offset
        # nen phai ep session ve UTC, neu khong NOW() se theo gio may chu.
        connect_args={"init_command": "SET time_zone = '+00:00'"},
    )
    return _engine


def get_engine() -> AsyncEngine:
    if _engine is None:
        # Du phong cho test/script chay ngoai lifespan.
        url = os.environ.get("DATABASE_URL")
        if not url:
            raise RuntimeError("Chua goi configure_database() va khong co DATABASE_URL")
        return configure_database(url)
    return _engine


async def dispose_database() -> None:
    """Dong engine khi service tat."""
    global _engine
    if _engine is not None:
        await _engine.dispose()
    _engine = None
