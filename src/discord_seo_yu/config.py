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
    discord_admin_users: tuple[str, ...] = ()
    bot_reply_mode: str = "mention_or_dm"
    bot_enable_message_content: bool = False
    bot_log_dir: str = "logs"
    bot_env: str = "dev"
    brain_provider: str = "mock"
    brain_http_url: str = "http://127.0.0.1:8000"
    brain_http_timeout_seconds: float = 30.0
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

        return cls(
            discord_bot_token=token,
            discord_allowed_guilds=_parse_csv(source.get("DISCORD_ALLOWED_GUILDS")),
            discord_admin_users=_parse_csv(source.get("DISCORD_ADMIN_USERS")),
            bot_reply_mode=source.get("BOT_REPLY_MODE", "mention_or_dm"),
            bot_enable_message_content=_parse_bool(
                source.get("BOT_ENABLE_MESSAGE_CONTENT"),
                default=False,
            ),
            bot_log_dir=source.get("BOT_LOG_DIR", "logs"),
            bot_env=source.get("BOT_ENV", "dev"),
            brain_provider=source.get("BRAIN_PROVIDER", "mock").strip().lower(),
            brain_http_url=source.get("BRAIN_HTTP_URL", "http://127.0.0.1:8000"),
            brain_http_timeout_seconds=_parse_float(
                source.get("BRAIN_HTTP_TIMEOUT_SECONDS"),
                default=30.0,
                field="BRAIN_HTTP_TIMEOUT_SECONDS",
            ),
            privacy_hash_salt=source.get("PRIVACY_HASH_SALT", "dev-only-change-me"),
            log_raw_input=_parse_bool(source.get("LOG_RAW_INPUT"), default=True),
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
            "discord_admin_users": self.discord_admin_users,
            "bot_reply_mode": self.bot_reply_mode,
            "bot_enable_message_content": self.bot_enable_message_content,
            "bot_log_dir": self.bot_log_dir,
            "bot_env": self.bot_env,
            "brain_provider": self.brain_provider,
            "brain_http_url": self.brain_http_url,
            "brain_http_timeout_seconds": self.brain_http_timeout_seconds,
            "privacy_hash_salt": "***masked***" if self.privacy_hash_salt else "",
            "log_raw_input": self.log_raw_input,
        }

    def __repr__(self) -> str:
        fields = ", ".join(f"{key}={value!r}" for key, value in self.to_safe_dict().items())
        return f"BotConfig({fields})"
