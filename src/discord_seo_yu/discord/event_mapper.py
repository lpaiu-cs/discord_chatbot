from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from discord_seo_yu.brain.types import (
    BrainMessage,
    BrainRequest,
    BrainRouting,
    BrainUser,
)


def build_slash_command_request(interaction: Any, prompt: str) -> BrainRequest:
    user = getattr(interaction, "user", None)
    channel = getattr(interaction, "channel", None)
    guild_id = _string_id(getattr(interaction, "guild_id", None))
    channel_id, thread_id = _channel_and_thread_ids(channel, getattr(interaction, "channel_id", None))
    user_id = _string_id(getattr(user, "id", None)) or "unknown"
    return BrainRequest(
        platform="discord",
        event_type="slash_command",
        guild_id=guild_id,
        channel_id=channel_id,
        thread_id=thread_id,
        user=_map_user(user),
        message=BrainMessage(
            id=_string_id(getattr(interaction, "id", None)),
            content=prompt,
            created_at=_iso_or_none(getattr(interaction, "created_at", None)),
            attachments=[],
        ),
        routing=BrainRouting(
            mode="slash",
            reply_policy="public",
            memory_scope=_memory_scope(guild_id, channel_id, thread_id, user_id),
        ),
        context={"command": "ask"},
    )


def build_message_request(
    message: Any,
    *,
    mode: Literal["dm", "mention"],
    content_override: str | None = None,
) -> BrainRequest:
    author = getattr(message, "author", None)
    guild = getattr(message, "guild", None)
    channel = getattr(message, "channel", None)
    guild_id = _string_id(getattr(guild, "id", None))
    channel_id, thread_id = _channel_and_thread_ids(channel, getattr(channel, "id", None))
    user_id = _string_id(getattr(author, "id", None)) or "unknown"
    reply_policy = "private" if mode == "dm" else "public"
    return BrainRequest(
        platform="discord",
        event_type="message_create",
        guild_id=guild_id,
        channel_id=channel_id,
        thread_id=thread_id,
        user=_map_user(author),
        message=BrainMessage(
            id=_string_id(getattr(message, "id", None)),
            content=content_override if content_override is not None else str(getattr(message, "content", "")),
            created_at=_iso_or_none(getattr(message, "created_at", None)),
            attachments=_attachment_metadata(getattr(message, "attachments", []) or []),
        ),
        routing=BrainRouting(
            mode=mode,
            reply_policy=reply_policy,
            memory_scope=_memory_scope(guild_id, channel_id, thread_id, user_id),
        ),
        context={},
    )


def _map_user(user: Any) -> BrainUser:
    return BrainUser(
        id=_string_id(getattr(user, "id", None)) or "unknown",
        display_name=_display_name(user),
        is_bot=bool(getattr(user, "bot", False)),
    )


def _display_name(user: Any) -> str | None:
    for attr in ("display_name", "global_name", "name"):
        value = getattr(user, attr, None)
        if value:
            return str(value)
    return None


def _attachment_metadata(attachments: list[Any]) -> list[dict[str, Any]]:
    metadata: list[dict[str, Any]] = []
    for attachment in attachments:
        url = getattr(attachment, "url", None)
        metadata.append(
            {
                "filename": getattr(attachment, "filename", None),
                "content_type": getattr(attachment, "content_type", None),
                "size": getattr(attachment, "size", None),
                "has_url": bool(url),
            }
        )
    return metadata


def _memory_scope(
    guild_id: str | None,
    channel_id: str | None,
    thread_id: str | None,
    user_id: str,
) -> list[str]:
    scope = [f"user:{user_id}"]
    if guild_id:
        scope.append(f"guild:{guild_id}")
    if channel_id:
        scope.append(f"channel:{channel_id}")
    if thread_id:
        scope.append(f"thread:{thread_id}")
    return scope


def _channel_and_thread_ids(channel: Any, fallback_channel_id: Any) -> tuple[str | None, str | None]:
    parent_id = getattr(channel, "parent_id", None)
    if parent_id is None:
        parent = getattr(channel, "parent", None)
        parent_id = getattr(parent, "id", None)
    current_id = getattr(channel, "id", fallback_channel_id)
    if parent_id is not None:
        return _string_id(parent_id), _string_id(current_id)
    return _string_id(current_id), None


def _string_id(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _iso_or_none(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)
