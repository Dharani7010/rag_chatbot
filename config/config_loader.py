"""
Configuration loader for the RAG system.

Loads a base YAML config and lets environment variables referenced via
`*_env` keys (e.g. `api_key_env: "OPENAI_API_KEY"`) resolve to their
actual secret values at access time. Also supports pointing at an
alternate config file via the CONFIG_PATH environment variable, and
simple dotted-path lookups / overrides.
"""
from __future__ import annotations

import copy
import os
import threading
from pathlib import Path
from typing import Any, Optional

import yaml
from dotenv import load_dotenv

_DEFAULT_CONFIG_PATH = Path(__file__).parent / "default.yaml"
_PROJECT_ROOT = Path(__file__).parent.parent

# Load variables from the project's .env file (if present) into os.environ.
load_dotenv(_PROJECT_ROOT / ".env")


class Config:
    """Thin wrapper around a nested dict loaded from YAML.

    Usage:
        cfg = Config.load()
        cfg.get("embeddings.model_name")
        cfg.get("vectorstore.chroma.persist_directory", default="./storage")
        cfg.resolve_secret("generation.anthropic.api_key_env")  # -> value of ANTHROPIC_API_KEY
    """

    def __init__(self, data: dict):
        self._data = data

    @classmethod
    def load(cls, path: Optional[str] = None) -> "Config":
        config_path = Path(path or os.environ.get("CONFIG_PATH", _DEFAULT_CONFIG_PATH))
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return cls(data)

    def get(self, dotted_key: str, default: Any = None) -> Any:
        node: Any = self._data
        for part in dotted_key.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                return default
        return node

    def set(self, dotted_key: str, value: Any) -> None:
        parts = dotted_key.split(".")
        node = self._data
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value

    def resolve_secret(self, dotted_key_to_env_field: str) -> Optional[str]:
        """Given a dotted path to an `*_env` field, return the env var's value."""
        env_var_name = self.get(dotted_key_to_env_field)
        if not env_var_name:
            return None
        return os.environ.get(env_var_name)

    def as_dict(self) -> dict:
        return copy.deepcopy(self._data)

    def __repr__(self) -> str:
        return f"Config({self._data!r})"


_lock = threading.Lock()
_singleton: Optional[Config] = None


def get_config(reload: bool = False) -> Config:
    """Process-wide singleton accessor so all modules share one config."""
    global _singleton
    with _lock:
        if _singleton is None or reload:
            _singleton = Config.load()
        return _singleton
