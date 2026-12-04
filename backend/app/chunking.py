"""Chunk documents for retrieval."""

from __future__ import annotations

CHUNK_SIZE = 800
OVERLAP = 100


def split_into_chunks(text: str, *, size: int = CHUNK_SIZE, overlap: int = OVERLAP) -> list[str]:
    """Split text into overlapping chunks of roughly ``size`` characters.

    Chunks prefer a line or sentence boundary, so a chunk rarely starts in
    the middle of a word.
    """
    schoon = text.replace("\r\n", "\n").strip()
    if not schoon:
        return []
    if size <= 0:
        raise ValueError("grootte moet groter zijn dan 0")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap moet tussen 0 en grootte liggen")

    chunks: list[str] = []
    start = 0
    while True:
        einde = min(start + size, len(schoon))
        if einde < len(schoon):
            grens = max(schoon.rfind("\n", start, einde), schoon.rfind(". ", start, einde))
            if grens > start + size // 2:
                einde = grens + 1
        chunk = schoon[start:einde].strip()
        if chunk:
            chunks.append(chunk)
        if einde >= len(schoon):
            break
        start = max(einde - overlap, start + 1)

    return chunks
