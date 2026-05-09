from __future__ import annotations

from discord_seo_yu.discord.reply_formatter import chunk_reply


def test_short_reply_unchanged() -> None:
    assert chunk_reply("hello") == ["hello"]


def test_long_reply_chunked() -> None:
    chunks = chunk_reply("x" * 5000)

    assert len(chunks) > 1


def test_chunks_below_limit() -> None:
    chunks = chunk_reply("x" * 5000, limit=2000, margin=100)

    assert all(len(chunk) <= 2000 for chunk in chunks)
