import pytest

from document_assistant.ingestion.chunking import TextChunk
from document_assistant.retrieval import SearchHit, search_top_k


def test_search_top_k_ranks_passages_with_their_sources() -> None:
    garden = TextChunk("garden.txt", "Basil", 4, 9)
    harbor = TextChunk("harbor.pdf", "Office", 0, 6, page_number=3)
    library = TextChunk("library.txt", "Books", 0, 5)
    chunks = [garden, harbor, library]
    vectors = [[0.0, 1.0], [1.0, 0.0], [0.6, 0.8]]

    hits = search_top_k([1.0, 0.0], chunks, vectors, k=2)

    assert hits == [SearchHit(harbor, 1.0), SearchHit(library, 0.6)]
    assert search_top_k([0.0, 1.0], chunks, vectors, k=1) == [SearchHit(garden, 1.0)]


def test_search_top_k_returns_only_available_hits() -> None:
    chunk = TextChunk("garden.txt", "Basil", 0, 5)

    assert search_top_k([1.0], [chunk], [[1.0]], k=3) == [SearchHit(chunk, 1.0)]
    assert search_top_k([1.0], [], [], k=3) == []


def test_search_top_k_rejects_missing_vectors() -> None:
    chunk = TextChunk("garden.txt", "Basil", 0, 5)

    with pytest.raises(ValueError):
        search_top_k([1.0], [chunk], [])


def test_search_top_k_rejects_non_positive_k() -> None:
    with pytest.raises(ValueError, match="k must be positive"):
        search_top_k([1.0], [], [], k=0)


def test_search_top_k_keeps_the_boundary_and_can_return_no_hits() -> None:
    garden = TextChunk("garden.txt", "Basil", 4, 9)
    harbor = TextChunk("harbor.pdf", "Office", 0, 6, page_number=3)
    chunks = [garden, harbor]
    vectors = [[0.0, 1.0], [0.6, 0.8]]
    query = [1.0, 0.0]

    assert search_top_k(query, chunks, vectors, min_score=0.6) == [
        SearchHit(harbor, 0.6)
    ]
    assert search_top_k(query, chunks, vectors, min_score=0.7) == []


def test_search_top_k_distinguishes_zero_from_no_threshold() -> None:
    chunk = TextChunk("garden.txt", "Basil", 0, 5)

    assert search_top_k([1.0], [chunk], [[-1.0]]) == [SearchHit(chunk, -1.0)]
    assert search_top_k([1.0], [chunk], [[-1.0]], min_score=0.0) == []


@pytest.mark.parametrize("min_score", [-1.1, 1.1, float("nan")])
def test_search_top_k_rejects_invalid_thresholds(min_score: float) -> None:
    with pytest.raises(ValueError, match="min_score"):
        search_top_k([1.0], [], [], min_score=min_score)
