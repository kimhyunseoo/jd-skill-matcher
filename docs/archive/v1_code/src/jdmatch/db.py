"""SQLite 저장소 (D-006). 엔티티를 JSON으로, 임베딩은 float32 BLOB으로 저장한다.

테이블 하나 = 엔티티 종류 하나. 수백 건 규모라 인덱스·ORM 없이 단순하게 간다.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Iterable, TypeVar

import numpy as np
from pydantic import BaseModel

from . import schemas as S

T = TypeVar("T", bound=BaseModel)

# 테이블 이름 → (모델, 키 필드)
TABLES: dict[str, tuple[type[BaseModel], str]] = {
    "postings": (S.JobPosting, "id"),
    "requirements": (S.Requirement, "id"),
    "skills": (S.Skill, "id"),
    "experiences": (S.Experience, "id"),
    "units": (S.ExperienceUnit, "id"),
    "matches": (S.Match, "skill_id"),
    "recommendations": (S.ProjectRecommendation, "id"),
}


def connect(path: str | Path) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    for name in TABLES:
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS {name} ("
            "id TEXT PRIMARY KEY, data TEXT NOT NULL, embedding BLOB)"
        )
    conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    conn.commit()
    return conn


def _encode(vec: list[float] | None) -> bytes | None:
    return None if vec is None else np.asarray(vec, dtype=np.float32).tobytes()


def _decode(blob: bytes | None) -> list[float] | None:
    return None if blob is None else np.frombuffer(blob, dtype=np.float32).tolist()


def save(conn: sqlite3.Connection, table: str, items: Iterable[BaseModel], replace_all: bool = False) -> int:
    """upsert. replace_all=True 면 테이블을 비우고 다시 쓴다 (단계 재실행용)."""
    model, key = TABLES[table]
    if replace_all:
        conn.execute(f"DELETE FROM {table}")
    n = 0
    for item in items:
        if not isinstance(item, model):
            raise TypeError(f"{table} 에는 {model.__name__} 만 저장할 수 있습니다: {type(item).__name__}")
        emb = getattr(item, "embedding", None)
        data = item.model_dump(mode="json", exclude={"embedding"})
        conn.execute(
            f"INSERT OR REPLACE INTO {table} (id, data, embedding) VALUES (?, ?, ?)",
            (data[key], json.dumps(data, ensure_ascii=False), _encode(emb)),
        )
        n += 1
    conn.commit()
    return n


def load(conn: sqlite3.Connection, table: str) -> list[BaseModel]:
    model, _ = TABLES[table]
    out = []
    for data, blob in conn.execute(f"SELECT data, embedding FROM {table} ORDER BY id"):
        obj = json.loads(data)
        if "embedding" in model.model_fields:
            obj["embedding"] = _decode(blob)
        out.append(model.model_validate(obj))
    return out


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))
    conn.commit()


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None
