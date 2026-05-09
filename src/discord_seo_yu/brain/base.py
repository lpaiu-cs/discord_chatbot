from __future__ import annotations

from abc import ABC, abstractmethod

from discord_seo_yu.brain.types import BrainHealth, BrainRequest, BrainResponse


class BrainProvider(ABC):
    name: str

    @abstractmethod
    async def health(self) -> BrainHealth:
        """Return provider health without raising provider-specific errors."""

    @abstractmethod
    async def chat(self, request: BrainRequest) -> BrainResponse:
        """Run one chat turn."""
