from __future__ import annotations

from discord_seo_yu.brain.base import BrainProvider
from discord_seo_yu.brain.types import BrainHealth, BrainRequest, BrainResponse


class MockBrainProvider(BrainProvider):
    name = "mock"

    async def health(self) -> BrainHealth:
        return BrainHealth(ok=True, provider=self.name, detail="mock brain ready")

    async def chat(self, request: BrainRequest) -> BrainResponse:
        content = request.message.content.strip()
        if not content:
            reply = "Mock brain received an empty prompt."
        else:
            reply = f"Mock brain echo: {content}"
        return BrainResponse(
            reply=reply,
            debug={
                "provider": self.name,
                "route_mode": request.routing.mode,
                "event_type": request.event_type,
            },
            raw=None,
        )
