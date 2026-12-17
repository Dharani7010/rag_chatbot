"""In-memory, per-session conversation history for multi-turn RAG chats.

Kept intentionally simple (process-memory dict) for a single-instance
local/demo deployment. For a multi-worker production deployment, swap
the internal store for Redis or a database table keyed by session_id.
"""
from __future__ import annotations

import threading
from collections import defaultdict, deque
from typing import Deque, Dict, List, Tuple


class ConversationMemory:
    def __init__(self, max_turns: int = 6):
        self.max_turns = max_turns
        self._sessions: Dict[str, Deque[Tuple[str, str]]] = defaultdict(lambda: deque(maxlen=self.max_turns))
        self._lock = threading.Lock()

    def get_history(self, session_id: str) -> List[Tuple[str, str]]:
        with self._lock:
            return list(self._sessions[session_id])

    def add_turn(self, session_id: str, user_message: str, assistant_message: str) -> None:
        with self._lock:
            self._sessions[session_id].append((user_message, assistant_message))

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)
