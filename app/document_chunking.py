
from dataclasses import dataclass


@dataclass
class TextChunk:
    content: str
    chunk_index: int
    start_char: int
    end_char: int


def split_text_into_chunks(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 150,
) -> list[TextChunk]:

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")

    if overlap < 0:
        raise ValueError("overlap cannot be negative.")

    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size.")

    if not text or not text.strip():
        return []

    text = " ".join(text.split())

    chunks = []
    start = 0
    chunk_index = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        if end < len(text):
            search_start = start + (chunk_size // 2)

            boundary = max(
                text.rfind(". ", search_start, end),
                text.rfind("? ", search_start, end),
                text.rfind("! ", search_start, end),
                text.rfind("\n", search_start, end),
            )

            if boundary != -1:
                end = boundary + 1

        content = text[start:end].strip()

        if content:
            chunks.append(
                TextChunk(
                    content=content,
                    chunk_index=chunk_index,
                    start_char=start,
                    end_char=end,
                )
            )
            chunk_index += 1

        if end >= len(text):
            break

        start = end - overlap

    return chunks
