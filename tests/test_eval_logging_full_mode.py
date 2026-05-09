from __future__ import annotations

import json

from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.security.hashing import stable_hash


def test_full_mode_send_decision_fields_and_secret_redaction(tmp_path) -> None:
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
        shadow_mode=False,
        would_send=True,
        sent=True,
        blocked_by_runtime_guard=False,
        full_mode=True,
        provider="cogbot",
        cogbot_ambient_mode="full",
        send_message_id="m-1",
        cogbot_suppressed=False,
        runtime_blocked=False,
        bot_self_observe_sent=True,
        reply="hello",
        error=None,
    )

    item = json.loads((tmp_path / "send_decisions.jsonl").read_text(encoding="utf-8"))
    assert item["full_mode"] is True
    assert item["shadow_mode"] is False
    assert item["provider"] == "cogbot"
    assert item["sent"] is True
    assert item["would_send"] is True
    assert item["user_id_hash"] == stable_hash("user-1", "salt")


def test_cogbot_call_full_mode_fields(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=False)

    logger.log_cogbot_call(
        endpoint="/respond",
        latency_ms=3.0,
        route="scheduler",
        provider="cogbot",
        full_mode=True,
        cogbot_ambient_mode="full",
        should_speak=False,
        cogbot_suppressed=True,
        cogbot_reasons=["normal_silence"],
    )

    item = json.loads((tmp_path / "cogbot_calls.jsonl").read_text(encoding="utf-8"))
    assert item["full_mode"] is True
    assert item["provider"] == "cogbot"
    assert item["cogbot_suppressed"] is True
    assert item["cogbot_reasons"] == ["normal_silence"]
