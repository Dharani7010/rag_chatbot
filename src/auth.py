"""Simple API-key authentication for the REST API.

Every protected endpoint requires an `X-API-Key` header matching the
value of the environment variable named in `server.api_key_env`
(default: RAG_API_KEY). This is intentionally lightweight — swap for
OAuth2/JWT in front of a real multi-tenant deployment.
"""
from __future__ import annotations

from fastapi import Header, HTTPException, status

from config.config_loader import get_config


def verify_api_key(x_api_key: str = Header(default=None)) -> None:
    config = get_config()
    expected = config.resolve_secret("server.api_key_env")

    if not expected:
        # No API key configured — allow through, but this should only
        # happen in local dev. The README calls this out explicitly.
        return

    if not x_api_key or x_api_key != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key. Provide it via the X-API-Key header.",
        )
