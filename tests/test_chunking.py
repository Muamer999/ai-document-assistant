import re
from pathlib import Path
from unittest.mock import patch

import pytest

from document_assistant.ingestion.chunking import (
    chunk_document,
    chunk_pdf_pages,
    chunk_txt,
    make_text_chunk,
    token_windows,
)
from document_assistant.ingestion.extractors import extract_pdf
from document_assistant.ingestion.models import ExtractedPage


def test_make_text_chunk_preserves_original_slice() -> None:
    source = "  Café\r\nVienna"

    chunk = make_text_chunk("demo.txt", source, 1, 8)

    assert chunk.filename == "demo.txt"
    assert chunk.text == " Café\r\n"
    assert chunk.start_char == 1
    assert chunk.end_char == 8


def test_make_text_chunk_rejects_end_past_source() -> None:
    source = "Vienna"

    with pytest.raises(ValueError):
        make_text_chunk("demo.txt", source, 0, len(source) + 1)


@pytest.mark.parametrize(
    ("token_count", "chunk_size", "overlap", "expected"),
    [
        (7, 4, 1, [(0, 4), (3, 7)]),
        (8, 4, 1, [(0, 4), (3, 7), (6, 8)]),
        (0, 4, 1, []),
        (3, 4, 1, [(0, 3)]),
        (8, 4, 0, [(0, 4), (4, 8)]),
    ],
    ids=["exact-end", "short-tail", "empty", "short-input", "no-overlap"],
)
def test_token_windows_returns_expected_ranges(
    token_count: int,
    chunk_size: int,
    overlap: int,
    expected: list[tuple[int, int]],
) -> None:
    assert token_windows(token_count, chunk_size, overlap) == expected


@pytest.mark.parametrize(
    ("token_count", "chunk_size", "overlap"),
    [(-1, 4, 1), (7, 0, 0), (7, 4, -1), (7, 4, 4)],
    ids=["negative-count", "zero-size", "negative-overlap", "overlap-equals-size"],
)
def test_token_windows_rejects_invalid_arguments(
    token_count: int,
    chunk_size: int,
    overlap: int,
) -> None:
    with pytest.raises(ValueError):
        token_windows(token_count, chunk_size, overlap)


def test_chunk_txt_preserves_source_offsets() -> None:
    source = "Café opens\r\nat noon."
    token_offsets = [(0, 4), (5, 10), (12, 14), (15, 19), (19, 20)]

    chunks = chunk_txt("demo.txt", source, token_offsets, chunk_size=3, overlap=1)

    assert [(chunk.start_char, chunk.end_char) for chunk in chunks] == [
        (0, 14),
        (12, 20),
    ]
    assert [chunk.text for chunk in chunks] == ["Café opens\r\nat", "at noon."]

    for chunk in chunks:
        assert chunk.filename == "demo.txt"
        assert source[chunk.start_char : chunk.end_char] == chunk.text


def test_chunk_txt_returns_no_chunks_without_tokens() -> None:
    assert chunk_txt("demo.txt", " \r\n", [], chunk_size=3, overlap=1) == []


def test_chunk_pdf_pages_preserves_page_boundaries() -> None:
    pages = [
        ExtractedPage(page_number=1, text="Red fox runs"),
        ExtractedPage(page_number=2, text=" \n"),
        ExtractedPage(page_number=3, text="Blue jay sings"),
    ]
    offsets_by_text = {
        "Red fox runs": [(0, 3), (4, 7), (8, 12)],
        "Blue jay sings": [(0, 4), (5, 8), (9, 14)],
    }

    def get_token_offsets(text: str) -> list[tuple[int, int]]:
        return offsets_by_text[text]

    chunks = chunk_pdf_pages("demo.pdf", pages, get_token_offsets, 2, 1)

    assert [chunk.page_number for chunk in chunks] == [1, 1, 3, 3]
    assert [chunk.text for chunk in chunks] == [
        "Red fox",
        "fox runs",
        "Blue jay",
        "jay sings",
    ]


def get_word_offsets(text: str) -> list[tuple[int, int]]:
    return [match.span() for match in re.finditer(r"\S+", text)]


def test_chunk_pdf_pages_from_fixture() -> None:
    pdf_path = Path(__file__).parent / "fixtures" / "sample_document.pdf"
    pages = extract_pdf(pdf_path.read_bytes())
    chunks = chunk_pdf_pages(pdf_path.name, pages, get_word_offsets, 2, 1)

    assert [(chunk.page_number, chunk.text) for chunk in chunks] == [
        (1, "First page"),
        (1, "page content."),
        (3, "Third page"),
        (3, "page content."),
    ]
    assert all(chunk.filename == pdf_path.name for chunk in chunks)


def test_chunk_document_uses_offsets_for_txt_and_each_pdf_page() -> None:
    pages = [
        ExtractedPage(page_number=1, text="Red fox"),
        ExtractedPage(page_number=2, text=""),
        ExtractedPage(page_number=3, text="Blue jay"),
    ]
    with patch(
        "document_assistant.ingestion.chunking.load_e5_offset_provider",
        return_value=get_word_offsets,
    ):
        txt = chunk_document("demo.txt", "Red fox", chunk_size=1, overlap=0)
        pdf = chunk_document("demo.pdf", pages)

    assert [chunk.text for chunk in txt] == ["Red", "fox"]
    assert [(chunk.page_number, chunk.text) for chunk in pdf] == [
        (1, "Red fox"),
        (3, "Blue jay"),
    ]
