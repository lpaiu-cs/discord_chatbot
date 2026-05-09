from __future__ import annotations

from typing import Any

from discord_seo_yu.brain.types import BrainRequest, BrainResponse

SECRET_KEY_FRAGMENTS = (
    "token",
    "secret",
    "authorization",
    "api_key",
    "apikey",
    "password",
)


def redact_secret_fields(value: Any) -> Any:
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            lowered = str(key).lower()
            if any(fragment in lowered for fragment in SECRET_KEY_FRAGMENTS):
                redacted[key] = "***redacted***"
            else:
                redacted[key] = redact_secret_fields(item)
        return redacted
    if isinstance(value, list):
        return [redact_secret_fields(item) for item in value]
    return value


def summarize_brain_request(request: BrainRequest) -> dict[str, Any]:
    return {
        "platform": request.platform,
        "event_type": request.event_type,
        "route_mode": request.routing.mode,
        "reply_policy": request.routing.reply_policy,
        "content_length": len(request.message.content),
        "attachment_count": len(request.message.attachments),
        "context_keys": sorted(request.context.keys()),
    }


def summarize_brain_response(response: BrainResponse | None) -> dict[str, Any] | None:
    if response is None:
        return None
    return {
        "reply_length": len(response.reply),
        "debug_keys": sorted(response.debug.keys()),
        "has_raw": response.raw is not None,
    }
