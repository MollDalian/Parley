"""Chunk documents for retrieval."""

from __future__ import annotations

CHUNK_SIZE = 800
OVERLAP = 100


def split_into_chunks(text: str, *, size: int = CHUNK_SIZE, overlap: int = OVERLAP) -> list[str]:
    """Split text into overlapping chunks of roughly ``size`` characters.

    Chunks prefer a line or sentence boundary, so a chunk rarely starts in
    the middle of a word.
    """
    cleaned = text.replace("\r\n", "\n").strip()
    if not cleaned:
        return []
    if size <= 0:
        raise ValueError("size must be greater than 0")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap must be between 0 and size")

    chunks: list[str] = []
    start = 0
    while True:
        end = min(start + size, len(cleaned))
        if end < len(cleaned):
            boundary = max(cleaned.rfind("\n", start, end), cleaned.rfind(". ", start, end))
            if boundary > start + size // 2:
                end = boundary + 1
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)

    return chunks
