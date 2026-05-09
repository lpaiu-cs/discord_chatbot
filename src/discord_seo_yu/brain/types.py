from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class BrainUser:
    id: str
    display_name: str | None
    is_bot: bool


@dataclass(frozen=True)
class BrainMessage:
    id: str | None
    content: str
    created_at: str | None
    attachments: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class BrainRouting:
    mode: Literal["dm", "mention", "slash"]
    reply_policy: Literal["private", "public"]
    memory_scope: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class BrainRequest:
    platform: str
    event_type: str
    guild_id: str | None
    channel_id: str | None
    thread_id: str | None
    user: BrainUser
    message: BrainMessage
    routing: BrainRouting
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BrainResponse:
    reply: str
    debug: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] | None = None


@dataclass(frozen=True)
class BrainHealth:
    ok: bool
    provider: str
    detail: str | None = None
