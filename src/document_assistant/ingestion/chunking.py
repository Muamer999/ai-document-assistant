from collections.abc import Callable
from dataclasses import dataclass, replace

from document_assistant.ingestion.models import ExtractedPage
from document_assistant.ingestion.tokenization import load_e5_offset_provider


@dataclass(frozen=True)
class TextChunk:
    filename: str
    text: str
    start_char: int
    end_char: int
    page_number: int | None = None


def make_text_chunk(
    filename: str,
    source: str,
    start_char: int,
    end_char: int,
) -> TextChunk:
    if not 0 <= start_char < end_char <= len(source):
        raise ValueError("Invalid character range.")

    return TextChunk(
        filename=filename,
        text=source[start_char:end_char],
        start_char=start_char,
        end_char=end_char,
    )


def token_windows(
    token_count: int,
    chunk_size: int,
    overlap: int,
) -> list[tuple[int, int]]:
    if token_count < 0:
        raise ValueError("Token count must be zero or greater.")

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if not 0 <= overlap < chunk_size:
        raise ValueError("Overlap must be at least zero and less than chunk size.")

    windows: list[tuple[int, int]] = []
    step = chunk_size - overlap

    for start in range(0, token_count, step):
        end = min(start + chunk_size, token_count)
        windows.append((start, end))

        if end == token_count:
            break

    return windows


def chunk_txt(
    filename: str,
    source: str,
    token_offsets: list[tuple[int, int]],
    chunk_size: int,
    overlap: int,
) -> list[TextChunk]:
    """Build TXT chunks from ordered token offsets in the source text."""
    windows = token_windows(len(token_offsets), chunk_size, overlap)
    chunks: list[TextChunk] = []

    for token_start, token_end in windows:
        start_char = token_offsets[token_start][0]
        end_char = token_offsets[token_end - 1][1]
        chunks.append(make_text_chunk(filename, source, start_char, end_char))

    return chunks


def chunk_pdf_pages(
    filename: str,
    pages: list[ExtractedPage],
    get_token_offsets: Callable[[str], list[tuple[int, int]]],
    chunk_size: int,
    overlap: int,
) -> list[TextChunk]:
    """Build chunks independently for each non-blank PDF page."""
    chunks: list[TextChunk] = []

    for page in pages:
        if not page.text.strip():
            continue

        token_offsets = get_token_offsets(page.text)
        page_chunks = chunk_txt(filename, page.text, token_offsets, chunk_size, overlap)

        for chunk in page_chunks:
            chunks.append(replace(chunk, page_number=page.page_number))

    return chunks


def chunk_document(
    filename: str,
    source: str | list[ExtractedPage],
    *,
    chunk_size: int = 350,
    overlap: int = 50,
) -> list[TextChunk]:
    """Chunk extracted TXT text or PDF pages using the E5 tokenizer."""
    get_offsets = load_e5_offset_provider()
    if isinstance(source, str):
        return chunk_txt(filename, source, get_offsets(source), chunk_size, overlap)

    return chunk_pdf_pages(filename, source, get_offsets, chunk_size, overlap)
