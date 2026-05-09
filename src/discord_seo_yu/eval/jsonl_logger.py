from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from discord_seo_yu.brain.types import BrainRequest, BrainResponse
from discord_seo_yu.security.hashing import stable_hash
from discord_seo_yu.security.privacy import (
    redact_secret_fields,
    summarize_brain_request,
    summarize_brain_response,
)


class JsonlTurnLogger:
    def __init__(
        self,
        *,
        log_dir: str,
        privacy_hash_salt: str,
        log_raw_input: bool,
    ) -> None:
        self.log_dir = Path(log_dir)
        self.privacy_hash_salt = privacy_hash_salt
        self.log_raw_input = log_raw_input
        self.path = self.log_dir / "turns.jsonl"
        self.discord_events_path = self.log_dir / "discord_events.jsonl"
        self.cogbot_calls_path = self.log_dir / "cogbot_calls.jsonl"
        self.send_decisions_path = self.log_dir / "send_decisions.jsonl"

    def log_turn(
        self,
        *,
        request: BrainRequest,
        response: BrainResponse | None,
        brain_provider: str,
        latency_ms: float,
        error: str | None,
    ) -> None:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        item = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "platform": request.platform,
            "event_type": request.event_type,
            "route_mode": request.routing.mode,
            "guild_id": request.guild_id,
            "channel_id": request.channel_id,
            "thread_id": request.thread_id,
            "user_id_hash": stable_hash(request.user.id, self.privacy_hash_salt),
            "input_text": request.message.content if self.log_raw_input else None,
            "brain_provider": brain_provider,
            "brain_request_summary": summarize_brain_request(request),
            "brain_response_summary": summarize_brain_response(response),
            "latency_ms": round(latency_ms, 3),
            "error": error,
        }
        sanitized = redact_secret_fields(item)
        self._write_jsonl(self.path, sanitized)

    def log_discord_event(
        self,
        *,
        observation: dict[str, object],
        route: str,
        full_mode: bool | None = None,
        provider: str = "cogbot",
        cogbot_ambient_mode: str | None = None,
        duplicate_event_detected: bool = False,
        error: str | None = None,
    ) -> None:
        user = observation.get("user") if isinstance(observation.get("user"), dict) else {}
        message = observation.get("message") if isinstance(observation.get("message"), dict) else {}
        item = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "discord_event_id": observation.get("event_id"),
            "cogbot_observation_id": None,
            "proposal_id": None,
            "respond_request_id": None,
            "response_id": None,
            "guild_id": observation.get("workspace_id"),
            "channel_id": observation.get("channel_id"),
            "thread_id": observation.get("thread_id"),
            "user_id_hash": _hash_or_none(user.get("id"), self.privacy_hash_salt),
            "route": route,
            "provider": provider,
            "full_mode": full_mode,
            "cogbot_ambient_mode": cogbot_ambient_mode or "unknown",
            "cogbot_endpoint": None,
            "cogbot_latency_ms": None,
            "should_speak": None,
            "shadow_mode": None,
            "would_send": None,
            "sent": None,
            "blocked_by_runtime_guard": False,
            "duplicate_event_detected": duplicate_event_detected,
            "input_text": message.get("content") if self.log_raw_input else None,
            "error": error,
        }
        self._write_jsonl(self.discord_events_path, redact_secret_fields(item))

    def log_cogbot_call(
        self,
        *,
        endpoint: str,
        latency_ms: float,
        route: str,
        guild_id: str | None = None,
        channel_id: str | None = None,
        thread_id: str | None = None,
        user_id: str | None = None,
        discord_event_id: str | None = None,
        cogbot_observation_id: str | None = None,
        proposal_id: str | None = None,
        respond_request_id: str | None = None,
        response_id: str | None = None,
        should_speak: bool | None = None,
        provider: str = "cogbot",
        full_mode: bool | None = None,
        cogbot_ambient_mode: str | None = None,
        cogbot_suppressed: bool | None = None,
        runtime_blocked: bool | None = None,
        cogbot_reasons: list[str] | None = None,
        cogbot_blocked_by: list[str] | None = None,
        error: str | None = None,
    ) -> None:
        rounded_latency_ms = round(latency_ms, 3)
        item = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "discord_event_id": discord_event_id,
            "cogbot_observation_id": cogbot_observation_id,
            "proposal_id": proposal_id,
            "respond_request_id": respond_request_id,
            "response_id": response_id,
            "guild_id": guild_id,
            "channel_id": channel_id,
            "thread_id": thread_id,
            "user_id_hash": _hash_or_none(user_id, self.privacy_hash_salt),
            "route": route,
            "provider": provider,
            "full_mode": full_mode,
            "cogbot_ambient_mode": cogbot_ambient_mode or "unknown",
            "cogbot_endpoint": endpoint,
            "cogbot_latency_ms": rounded_latency_ms,
            "latency_ms": rounded_latency_ms,
            "should_speak": should_speak,
            "shadow_mode": None,
            "would_send": None,
            "sent": None,
            "blocked_by_runtime_guard": False,
            "cogbot_suppressed": cogbot_suppressed,
            "runtime_blocked": runtime_blocked,
            "cogbot_reasons": cogbot_reasons or [],
            "cogbot_blocked_by": cogbot_blocked_by or [],
            "error": error,
        }
        self._write_jsonl(self.cogbot_calls_path, redact_secret_fields(item))

    def log_send_decision(
        self,
        *,
        route: str,
        guild_id: str | None,
        channel_id: str | None,
        thread_id: str | None,
        user_id: str | None = None,
        discord_event_id: str | None = None,
        cogbot_observation_id: str | None = None,
        proposal_id: str | None = None,
        respond_request_id: str | None = None,
        response_id: str | None = None,
        should_speak: bool | None = None,
        shadow_mode: bool,
        would_send: bool,
        sent: bool,
        blocked_by_runtime_guard: bool,
        full_mode: bool | None = None,
        provider: str = "cogbot",
        cogbot_ambient_mode: str | None = None,
        send_message_id: str | None = None,
        cogbot_suppressed: bool | None = None,
        runtime_blocked: bool | None = None,
        cogbot_reasons: list[str] | None = None,
        cogbot_blocked_by: list[str] | None = None,
        bot_self_observe_sent: bool | None = None,
        bot_self_observe_error: str | None = None,
        stale_proposal_detected: bool | None = None,
        duplicate_event_detected: bool | None = None,
        suppress_reasons: list[str] | None = None,
        reply: str | None = None,
        error: str | None = None,
    ) -> None:
        item = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "discord_event_id": discord_event_id,
            "cogbot_observation_id": cogbot_observation_id,
            "proposal_id": proposal_id,
            "respond_request_id": respond_request_id,
            "response_id": response_id,
            "guild_id": guild_id,
            "channel_id": channel_id,
            "thread_id": thread_id,
            "user_id_hash": _hash_or_none(user_id, self.privacy_hash_salt),
            "route": route,
            "provider": provider,
            "full_mode": full_mode,
            "cogbot_ambient_mode": cogbot_ambient_mode or "unknown",
            "cogbot_endpoint": None,
            "cogbot_latency_ms": None,
            "should_speak": should_speak,
            "shadow_mode": shadow_mode,
            "would_send": would_send,
            "sent": sent,
            "send_message_id": send_message_id,
            "blocked_by_runtime_guard": blocked_by_runtime_guard,
            "cogbot_suppressed": cogbot_suppressed,
            "runtime_blocked": runtime_blocked,
            "cogbot_reasons": cogbot_reasons or [],
            "cogbot_blocked_by": cogbot_blocked_by or [],
            "bot_self_observe_sent": bot_self_observe_sent,
            "bot_self_observe_error": bot_self_observe_error,
            "stale_proposal_detected": stale_proposal_detected,
            "duplicate_event_detected": duplicate_event_detected,
            "suppress_reasons": suppress_reasons or [],
            "reply_summary": {
                "length": len(reply or ""),
                "preview": (reply or "")[:120] if self.log_raw_input else None,
            },
            "error": error,
        }
        self._write_jsonl(self.send_decisions_path, redact_secret_fields(item))

    def _write_jsonl(self, path: Path, item: dict[str, object]) -> None:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")


def _hash_or_none(value: object, salt: str) -> str | None:
    if value is None:
        return None
    return stable_hash(str(value), salt)
