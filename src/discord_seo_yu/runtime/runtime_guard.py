from __future__ import annotations

import time
from dataclasses import dataclass, field

from discord_seo_yu.config import BotConfig


@dataclass(frozen=True)
class RuntimeGuardDecision:
    allowed: bool
    reasons: list[str] = field(default_factory=list)


class DiscordRuntimeGuard:
    def __init__(self, config: BotConfig) -> None:
        self.allowed_channels = set(config.discord_allowed_channels)
        self.cooldown_seconds = config.discord_hard_send_cooldown_seconds
        self.max_messages_per_hour = config.discord_max_bot_messages_per_hour
        self._last_send_at_by_channel: dict[str, float] = {}
        self._send_timestamps_by_channel: dict[str, list[float]] = {}
        self._sent_proposal_ids: set[str] = set()
        self._sent_response_ids: set[str] = set()
        self._sent_discord_message_keys: set[str] = set()

    def is_channel_allowed(self, channel_id: str | None) -> bool:
        if channel_id is None:
            return False
        if not self.allowed_channels:
            return True
        return channel_id in self.allowed_channels

    def check_send(
        self,
        *,
        channel_id: str | None,
        proposal_id: str | None = None,
        response_id: str | None = None,
        discord_message_key: str | None = None,
        now: float | None = None,
    ) -> RuntimeGuardDecision:
        current = time.time() if now is None else now
        reasons: list[str] = []
        if not self.is_channel_allowed(channel_id):
            reasons.append("channel_not_allowed")
        if channel_id is not None:
            last_send = self._last_send_at_by_channel.get(channel_id)
            if last_send is not None and current - last_send < self.cooldown_seconds:
                reasons.append("hard_cooldown")
            recent = self._recent_sends(channel_id, current)
            if len(recent) >= self.max_messages_per_hour:
                reasons.append("max_messages_per_hour")
        if proposal_id and proposal_id in self._sent_proposal_ids:
            reasons.append("duplicate_proposal_id")
        if response_id and response_id in self._sent_response_ids:
            reasons.append("duplicate_response_id")
        if discord_message_key and discord_message_key in self._sent_discord_message_keys:
            reasons.append("duplicate_discord_message")
        return RuntimeGuardDecision(allowed=not reasons, reasons=reasons)

    def record_send(
        self,
        *,
        channel_id: str,
        proposal_id: str | None = None,
        response_id: str | None = None,
        discord_message_key: str | None = None,
        now: float | None = None,
    ) -> None:
        current = time.time() if now is None else now
        self._last_send_at_by_channel[channel_id] = current
        self._send_timestamps_by_channel[channel_id] = self._recent_sends(channel_id, current) + [current]
        if proposal_id:
            self._sent_proposal_ids.add(proposal_id)
        if response_id:
            self._sent_response_ids.add(response_id)
        if discord_message_key:
            self._sent_discord_message_keys.add(discord_message_key)

    def _recent_sends(self, channel_id: str, now: float) -> list[float]:
        cutoff = now - 3600
        recent = [
            timestamp
            for timestamp in self._send_timestamps_by_channel.get(channel_id, [])
            if timestamp >= cutoff
        ]
        self._send_timestamps_by_channel[channel_id] = recent
        return recent
