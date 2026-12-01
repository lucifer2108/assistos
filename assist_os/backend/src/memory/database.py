"""
SQLite Short-Term Memory Connection
Provides a lightweight local SQLite store for ephemeral session memory.
"""
import aiosqlite
import json
from typing import Any

SQLITE_DB_PATH = "assist_os_memory.db"


async def init_memory_db() -> None:
    """Creates the short-term memory table if it does not exist."""
    async with aiosqlite.connect(SQLITE_DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(session_id, key)
            )
        """)
        await db.commit()


async def set_memory(session_id: str, key: str, value: Any) -> None:
    async with aiosqlite.connect(SQLITE_DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO memory (session_id, key, value) VALUES (?, ?, ?)",
            (session_id, key, json.dumps(value)),
        )
        await db.commit()


async def get_memory(session_id: str, key: str) -> Any | None:
    async with aiosqlite.connect(SQLITE_DB_PATH) as db:
        async with db.execute(
            "SELECT value FROM memory WHERE session_id=? AND key=?", (session_id, key)
        ) as cursor:
            row = await cursor.fetchone()
            return json.loads(row[0]) if row else None


async def clear_session_memory(session_id: str) -> None:
    async with aiosqlite.connect(SQLITE_DB_PATH) as db:
        await db.execute("DELETE FROM memory WHERE session_id=?", (session_id,))
        await db.commit()
