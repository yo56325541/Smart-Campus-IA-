
import pytest

from app.document_chunking import split_text_into_chunks


def test_split_text_into_chunks_success():
    text = "A" * 2500

    chunks = split_text_into_chunks(
        text,
        chunk_size=1000,
        overlap=150,
    )

    assert len(chunks) == 3
    assert chunks[0].chunk_index == 0
    assert chunks[1].chunk_index == 1
    assert chunks[2].chunk_index == 2


def test_chunks_have_overlap():
    text = "A" * 2000

    chunks = split_text_into_chunks(
        text,
        chunk_size=1000,
        overlap=150,
    )

    assert chunks[0].content[-150:] == chunks[1].content[:150]


def test_empty_text_returns_empty_list():
    assert split_text_into_chunks("") == []
    assert split_text_into_chunks("   ") == []


def test_invalid_chunk_size():
    with pytest.raises(ValueError):
        split_text_into_chunks("Some text", chunk_size=0)


def test_invalid_overlap():
    with pytest.raises(ValueError):
        split_text_into_chunks("Some text", chunk_size=100, overlap=100)


def test_negative_overlap():
    with pytest.raises(ValueError):
        split_text_into_chunks("Some text", overlap=-1)


def test_small_text_creates_one_chunk():
    text = "This is a small document."

    chunks = split_text_into_chunks(text)

    assert len(chunks) == 1
    assert chunks[0].content == text
