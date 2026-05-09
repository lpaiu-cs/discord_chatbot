from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from discord_seo_yu.brain.cogbot_provider import CogbotProvider
from discord_seo_yu.config import BotConfig, validate_full_mode_config


@dataclass(frozen=True)
class PreflightResult:
    ok: bool
    provider: str
    full_mode: bool
    cogbot_ambient_mode: str | None = None
    checks: dict[str, bool] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    health: dict[str, Any] = field(default_factory=dict)
    latency_ms: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "provider": self.provider,
            "full_mode": self.full_mode,
            "cogbot_ambient_mode": self.cogbot_ambient_mode or "unknown",
            "checks": self.checks,
            "warnings": self.warnings,
            "errors": self.errors,
            "health": self.health,
            "latency_ms": self.latency_ms,
        }


async def run_full_mode_preflight(
    config: BotConfig,
    provider: CogbotProvider,
    *,
    require_token: bool = True,
) -> PreflightResult:
    errors = validate_full_mode_config(config, require_token=require_token)
    warnings: list[str] = []
    checks = {
        "provider_is_cogbot": config.brain_provider == "cogbot",
        "cogbot_url_set": bool(config.cogbot_brain_url),
        "shadow_mode_false": config.discord_shadow_mode_explicit and not config.discord_shadow_mode,
        "observe_enabled": config.cogbot_observe_enabled,
        "proactive_enabled": config.cogbot_proactive_enabled,
        "message_content_enabled": config.bot_enable_message_content,
        "allowed_channel_set": bool(config.discord_allowed_channels),
        "hard_cooldown_positive": config.discord_hard_send_cooldown_seconds > 0,
        "max_per_hour_positive": config.discord_max_bot_messages_per_hour >= 1,
        "propose_interval_positive": config.cogbot_propose_interval_seconds > 0,
        "log_raw_input_explicit": config.log_raw_input_explicit,
    }

    started = time.perf_counter()
    health = await provider.health()
    latency_ms = (time.perf_counter() - started) * 1000
    if not isinstance(health, dict):
        health = {"ok": False, "error": "invalid health result"}
    checks["health_responded"] = not bool(health.get("fallback"))
    checks["health_ok"] = bool(health.get("ok"))
    if not checks["health_responded"]:
        errors.append(str(health.get("error") or "cogbot health did not respond"))
    elif not checks["health_ok"]:
        errors.append(str(health.get("detail") or health.get("error") or "cogbot health is not ok"))

    ambient_mode = extract_ambient_mode(health)
    expected = config.cogbot_expected_ambient_mode
    if expected:
        if ambient_mode is None:
            warning = "cogbot /health did not expose ambient mode"
            warnings.append(warning)
            if config.cogbot_require_ambient_mode_match:
                errors.append(warning)
        elif ambient_mode != expected:
            errors.append(f"cogbot ambient mode is {ambient_mode!r}, expected {expected!r}.")
    checks["ambient_mode_full"] = ambient_mode == "full"

    return PreflightResult(
        ok=not errors,
        provider=provider.name,
        full_mode=config.full_mode_requested,
        cogbot_ambient_mode=ambient_mode,
        checks=checks,
        warnings=warnings,
        errors=errors,
        health=health,
        latency_ms=round(latency_ms, 3),
    )


def extract_ambient_mode(health: dict[str, Any]) -> str | None:
    for key in ("ambient_mode", "cogbot_ambient_mode", "mode"):
        value = health.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    ambient = health.get("ambient")
    if isinstance(ambient, dict):
        value = ambient.get("mode")
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None
