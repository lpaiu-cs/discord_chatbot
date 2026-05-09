from __future__ import annotations

DISCORD_MESSAGE_LIMIT = 2000
DEFAULT_SAFE_MARGIN = 100


def chunk_reply(
    reply: str,
    *,
    limit: int = DISCORD_MESSAGE_LIMIT,
    margin: int = DEFAULT_SAFE_MARGIN,
) -> list[str]:
    max_len = max(1, limit - margin)
    text = reply if reply else "(empty response)"
    if len(text) <= max_len:
        return [text]

    chunks: list[str] = []
    current = ""
    in_code_block = False

    for line in text.splitlines(keepends=True):
        for segment in _split_long_line(line, max_len - 8):
            if current and len(current) + len(segment) > max_len - 4:
                chunks.append(_close_if_needed(current, in_code_block, max_len))
                current = "```\n" if in_code_block else ""
            current += segment
            if _is_fence_line(segment):
                in_code_block = not in_code_block

    if current:
        chunks.append(_close_if_needed(current, in_code_block, max_len))

    return [chunk[:limit] for chunk in chunks if chunk]


def _split_long_line(line: str, max_len: int) -> list[str]:
    if len(line) <= max_len:
        return [line]
    return [line[index : index + max_len] for index in range(0, len(line), max_len)]


def _is_fence_line(text: str) -> bool:
    return text.lstrip().startswith("```")


def _close_if_needed(chunk: str, in_code_block: bool, max_len: int) -> str:
    if in_code_block and len(chunk) + 4 <= max_len:
        return f"{chunk}\n```"
    return chunk
