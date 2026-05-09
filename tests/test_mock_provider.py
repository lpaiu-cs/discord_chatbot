from __future__ import annotations

import asyncio

from discord_seo_yu.brain.mock_provider import MockBrainProvider
from tests.test_jsonl_logger import _request


def test_health_ok() -> None:
    health = asyncio.run(MockBrainProvider().health())

    assert health.ok is True
    assert health.provider == "mock"


def test_chat_returns_reply() -> None:
    response = asyncio.run(MockBrainProvider().chat(_request()))

    assert "Mock brain echo:" in response.reply
    assert response.debug["provider"] == "mock"
