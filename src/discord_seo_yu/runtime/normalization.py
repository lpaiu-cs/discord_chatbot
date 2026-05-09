from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

ProposeAction = Literal["ignore", "suppress", "propose", "respond"]


@dataclass(frozen=True)
class NormalizedProposeResult:
    has_proposal: bool
    action: ProposeAction
    proposal: dict[str, Any] | None
    proposal_id: str | None
    reasons: list[str] = field(default_factory=list)
    blocked_by: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)
    malformed: bool = False


@dataclass(frozen=True)
class NormalizedRespondResult:
    should_speak: bool
    reply: str
    proposal_id: str | None
    response_id: str | None
    speech_act: str | None
    reasons: list[str] = field(default_factory=list)
    blocked_by: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)
    malformed: bool = False


def normalize_propose_result(payload: dict[str, Any]) -> NormalizedProposeResult:
    if not isinstance(payload, dict):
        return NormalizedProposeResult(
            has_proposal=False,
            action="suppress",
            proposal=None,
            proposal_id=None,
            reasons=["malformed_propose_response"],
            raw={},
            malformed=True,
        )
    proposal = payload.get("proposal")
    if proposal is None:
        action = _normalize_action(payload.get("action"), default="suppress")
        return NormalizedProposeResult(
            has_proposal=False,
            action=action,
            proposal=None,
            proposal_id=_string_or_none(payload.get("proposal_id")),
            reasons=_string_list(payload.get("reasons")) or ["no_proposal"],
            blocked_by=_string_list(payload.get("blocked_by")),
            raw=payload,
            malformed=False,
        )
    if not isinstance(proposal, dict):
        return NormalizedProposeResult(
            has_proposal=False,
            action="suppress",
            proposal=None,
            proposal_id=_string_or_none(payload.get("proposal_id")),
            reasons=["malformed_proposal"],
            blocked_by=_string_list(payload.get("blocked_by")),
            raw=payload,
            malformed=True,
        )
    action = _normalize_action(proposal.get("action") or payload.get("action"), default="respond")
    proposal_id = _string_or_none(proposal.get("proposal_id") or payload.get("proposal_id"))
    stale = _is_stale_proposal(proposal)
    blocked_by = _string_list(proposal.get("blocked_by") or payload.get("blocked_by"))
    reasons = _string_list(proposal.get("reasons") or payload.get("reasons"))
    if stale:
        blocked_by.append("stale_proposal")
        reasons.append("stale_or_expired_proposal")
    return NormalizedProposeResult(
        has_proposal=action not in {"ignore", "suppress"} and not stale,
        action=action,
        proposal=proposal,
        proposal_id=proposal_id,
        reasons=reasons,
        blocked_by=blocked_by,
        raw=payload,
        malformed=False,
    )


def normalize_respond_result(payload: dict[str, Any]) -> NormalizedRespondResult:
    if not isinstance(payload, dict):
        return NormalizedRespondResult(
            should_speak=False,
            reply="",
            proposal_id=None,
            response_id=None,
            speech_act=None,
            reasons=["malformed_respond_response"],
            raw={},
            malformed=True,
        )
    should_speak = payload.get("should_speak")
    if not isinstance(should_speak, bool):
        return NormalizedRespondResult(
            should_speak=False,
            reply="",
            proposal_id=_string_or_none(payload.get("proposal_id")),
            response_id=_string_or_none(payload.get("response_id")),
            speech_act=_string_or_none(payload.get("speech_act")),
            reasons=["malformed_should_speak"],
            blocked_by=_string_list(payload.get("blocked_by")),
            raw=payload,
            malformed=True,
        )
    reply = payload.get("reply")
    if not isinstance(reply, str):
        reply = payload.get("message") if isinstance(payload.get("message"), str) else ""
    return NormalizedRespondResult(
        should_speak=should_speak,
        reply=reply,
        proposal_id=_string_or_none(payload.get("proposal_id")),
        response_id=_string_or_none(payload.get("response_id")),
        speech_act=_string_or_none(payload.get("speech_act")),
        reasons=_string_list(payload.get("reasons")),
        blocked_by=_string_list(payload.get("blocked_by")),
        raw=payload,
        malformed=False,
    )


def _normalize_action(value: object, *, default: ProposeAction) -> ProposeAction:
    text = str(value or default).lower()
    if text in {"ignore", "suppress", "propose", "respond"}:
        return text  # type: ignore[return-value]
    return default


def _string_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def _string_or_none(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def _is_stale_proposal(proposal: dict[str, Any]) -> bool:
    if proposal.get("stale") is True or proposal.get("expired") is True:
        return True
    expires_at = proposal.get("expires_at")
    if not isinstance(expires_at, str) or not expires_at.strip():
        return False
    try:
        parsed = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    except ValueError:
        return True
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed <= datetime.now(timezone.utc)
