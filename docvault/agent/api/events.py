from __future__ import annotations

import asyncio
import json
from collections import deque
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import StreamingResponse

from docvault.agent.core.config import get_settings

router = APIRouter(prefix="/api", tags=["events"])
EVENTS: deque[dict[str, Any]] = deque(maxlen=500)


def publish_event(event: str, payload: dict[str, Any] | None = None) -> None:
    EVENTS.append({"event": event, "payload": payload or {}})


@router.get("/events")
async def stream_events(
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
    x_api_token: str | None = Header(default=None),
):
    expected = get_settings().api_token
    supplied = token or x_api_token
    if authorization and authorization.lower().startswith("bearer "):
        supplied = authorization.split(" ", 1)[1]
    if supplied != expected:
        raise HTTPException(status_code=401, detail="Unauthorized")
    async def generator():
        index = 0
        while True:
            while index < len(EVENTS):
                item = list(EVENTS)[index]
                index += 1
                yield f"event: {item['event']}\ndata: {json.dumps(item['payload'])}\n\n"
            yield "event: heartbeat\ndata: {}\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(generator(), media_type="text/event-stream")
