from __future__ import annotations

import json

from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.security.hashing import stable_hash


def test_cogbot_call_log(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=True)

    logger.log_cogbot_call(
        endpoint="/observe",
        latency_ms=12.34,
        route="message_create",
        guild_id="g",
        channel_id="c",
        thread_id=None,
        user_id="user-1",
        discord_event_id="m-1",
        cogbot_observation_id="obs-1",
        error=None,
    )

    item = json.loads((tmp_path / "cogbot_calls.jsonl").read_text(encoding="utf-8"))
    assert item["cogbot_endpoint"] == "/observe"
    assert item["cogbot_latency_ms"] == 12.34
    assert item["user_id_hash"] == stable_hash("user-1", "salt")


def test_send_decision_log(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=True)

    logger.log_send_decision(
        route="scheduler",
        guild_id="g",
        channel_id="c",
        thread_id=None,
        user_id="user-1",
        proposal_id="p-1",
        response_id="r-1",
        should_speak=True,
        shadow_mode=True,
        would_send=True,
        sent=False,
        blocked_by_runtime_guard=False,
        reply="hello",
    )

    item = json.loads((tmp_path / "send_decisions.jsonl").read_text(encoding="utf-8"))
    assert item["shadow_mode"] is True
    assert item["would_send"] is True
    assert item["sent"] is False
    assert item["proposal_id"] == "p-1"


def test_discord_event_user_id_hash_and_no_raw_id(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=True)

    logger.log_discord_event(
        observation={
            "event_id": "m-1",
            "workspace_id": "g",
            "channel_id": "c",
            "thread_id": None,
            "user": {"id": "raw-user"},
            "message": {"content": "hello"},
        },
        route="message_create",
    )

    raw_line = (tmp_path / "discord_events.jsonl").read_text(encoding="utf-8")
    item = json.loads(raw_line)
    assert item["user_id_hash"] == stable_hash("raw-user", "salt")
    assert "raw-user" not in raw_line


def test_log_raw_input_false_for_discord_event(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=False)

    logger.log_discord_event(
        observation={
            "event_id": "m-1",
            "workspace_id": "g",
            "channel_id": "c",
            "thread_id": None,
            "user": {"id": "user-1"},
            "message": {"content": "do not store"},
        },
        route="message_create",
    )

    item = json.loads((tmp_path / "discord_events.jsonl").read_text(encoding="utf-8"))
    assert item["input_text"] is None
