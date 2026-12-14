"""Chot chan: backend chi dung SQL viet tay, KHONG ORM.

Quy uoc cua du an: moi truy van la text("SELECT ...") voi tham so :ten, chay
qua common.sql.SqlDb, ket qua la dict. Khong model, khong session ORM, khong
query builder (select(), insert(), update() cua SQLAlchemy). Test nay quet
toan bo code chay that (services/*/app va libs/common/common) va do neu co ai
dua ORM tro lai.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

SOURCES = sorted(
    [*ROOT.glob("services/*/app/**/*.py"), *(ROOT / "libs/common/common").glob("*.py")]
)

# (mau, giai thich). Chi xet code - dong comment / docstring bi bo qua.
FORBIDDEN = [
    (r"\bsqlalchemy\.orm\b", "import sqlalchemy.orm (model, relationship, session ORM)"),
    (r"\bDeclarativeBase\b|\bMapped\[|\bmapped_column\(|\brelationship\(", "khai bao model ORM"),
    (r"\bAsyncSession\b|\basync_sessionmaker\b|\bsessionmaker\b", "session ORM"),
    (r"\bselectinload\b|\bjoinedload\b|\.from_statement\(", "nap quan he / map ket qua ORM"),
    (r"\bsession\.(add|add_all|flush|merge|delete)\(", "ghi qua ORM unit-of-work"),
    (
        r"from sqlalchemy import [^\n]*\b(select|insert|update|delete)\b",
        "query builder SQLAlchemy - viet SQL tay bang text()",
    ),
    (r"\b__tablename__\b|\bTable\(", "khai bao bang bang ORM"),
]


def _code_lines(path: Path) -> list[tuple[int, str]]:
    """Cac dong code (bo comment va docstring), kem so dong."""
    out: list[tuple[int, str]] = []
    in_doc = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        quotes = stripped.count('"""')
        if in_doc:
            if quotes:
                in_doc = False
            continue
        if stripped.startswith('"""'):
            in_doc = quotes == 1  # mo docstring nhieu dong
            continue
        if stripped.startswith("#"):
            continue
        out.append((number, line.split("  #")[0]))
    return out


def test_co_file_de_quet():
    assert len(SOURCES) > 50


@pytest.mark.parametrize(("pattern", "reason"), FORBIDDEN, ids=[r for _, r in FORBIDDEN])
def test_khong_dung_orm(pattern: str, reason: str):
    regex = re.compile(pattern)
    hits = [
        f"{path.relative_to(ROOT).as_posix()}:{number}: {line.strip()}"
        for path in SOURCES
        for number, line in _code_lines(path)
        if regex.search(line)
    ]
    assert not hits, f"Tim thay {reason}:\n" + "\n".join(hits)
