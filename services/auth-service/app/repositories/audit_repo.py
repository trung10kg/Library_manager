from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, bindparam, text

from common.sql import SqlDb

# Kieu JSON tren bindparam: SQLAlchemy tu json.dumps dict. none_as_null: None
# ghi thanh SQL NULL, khong phai chuoi JSON 'null'.
_INSERT = text(
    "INSERT INTO audit_logs (user_id, action, table_name, record_id, old_data, new_data) "
    "VALUES (:user_id, :action, :table_name, :record_id, :old_data, :new_data)"
).bindparams(
    bindparam("old_data", type_=JSON(none_as_null=True)),
    bindparam("new_data", type_=JSON(none_as_null=True)),
)


class AuditRepository:
    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def add(
        self,
        *,
        actor_id: int | None,
        action: str,
        table_name: str,
        record_id: int | None,
        old_data: dict[str, Any] | None,
        new_data: dict[str, Any] | None,
    ) -> None:
        await self.db.execute(
            _INSERT,
            {
                "user_id": actor_id,
                "action": action,
                "table_name": table_name,
                "record_id": record_id,
                "old_data": old_data,
                "new_data": new_data,
            },
        )
