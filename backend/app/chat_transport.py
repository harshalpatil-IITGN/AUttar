"""Shared v1 chat request and SSE encoding used by mock and local apps."""

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

Locale = Literal["en", "hi", "hinglish"]
OpaqueId = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]


class ObjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChatRequest(ObjectRequest):
    message: Annotated[str, StringConstraints(min_length=1, max_length=2000, pattern=r"\S")]
    locale: Locale = "en"
    session_id: OpaqueId | None = None


def sse(event, payload):
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
