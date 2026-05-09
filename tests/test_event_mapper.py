from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from discord_seo_yu.discord.event_mapper import (
    build_message_request,
    build_slash_command_request,
)


def _user(user_id: int = 7) -> SimpleNamespace:
    return SimpleNamespace(id=user_id, display_name="Tester", bot=False)


def test_slash_command_input_to_brain_request() -> None:
    interaction = SimpleNamespace(
        id=123,
        guild_id=456,
        channel_id=789,
        channel=SimpleNamespace(id=789),
        user=_user(),
        created_at=datetime(2026, 5, 9, tzinfo=timezone.utc),
    )

    request = build_slash_command_request(interaction, "hello")

    assert request.platform == "discord"
    assert request.event_type == "slash_command"
    assert request.guild_id == "456"
    assert request.channel_id == "789"
    assert request.routing.mode == "slash"
    assert request.message.content == "hello"


def test_dm_input_to_brain_request() -> None:
    message = SimpleNamespace(
        id=1,
        guild=None,
        channel=SimpleNamespace(id=22),
        author=_user(),
        content="dm hello",
        created_at=None,
        attachments=[],
    )

    request = build_message_request(message, mode="dm")

    assert request.guild_id is None
    assert request.channel_id == "22"
    assert request.routing.mode == "dm"
    assert request.routing.reply_policy == "private"
    assert request.message.content == "dm hello"


def test_mention_input_to_brain_request() -> None:
    message = SimpleNamespace(
        id=2,
        guild=SimpleNamespace(id=33),
        channel=SimpleNamespace(id=44),
        author=_user(),
        content="<@99> hello",
        created_at=None,
        attachments=[],
    )

    request = build_message_request(message, mode="mention", content_override="hello")

    assert request.guild_id == "33"
    assert request.channel_id == "44"
    assert request.routing.mode == "mention"
    assert request.routing.reply_policy == "public"
    assert request.message.content == "hello"


def test_attachment_metadata_mapping() -> None:
    attachment = SimpleNamespace(
        filename="image.png",
        content_type="image/png",
        size=1024,
        url="https://cdn.example.test/image.png",
    )
    message = SimpleNamespace(
        id=3,
        guild=None,
        channel=SimpleNamespace(id=55),
        author=_user(),
        content="with attachment",
        created_at=None,
        attachments=[attachment],
    )

    request = build_message_request(message, mode="dm")

    assert request.message.attachments == [
        {
            "filename": "image.png",
            "content_type": "image/png",
            "size": 1024,
            "has_url": True,
        }
    ]
