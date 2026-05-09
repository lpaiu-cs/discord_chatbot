from __future__ import annotations

from discord_seo_yu.runtime.normalization import normalize_respond_result


def test_should_speak_false_no_send() -> None:
    result = normalize_respond_result({"should_speak": False, "reply": "", "reasons": ["silence"]})

    assert result.should_speak is False
    assert result.reasons == ["silence"]


def test_should_speak_true_with_reply_send_candidate() -> None:
    result = normalize_respond_result(
        {"should_speak": True, "reply": "hello", "proposal_id": "p-1", "response_id": "r-1"}
    )

    assert result.should_speak is True
    assert result.reply == "hello"
    assert result.proposal_id == "p-1"
    assert result.response_id == "r-1"


def test_empty_reply_no_send_candidate() -> None:
    result = normalize_respond_result({"should_speak": True, "reply": ""})

    assert result.should_speak is True
    assert result.reply == ""


def test_malformed_response_no_send() -> None:
    result = normalize_respond_result({"reply": "missing should_speak"})

    assert result.should_speak is False
    assert result.malformed is True
