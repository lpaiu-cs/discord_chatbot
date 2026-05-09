from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from discord_seo_yu.discord.event_mapper import (
    build_message_request,
    build_observation_event_payload,
    build_slash_command_request,
)


def _user(user_id: int = 7) -> SimpleNamespace:
    return SimpleNamespace(id=user_id, display_name="Tester", bot=False)


def _role(role_id: int, name: str) -> SimpleNamespace:
    return SimpleNamespace(id=role_id, name=name, is_default=lambda: False)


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


def test_discord_message_to_observation_payload() -> None:
    author = _user()
    author.roles = [_role(1, "admin")]
    mention = SimpleNamespace(id=99, display_name="Bot", bot=True)
    message = SimpleNamespace(
        id=555,
        guild=SimpleNamespace(id=33),
        channel=SimpleNamespace(id=44),
        author=author,
        content="<@99> hello",
        created_at=datetime(2026, 5, 10, tzinfo=timezone.utc),
        attachments=[],
        mentions=[mention],
        reference=SimpleNamespace(message_id=444),
        type="default",
        jump_url="https://discord.test/channels/33/44/555",
    )

    payload = build_observation_event_payload(message, bot_user_id="99")

    assert payload["platform"] == "discord"
    assert payload["event_type"] == "message_create"
    assert payload["event_id"] == "555"
    assert payload["workspace_id"] == "33"
    assert payload["channel_id"] == "44"
    assert payload["thread_id"] is None
    assert payload["user"]["roles"] == [{"id": "1", "name": "admin"}]
    assert payload["message"]["reply_to_id"] == "444"
    assert payload["metadata"]["is_mention"] is True
    assert payload["metadata"]["jump_url"] == "https://discord.test/channels/33/44/555"


def test_observation_event_id_is_discord_message_id() -> None:
    message = SimpleNamespace(
        id=987654321,
        guild=None,
        channel=SimpleNamespace(id=22),
        author=_user(),
        content="dm",
        created_at=None,
        attachments=[],
        mentions=[],
        reference=None,
    )

    payload = build_observation_event_payload(message)

    assert payload["event_id"] == "987654321"


def test_observation_attachment_metadata_mapping() -> None:
    attachment = SimpleNamespace(
        filename="file.txt",
        content_type="text/plain",
        size=17,
        url="https://cdn.example.test/file.txt",
    )
    message = SimpleNamespace(
        id=1,
        guild=None,
        channel=SimpleNamespace(id=22),
        author=_user(),
        content="file",
        created_at=None,
        attachments=[attachment],
        mentions=[],
        reference=None,
    )

    payload = build_observation_event_payload(message)

    assert payload["message"]["attachments"] == [
        {
            "filename": "file.txt",
            "content_type": "text/plain",
            "size": 17,
            "url_exists": True,
        }
    ]


def test_observation_dm_guild_thread_mapping() -> None:
    dm_message = SimpleNamespace(
        id=1,
        guild=None,
        channel=SimpleNamespace(id=22),
        author=_user(),
        content="dm",
        created_at=None,
        attachments=[],
        mentions=[],
        reference=None,
    )
    thread_message = SimpleNamespace(
        id=2,
        guild=SimpleNamespace(id=33),
        channel=SimpleNamespace(id=99, parent_id=44),
        author=_user(),
        content="thread",
        created_at=None,
        attachments=[],
        mentions=[],
        reference=None,
    )

    dm_payload = build_observation_event_payload(dm_message)
    thread_payload = build_observation_event_payload(thread_message)

    assert dm_payload["workspace_id"] is None
    assert dm_payload["metadata"]["is_dm"] is True
    assert thread_payload["workspace_id"] == "33"
    assert thread_payload["channel_id"] == "44"
    assert thread_payload["thread_id"] == "99"
