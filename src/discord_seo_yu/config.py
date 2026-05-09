from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


class ConfigError(ValueError):
    """Raised when required or invalid configuration is detected."""


def _parse_csv(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


def _parse_bool(value: str | None, *, default: bool) -> bool:
    if value is None or value == "":
        return default
    lowered = value.strip().lower()
    if lowered in {"1", "true", "yes", "y", "on"}:
        return True
    if lowered in {"0", "false", "no", "n", "off"}:
        return False
    raise ConfigError(f"Invalid boolean value: {value!r}")


def _parse_float(value: str | None, *, default: float, field: str) -> float:
    if value is None or value == "":
        return default
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ConfigError(f"{field} must be a number.") from exc
    if parsed <= 0:
        raise ConfigError(f"{field} must be greater than zero.")
    return parsed


def _parse_non_negative_float(value: str | None, *, default: float, field: str) -> float:
    if value is None or value == "":
        return default
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ConfigError(f"{field} must be a number.") from exc
    if parsed < 0:
        raise ConfigError(f"{field} must be zero or greater.")
    return parsed


def _parse_int(value: str | None, *, default: int, field: str) -> int:
    if value is None or value == "":
        return default
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ConfigError(f"{field} must be an integer.") from exc
    if parsed < 0:
        raise ConfigError(f"{field} must be zero or greater.")
    return parsed


def load_env_file(path: str | Path = ".env", *, env: os._Environ[str] | None = None) -> None:
    """Load simple KEY=VALUE pairs without adding a runtime dependency."""

    target_env = env if env is not None else os.environ
    env_path = Path(path)
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        target_env.setdefault(key, value)


@dataclass(frozen=True, repr=False)
class BotConfig:
    discord_bot_token: str
    discord_allowed_guilds: tuple[str, ...] = ()
    discord_allowed_channels: tuple[str, ...] = ()
    discord_admin_users: tuple[str, ...] = ()
    bot_reply_mode: str = "social_brain"
    bot_enable_message_content: bool = True
    bot_log_dir: str = "logs"
    bot_env: str = "dev"
    brain_provider: str = "cogbot"
    brain_http_url: str = "http://127.0.0.1:8000"
    brain_http_timeout_seconds: float = 30.0
    cogbot_brain_url: str = "http://127.0.0.1:8000"
    cogbot_expected_ambient_mode: str | None = None
    cogbot_require_ambient_mode_match: bool = False
    cogbot_health_timeout_seconds: float = 5.0
    cogbot_observe_timeout_seconds: float = 10.0
    cogbot_propose_timeout_seconds: float = 10.0
    cogbot_respond_timeout_seconds: float = 45.0
    cogbot_observe_enabled: bool = True
    cogbot_proactive_enabled: bool = True
    cogbot_propose_interval_seconds: float = 45.0
    cogbot_observe_self_messages: bool = True
    discord_hard_send_cooldown_seconds: float = 30.0
    discord_max_bot_messages_per_hour: int = 8
    discord_shadow_mode: bool = True
    discord_shadow_mode_explicit: bool = False
    discord_allowed_channels_require_single: bool = False
    log_raw_input_explicit: bool = False
    privacy_hash_salt: str = "dev-only-change-me"
    log_raw_input: bool = True

    @classmethod
    def from_env(
        cls,
        env: Mapping[str, str] | None = None,
        *,
        require_token: bool = True,
    ) -> "BotConfig":
        source = env if env is not None else os.environ
        token = source.get("DISCORD_BOT_TOKEN", "")
        if require_token and not token:
            raise ConfigError("DISCORD_BOT_TOKEN is required.")
        reply_mode = source.get("BOT_REPLY_MODE", "social_brain")
        default_provider = "cogbot" if reply_mode == "social_brain" else "mock"

        return cls(
            discord_bot_token=token,
            discord_allowed_guilds=_parse_csv(source.get("DISCORD_ALLOWED_GUILDS")),
            discord_allowed_channels=_parse_csv(source.get("DISCORD_ALLOWED_CHANNELS")),
            discord_admin_users=_parse_csv(source.get("DISCORD_ADMIN_USERS")),
            bot_reply_mode=reply_mode,
            bot_enable_message_content=_parse_bool(
                source.get("BOT_ENABLE_MESSAGE_CONTENT"),
                default=True,
            ),
            bot_log_dir=source.get("BOT_LOG_DIR", "logs"),
            bot_env=source.get("BOT_ENV", "dev"),
            brain_provider=source.get("BRAIN_PROVIDER", default_provider).strip().lower(),
            brain_http_url=source.get("BRAIN_HTTP_URL", "http://127.0.0.1:8000"),
            brain_http_timeout_seconds=_parse_float(
                source.get("BRAIN_HTTP_TIMEOUT_SECONDS"),
                default=30.0,
                field="BRAIN_HTTP_TIMEOUT_SECONDS",
            ),
            cogbot_brain_url=source.get("COGBOT_BRAIN_URL", "http://127.0.0.1:8000"),
            cogbot_expected_ambient_mode=_optional_non_empty(
                source.get("COGBOT_EXPECTED_AMBIENT_MODE")
            ),
            cogbot_require_ambient_mode_match=_parse_bool(
                source.get("COGBOT_REQUIRE_AMBIENT_MODE_MATCH"),
                default=False,
            ),
            cogbot_health_timeout_seconds=_parse_float(
                source.get("COGBOT_HEALTH_TIMEOUT_SECONDS"),
                default=5.0,
                field="COGBOT_HEALTH_TIMEOUT_SECONDS",
            ),
            cogbot_observe_timeout_seconds=_parse_float(
                source.get("COGBOT_OBSERVE_TIMEOUT_SECONDS"),
                default=10.0,
                field="COGBOT_OBSERVE_TIMEOUT_SECONDS",
            ),
            cogbot_propose_timeout_seconds=_parse_float(
                source.get("COGBOT_PROPOSE_TIMEOUT_SECONDS"),
                default=10.0,
                field="COGBOT_PROPOSE_TIMEOUT_SECONDS",
            ),
            cogbot_respond_timeout_seconds=_parse_float(
                source.get("COGBOT_RESPOND_TIMEOUT_SECONDS"),
                default=45.0,
                field="COGBOT_RESPOND_TIMEOUT_SECONDS",
            ),
            cogbot_observe_enabled=_parse_bool(source.get("COGBOT_OBSERVE_ENABLED"), default=True),
            cogbot_proactive_enabled=_parse_bool(source.get("COGBOT_PROACTIVE_ENABLED"), default=True),
            cogbot_propose_interval_seconds=_parse_float(
                source.get("COGBOT_PROPOSE_INTERVAL_SECONDS"),
                default=45.0,
                field="COGBOT_PROPOSE_INTERVAL_SECONDS",
            ),
            cogbot_observe_self_messages=_parse_bool(
                source.get("COGBOT_OBSERVE_SELF_MESSAGES"),
                default=True,
            ),
            discord_hard_send_cooldown_seconds=_parse_non_negative_float(
                source.get("DISCORD_HARD_SEND_COOLDOWN_SECONDS"),
                default=30.0,
                field="DISCORD_HARD_SEND_COOLDOWN_SECONDS",
            ),
            discord_max_bot_messages_per_hour=_parse_int(
                source.get("DISCORD_MAX_BOT_MESSAGES_PER_HOUR"),
                default=8,
                field="DISCORD_MAX_BOT_MESSAGES_PER_HOUR",
            ),
            discord_shadow_mode=_parse_bool(source.get("DISCORD_SHADOW_MODE"), default=True),
            discord_shadow_mode_explicit="DISCORD_SHADOW_MODE" in source,
            discord_allowed_channels_require_single=_parse_bool(
                source.get("DISCORD_ALLOWED_CHANNELS_REQUIRE_SINGLE"),
                default=False,
            ),
            privacy_hash_salt=source.get("PRIVACY_HASH_SALT", "dev-only-change-me"),
            log_raw_input=_parse_bool(source.get("LOG_RAW_INPUT"), default=True),
            log_raw_input_explicit="LOG_RAW_INPUT" in source,
        )

    @property
    def masked_token(self) -> str:
        if not self.discord_bot_token:
            return ""
        return "***masked***"

    def to_safe_dict(self) -> dict[str, object]:
        return {
            "discord_bot_token": self.masked_token,
            "discord_allowed_guilds": self.discord_allowed_guilds,
            "discord_allowed_channels": self.discord_allowed_channels,
            "discord_admin_users": self.discord_admin_users,
            "bot_reply_mode": self.bot_reply_mode,
            "bot_enable_message_content": self.bot_enable_message_content,
            "bot_log_dir": self.bot_log_dir,
            "bot_env": self.bot_env,
            "brain_provider": self.brain_provider,
            "brain_http_url": self.brain_http_url,
            "brain_http_timeout_seconds": self.brain_http_timeout_seconds,
            "cogbot_brain_url": self.cogbot_brain_url,
            "cogbot_expected_ambient_mode": self.cogbot_expected_ambient_mode,
            "cogbot_require_ambient_mode_match": self.cogbot_require_ambient_mode_match,
            "cogbot_health_timeout_seconds": self.cogbot_health_timeout_seconds,
            "cogbot_observe_timeout_seconds": self.cogbot_observe_timeout_seconds,
            "cogbot_propose_timeout_seconds": self.cogbot_propose_timeout_seconds,
            "cogbot_respond_timeout_seconds": self.cogbot_respond_timeout_seconds,
            "cogbot_observe_enabled": self.cogbot_observe_enabled,
            "cogbot_proactive_enabled": self.cogbot_proactive_enabled,
            "cogbot_propose_interval_seconds": self.cogbot_propose_interval_seconds,
            "cogbot_observe_self_messages": self.cogbot_observe_self_messages,
            "discord_hard_send_cooldown_seconds": self.discord_hard_send_cooldown_seconds,
            "discord_max_bot_messages_per_hour": self.discord_max_bot_messages_per_hour,
            "discord_shadow_mode": self.discord_shadow_mode,
            "discord_shadow_mode_explicit": self.discord_shadow_mode_explicit,
            "discord_allowed_channels_require_single": self.discord_allowed_channels_require_single,
            "privacy_hash_salt": "***masked***" if self.privacy_hash_salt else "",
            "log_raw_input": self.log_raw_input,
            "log_raw_input_explicit": self.log_raw_input_explicit,
        }

    def __repr__(self) -> str:
        fields = ", ".join(f"{key}={value!r}" for key, value in self.to_safe_dict().items())
        return f"BotConfig({fields})"

    @property
    def full_mode_requested(self) -> bool:
        return (
            self.brain_provider == "cogbot"
            and self.bot_reply_mode == "social_brain"
            and self.cogbot_expected_ambient_mode == "full"
        )


def validate_full_mode_config(config: BotConfig, *, require_token: bool = True) -> list[str]:
    errors: list[str] = []
    if require_token and not config.discord_bot_token:
        errors.append("DISCORD_BOT_TOKEN is required for full mode startup.")
    if config.brain_provider != "cogbot":
        errors.append("BRAIN_PROVIDER must be cogbot for full mode.")
    if not config.cogbot_brain_url:
        errors.append("COGBOT_BRAIN_URL is required.")
    if config.cogbot_expected_ambient_mode != "full":
        errors.append("COGBOT_EXPECTED_AMBIENT_MODE must be full.")
    if not config.discord_shadow_mode_explicit:
        errors.append("DISCORD_SHADOW_MODE must be explicitly set to false for full mode.")
    elif config.discord_shadow_mode:
        errors.append("DISCORD_SHADOW_MODE must be false for full mode.")
    if not config.cogbot_observe_enabled:
        errors.append("COGBOT_OBSERVE_ENABLED must be true.")
    if not config.cogbot_proactive_enabled:
        errors.append("COGBOT_PROACTIVE_ENABLED must be true.")
    if not config.bot_enable_message_content:
        errors.append("BOT_ENABLE_MESSAGE_CONTENT must be true.")
    if not config.discord_allowed_channels:
        errors.append("DISCORD_ALLOWED_CHANNELS must include the research channel.")
    if config.discord_allowed_channels_require_single and len(config.discord_allowed_channels) != 1:
        errors.append(
            "DISCORD_ALLOWED_CHANNELS_REQUIRE_SINGLE=true requires exactly one allowed channel."
        )
    if config.discord_hard_send_cooldown_seconds <= 0:
        errors.append("DISCORD_HARD_SEND_COOLDOWN_SECONDS must be greater than zero.")
    if config.discord_max_bot_messages_per_hour < 1:
        errors.append("DISCORD_MAX_BOT_MESSAGES_PER_HOUR must be at least 1.")
    if config.cogbot_propose_interval_seconds <= 0:
        errors.append("COGBOT_PROPOSE_INTERVAL_SECONDS must be greater than zero.")
    if not config.log_raw_input_explicit:
        errors.append("LOG_RAW_INPUT must be explicitly set for full mode.")
    return errors


def _optional_non_empty(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None
