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
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(sanitized, ensure_ascii=False, sort_keys=True) + "\n")
