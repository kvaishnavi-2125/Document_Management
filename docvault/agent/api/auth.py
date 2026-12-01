from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, Query, status

from docvault.agent.core.config import get_settings


def require_token(
    authorization: str | None = Header(default=None),
    x_api_token: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> None:
    expected = get_settings().api_token
    resolved = x_api_token or token
    if authorization and authorization.lower().startswith("bearer "):
        resolved = authorization.split(" ", 1)[1]
    if resolved is None or not hmac.compare_digest(resolved, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

