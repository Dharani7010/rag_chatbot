"""SQLite-backed chat history store.

Persists conversations and their messages so the sidebar can list previous
chats across page reloads / server restarts, and so follow-up turns sent to
the LLM carry the right conversation history. Uses the standard library
`sqlite3` only (no extra dependencies).
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from contextlib import closing
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _make_title(question: str) -> str:
    text = " ".join((question or "").split())
    if len(text) > 70:
        text = text[:67].rstrip() + "..."
    return text or "New chat"


class ConversationStore:
    def __init__(self, storage_path: str = "./storage/conversations.db"):
        self.storage_path = Path(storage_path)
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.storage_path), timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sources_json TEXT,
                    metrics_json TEXT,
                    created_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id)"
            )

    @staticmethod
    def new_id() -> str:
        return uuid.uuid4().hex

    def add_turn(
        self,
        conversation_id: str,
        question: str,
        answer: str,
        sources: Optional[List[Dict[str, Any]]] = None,
        generation_metrics: Optional[Dict[str, float]] = None,
    ) -> None:
        """Append one user/assistant exchange, creating the conversation if needed."""
        now = time.time()
        title = _make_title(question)
        with self._lock, closing(self._connect()) as conn, conn:
            row = conn.execute(
                "SELECT id FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    (conversation_id, title, now, now),
                )
            else:
                conn.execute(
                    "UPDATE conversations SET updated_at = ? WHERE id = ?",
                    (now, conversation_id),
                )
            conn.execute(
                "INSERT INTO messages (conversation_id, role, content, sources_json, metrics_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (conversation_id, "user", question, None, None, now),
            )
            conn.execute(
                "INSERT INTO messages (conversation_id, role, content, sources_json, metrics_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    conversation_id,
                    "assistant",
                    answer,
                    json.dumps(sources or []),
                    json.dumps(generation_metrics) if generation_metrics else None,
                    time.time(),
                ),
            )

    def get_history(self, conversation_id: str, max_turns: int = 6) -> List[Tuple[str, str]]:
        """Return the last `max_turns` (user, assistant) pairs in chronological order."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id",
                (conversation_id,),
            ).fetchall()
        pairs: List[Tuple[str, str]] = []
        pending_user: Optional[str] = None
        for row in rows:
            if row["role"] == "user":
                pending_user = row["content"]
            elif row["role"] == "assistant" and pending_user is not None:
                pairs.append((pending_user, row["content"]))
                pending_user = None
        if max_turns and max_turns > 0:
            return pairs[-max_turns:]
        return pairs

    def list_conversations(self) -> List[Dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count
                FROM conversations c
                ORDER BY c.updated_at DESC, c.rowid DESC
                """
            ).fetchall()
        return [
            {
                "id": r["id"],
                "title": r["title"],
                "message_count": r["message_count"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ]

    def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
            if row is None:
                return None
            messages = []
            msg_rows = conn.execute(
                "SELECT role, content, sources_json, metrics_json, created_at "
                "FROM messages WHERE conversation_id = ? ORDER BY id",
                (conversation_id,),
            ).fetchall()
        for m in msg_rows:
            messages.append(
                {
                    "role": m["role"],
                    "content": m["content"],
                    "sources": json.loads(m["sources_json"]) if m["sources_json"] else [],
                    "generation_metrics": json.loads(m["metrics_json"]) if m["metrics_json"] else None,
                    "created_at": m["created_at"],
                }
            )
        return {
            "id": row["id"],
            "title": row["title"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "messages": messages,
        }

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._lock, closing(self._connect()) as conn, conn:
            cur = conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            return cur.rowcount > 0

    def delete_all(self) -> int:
        with self._lock, closing(self._connect()) as conn, conn:
            count = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
            conn.execute("DELETE FROM messages")
            conn.execute("DELETE FROM conversations")
            return int(count)
