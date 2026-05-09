from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from discord_seo_yu.brain.types import (
    BrainMessage,
    BrainRequest,
    BrainRouting,
    BrainUser,
)
from discord_seo_yu.brain.cogbot_types import ObservationEventPayload, RespondRequestPayload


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


def build_observation_event_payload(
    message: Any,
    *,
    bot_user_id: str | None = None,
    content_override: str | None = None,
) -> ObservationEventPayload:
    author = getattr(message, "author", None)
    guild = getattr(message, "guild", None)
    channel = getattr(message, "channel", None)
    guild_id = _string_id(getattr(guild, "id", None))
    channel_id, thread_id = _channel_and_thread_ids(channel, getattr(channel, "id", None))
    message_id = _string_id(getattr(message, "id", None))
    content = content_override if content_override is not None else str(getattr(message, "content", ""))
    is_dm = guild_id is None
    return {
        "platform": "discord",
        "event_type": "message_create",
        "event_id": message_id,
        "timestamp": _iso_or_none(getattr(message, "created_at", None)),
        "workspace_id": guild_id,
        "channel_id": channel_id,
        "thread_id": thread_id,
        "user": {
            "id": _string_id(getattr(author, "id", None)) or "unknown",
            "display_name": _display_name(author),
            "is_bot": bool(getattr(author, "bot", False)),
            "roles": _role_metadata(getattr(author, "roles", []) or []),
            "metadata": {},
        },
        "message": {
            "id": message_id,
            "content": content,
            "reply_to_id": _reply_to_id(message),
            "attachments": _observation_attachment_metadata(getattr(message, "attachments", []) or []),
            "mentions": _mention_metadata(getattr(message, "mentions", []) or []),
            "metadata": {},
        },
        "metadata": {
            "guild_id": guild_id,
            "channel_id": channel_id,
            "thread_id": thread_id,
            "message_type": str(getattr(message, "type", "default")),
            "is_dm": is_dm,
            "is_mention": _is_bot_mention(message, bot_user_id),
            "jump_url": getattr(message, "jump_url", None),
        },
    }


def build_slash_observation_event_payload(interaction: Any, prompt: str) -> ObservationEventPayload:
    user = getattr(interaction, "user", None)
    channel = getattr(interaction, "channel", None)
    guild_id = _string_id(getattr(interaction, "guild_id", None))
    channel_id, thread_id = _channel_and_thread_ids(channel, getattr(interaction, "channel_id", None))
    interaction_id = _string_id(getattr(interaction, "id", None))
    return {
        "platform": "discord",
        "event_type": "interaction_create",
        "event_id": interaction_id,
        "timestamp": _iso_or_none(getattr(interaction, "created_at", None)),
        "workspace_id": guild_id,
        "channel_id": channel_id,
        "thread_id": thread_id,
        "user": {
            "id": _string_id(getattr(user, "id", None)) or "unknown",
            "display_name": _display_name(user),
            "is_bot": bool(getattr(user, "bot", False)),
            "roles": _role_metadata(getattr(user, "roles", []) or []),
            "metadata": {},
        },
        "message": {
            "id": interaction_id,
            "content": prompt,
            "reply_to_id": None,
            "attachments": [],
            "mentions": [],
            "metadata": {
                "command": "ask",
            },
        },
        "metadata": {
            "guild_id": guild_id,
            "channel_id": channel_id,
            "thread_id": thread_id,
            "message_type": "slash_command",
            "is_dm": guild_id is None,
            "is_mention": False,
            "jump_url": None,
        },
    }


def build_explicit_respond_request_payload(
    *,
    route: str,
    prompt: str,
    guild_id: str | None,
    channel_id: str | None,
    thread_id: str | None,
    user_id: str,
    display_name: str | None,
    is_bot: bool,
    request_id: str,
    event: ObservationEventPayload | None = None,
) -> RespondRequestPayload:
    return {
        "respond_request_id": request_id,
        "platform": "discord",
        "route": route,
        "prompt": prompt,
        "workspace_id": guild_id,
        "channel_id": channel_id,
        "thread_id": thread_id,
        "user": {
            "id": user_id,
            "display_name": display_name,
            "is_bot": is_bot,
        },
        "event": event,
        "metadata": {
            "explicit": True,
            "route": route,
        },
    }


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


def _observation_attachment_metadata(attachments: list[Any]) -> list[dict[str, Any]]:
    metadata: list[dict[str, Any]] = []
    for attachment in attachments:
        url = getattr(attachment, "url", None)
        metadata.append(
            {
                "filename": getattr(attachment, "filename", None),
                "content_type": getattr(attachment, "content_type", None),
                "size": getattr(attachment, "size", None),
                "url_exists": bool(url),
            }
        )
    return metadata


def _mention_metadata(mentions: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "id": _string_id(getattr(mention, "id", None)) or "unknown",
            "display_name": _display_name(mention),
            "is_bot": bool(getattr(mention, "bot", False)),
        }
        for mention in mentions
    ]


def _role_metadata(roles: list[Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for role in roles:
        is_default = getattr(role, "is_default", False)
        if callable(is_default):
            is_default = is_default()
        if is_default:
            continue
        result.append(
            {
                "id": _string_id(getattr(role, "id", None)) or "unknown",
                "name": getattr(role, "name", None),
            }
        )
    return result


def _reply_to_id(message: Any) -> str | None:
    reference = getattr(message, "reference", None)
    if reference is None:
        return None
    message_id = getattr(reference, "message_id", None)
    if message_id is not None:
        return _string_id(message_id)
    resolved = getattr(reference, "resolved", None)
    return _string_id(getattr(resolved, "id", None))


def _is_bot_mention(message: Any, bot_user_id: str | None) -> bool:
    if not bot_user_id:
        return bool(getattr(message, "mentions", []) or [])
    for mention in getattr(message, "mentions", []) or []:
        if _string_id(getattr(mention, "id", None)) == bot_user_id:
            return True
    content = str(getattr(message, "content", ""))
    return f"<@{bot_user_id}>" in content or f"<@!{bot_user_id}>" in content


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
