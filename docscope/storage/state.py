"""Transactional application state stored alongside the existing document catalog."""

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine


class StateStore:
    """Persist source grants, jobs and recovery state without a second catalog."""

    def __init__(self, engine: Engine):
        self.engine = engine
        with engine.begin() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS docscope_state (
                    namespace TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
                    PRIMARY KEY (namespace, key)
                )
            """))

    def get(self, namespace: str, key: str) -> dict | None:
        with self.engine.connect() as conn:
            row = conn.execute(
                text("SELECT value FROM docscope_state WHERE namespace=:ns AND key=:key"),
                {"ns": namespace, "key": key},
            ).first()
            return json.loads(row[0]) if row else None

    def put(self, namespace: str, key: str, value: dict[str, Any]) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text("""
                INSERT INTO docscope_state (namespace,key,value) VALUES (:ns,:key,:value)
                ON CONFLICT(namespace,key) DO UPDATE SET value=excluded.value
            """),
                {"ns": namespace, "key": key, "value": json.dumps(value)},
            )

    def list(self, namespace: str) -> list[dict]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                text("SELECT value FROM docscope_state WHERE namespace=:ns ORDER BY key"),
                {"ns": namespace},
            )
            return [json.loads(row[0]) for row in rows]

    def delete(self, namespace: str, key: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text("DELETE FROM docscope_state WHERE namespace=:ns AND key=:key"),
                {"ns": namespace, "key": key},
            )
