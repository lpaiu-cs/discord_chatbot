from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TranscriptTurn:
    user_text: str
    bot_reply: str
    route_mode: str
    latency_ms: float
