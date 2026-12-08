from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._write_lock = threading.RLock()
        self.initialize()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=20)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._write_lock, self.connect() as connection:
            connection.executescript(
                """
                PRAGMA journal_mode = WAL;
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_messages_session_created
                    ON messages(session_id, created_at);
                CREATE TABLE IF NOT EXISTS feedback_events (
                    id TEXT PRIMARY KEY,
                    message_id TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
                    label TEXT NOT NULL,
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS corpus_items (
                    id TEXT PRIMARY KEY,
                    source_line INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    reference_answer TEXT NOT NULL,
                    primary_topic TEXT NOT NULL,
                    topics TEXT NOT NULL,
                    reasoning_moves TEXT NOT NULL,
                    surface_situation TEXT NOT NULL DEFAULT '',
                    psychological_dilemma TEXT NOT NULL DEFAULT '',
                    reasoning_pivot TEXT NOT NULL DEFAULT '',
                    core_insight TEXT NOT NULL DEFAULT '',
                    retrieval_text TEXT NOT NULL DEFAULT '',
                    tier TEXT NOT NULL CHECK(tier IN ('A', 'B', 'D')),
                    religious_only INTEGER NOT NULL DEFAULT 0,
                    source_hash TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_corpus_tier_topic
                    ON corpus_items(tier, primary_topic, religious_only);
                CREATE TABLE IF NOT EXISTS retrieval_events (
                    id TEXT PRIMARY KEY,
                    session_id TEXT,
                    query TEXT NOT NULL,
                    safety_json TEXT NOT NULL,
                    selected_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            existing_columns = {
                row[1] for row in connection.execute("PRAGMA table_info(corpus_items)")
            }
            profile_columns = {
                "surface_situation": "TEXT NOT NULL DEFAULT ''",
                "psychological_dilemma": "TEXT NOT NULL DEFAULT ''",
                "reasoning_pivot": "TEXT NOT NULL DEFAULT ''",
                "core_insight": "TEXT NOT NULL DEFAULT ''",
                "retrieval_text": "TEXT NOT NULL DEFAULT ''",
            }
            for name, definition in profile_columns.items():
                if name not in existing_columns:
                    connection.execute(
                        f"ALTER TABLE corpus_items ADD COLUMN {name} {definition}"
                    )
            connection.commit()

    def create_session(self) -> str:
        session_id = str(uuid.uuid4())
        now = utc_now()
        with self._write_lock, self.connect() as connection:
            connection.execute(
                "INSERT INTO sessions(id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (session_id, "新对话", now, now),
            )
            connection.commit()
        return session_id

    def session_exists(self, session_id: str) -> bool:
        with self.connect() as connection:
            return connection.execute(
                "SELECT 1 FROM sessions WHERE id = ?", (session_id,)
            ).fetchone() is not None

    def list_sessions(self) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) AS message_count
                FROM sessions s
                LEFT JOIN messages m ON m.session_id = s.id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def rename_session(self, session_id: str, title: str) -> bool:
        with self._write_lock, self.connect() as connection:
            result = connection.execute(
                "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
                (title.strip()[:60], utc_now(), session_id),
            )
            connection.commit()
        return result.rowcount > 0

    def delete_session(self, session_id: str) -> bool:
        with self._write_lock, self.connect() as connection:
            result = connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            connection.commit()
        return result.rowcount > 0

    def append_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        message_id = str(uuid.uuid4())
        now = utc_now()
        with self._write_lock, self.connect() as connection:
            connection.execute(
                """
                INSERT INTO messages(id, session_id, role, content, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (message_id, session_id, role, content, json.dumps(metadata or {}, ensure_ascii=False), now),
            )
            if role == "user":
                connection.execute(
                    """
                    UPDATE sessions
                    SET title = CASE WHEN title = '新对话' THEN ? ELSE title END,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (content.strip()[:20] or "新对话", now, session_id),
                )
            else:
                connection.execute(
                    "UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id)
                )
            connection.commit()
        return message_id

    def messages(self, session_id: str, limit: int | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at ASC"
        params: tuple[Any, ...] = (session_id,)
        if limit:
            sql = "SELECT * FROM (SELECT * FROM messages WHERE session_id = ? ORDER BY created_at DESC LIMIT ?) ORDER BY created_at ASC"
            params = (session_id, limit)
        with self.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
            items.append(item)
        return items

    def add_feedback(self, message_id: str, label: str, note: str) -> str:
        feedback_id = str(uuid.uuid4())
        with self._write_lock, self.connect() as connection:
            connection.execute(
                "INSERT INTO feedback_events(id, message_id, label, note, created_at) VALUES (?, ?, ?, ?, ?)",
                (feedback_id, message_id, label, note, utc_now()),
            )
            connection.commit()
        return feedback_id

    def record_retrieval(
        self,
        session_id: str | None,
        query: str,
        safety: dict[str, Any],
        selected: list[dict[str, Any]],
    ) -> str:
        retrieval_id = str(uuid.uuid4())
        with self._write_lock, self.connect() as connection:
            connection.execute(
                """
                INSERT INTO retrieval_events(id, session_id, query, safety_json, selected_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    retrieval_id,
                    session_id,
                    query,
                    json.dumps(safety, ensure_ascii=False),
                    json.dumps(selected, ensure_ascii=False),
                    utc_now(),
                ),
            )
            connection.commit()
        return retrieval_id

