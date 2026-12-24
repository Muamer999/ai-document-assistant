from pathlib import Path

import pytest

from document_assistant.chroma_index import open_index, search_index, upsert_chunks
from document_assistant.ingestion.chunking import TextChunk


def test_reopened_index_preserves_sources_and_cosine_scores(tmp_path: Path) -> None:
    garden = TextChunk("garden.txt", "Basil", 4, 9)
    first = TextChunk("harbor.pdf", "Map", 0, 3, page_number=1)
    third = TextChunk("harbor.pdf", "Bay", 0, 3, page_number=3)
    chunks = [garden, first, third]
    vectors = [[0.0, 1.0], [-1.0, 0.0], [0.8, 0.6]]

    with open_index(tmp_path) as collection:
        upsert_chunks(collection, chunks, vectors)
        upsert_chunks(collection, chunks, vectors)

    with open_index(tmp_path) as collection:
        assert collection.count() == 3
        hits = search_index(collection, [1.0, 0.0], k=2)
        assert [hit.chunk for hit in hits] == [third, garden]
        assert hits[0].score == pytest.approx(0.8)
        assert search_index(collection, [1.0, 0.0], min_score=0.9) == []


def test_missing_vectors_leave_index_empty(tmp_path: Path) -> None:
    chunk = TextChunk("garden.txt", "Basil", 4, 9)
    with open_index(tmp_path) as collection:
        with pytest.raises(ValueError, match="one embedding"):
            upsert_chunks(collection, [chunk], [])
        assert search_index(collection, [1.0, 0.0]) == []
