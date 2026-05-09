from __future__ import annotations

from discord_seo_yu.runtime.normalization import normalize_propose_result


def test_empty_response_no_respond() -> None:
    result = normalize_propose_result({})

    assert result.has_proposal is False
    assert result.action == "suppress"


def test_action_suppress_no_respond() -> None:
    result = normalize_propose_result({"action": "suppress", "reasons": ["quiet"]})

    assert result.has_proposal is False
    assert result.reasons == ["quiet"]


def test_action_ignore_no_respond() -> None:
    result = normalize_propose_result({"action": "ignore"})

    assert result.has_proposal is False
    assert result.action == "ignore"


def test_valid_intervention_proposal_respond() -> None:
    result = normalize_propose_result(
        {"proposal": {"proposal_id": "p-1", "action": "respond", "speech_act": "nudge"}}
    )

    assert result.has_proposal is True
    assert result.proposal_id == "p-1"
    assert result.proposal is not None


def test_malformed_response_no_send() -> None:
    result = normalize_propose_result({"proposal": "not-a-dict"})

    assert result.has_proposal is False
    assert result.malformed is True


def test_stale_proposal_no_send() -> None:
    result = normalize_propose_result(
        {"proposal": {"proposal_id": "p-old", "action": "respond", "expired": True}}
    )

    assert result.has_proposal is False
    assert "stale_proposal" in result.blocked_by
