from __future__ import annotations

import json

from discord_seo_yu.brain.types import (
    BrainMessage,
    BrainRequest,
    BrainResponse,
    BrainRouting,
    BrainUser,
)
from discord_seo_yu.eval.jsonl_logger import JsonlTurnLogger
from discord_seo_yu.security.hashing import stable_hash


def _request() -> BrainRequest:
    return BrainRequest(
        platform="discord",
        event_type="slash_command",
        guild_id="guild-1",
        channel_id="channel-1",
        thread_id=None,
        user=BrainUser(id="raw-user-id", display_name="Tester", is_bot=False),
        message=BrainMessage(
            id="message-1",
            content="secret prompt",
            created_at=None,
            attachments=[{"filename": "a.txt", "has_url": True}],
        ),
        routing=BrainRouting(mode="slash", reply_policy="public", memory_scope=["user:raw-user-id"]),
        context={"token": "do-not-log"},
    )


def test_jsonl_file_created(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=True)

    logger.log_turn(
        request=_request(),
        response=BrainResponse(reply="ok", debug={}, raw=None),
        brain_provider="mock",
        latency_ms=1.2,
        error=None,
    )

    assert (tmp_path / "turns.jsonl").exists()


def test_user_id_hashed_and_raw_id_not_logged(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=True)
    logger.log_turn(
        request=_request(),
        response=BrainResponse(reply="ok", debug={}, raw=None),
        brain_provider="mock",
        latency_ms=1.2,
        error=None,
    )

    raw_line = (tmp_path / "turns.jsonl").read_text(encoding="utf-8")
    item = json.loads(raw_line)

    assert item["user_id_hash"] == stable_hash("raw-user-id", "salt")
    assert "raw-user-id" not in raw_line


def test_log_raw_input_false_omits_input_text(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=False)
    logger.log_turn(
        request=_request(),
        response=BrainResponse(reply="ok", debug={}, raw=None),
        brain_provider="mock",
        latency_ms=1.2,
        error=None,
    )

    item = json.loads((tmp_path / "turns.jsonl").read_text(encoding="utf-8"))

    assert item["input_text"] is None


def test_secret_field_not_logged(tmp_path) -> None:
    logger = JsonlTurnLogger(log_dir=str(tmp_path), privacy_hash_salt="salt", log_raw_input=True)
    logger.log_turn(
        request=_request(),
        response=BrainResponse(reply="ok", debug={"api_key": "nope"}, raw={"token": "nope"}),
        brain_provider="mock",
        latency_ms=1.2,
        error=None,
    )

    raw_line = (tmp_path / "turns.jsonl").read_text(encoding="utf-8")

    assert "do-not-log" not in raw_line
    assert "nope" not in raw_line
