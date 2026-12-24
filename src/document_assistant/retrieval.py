from dataclasses import dataclass
from math import sumprod

from document_assistant.ingestion.chunking import TextChunk


@dataclass(frozen=True)
class SearchHit:
    """Keep the original passage and its source together with the score."""

    chunk: TextChunk
    score: float


def validate_search_options(k: int, min_score: float | None) -> None:
    if k < 1:
        raise ValueError("k must be positive.")
    if min_score is not None and not -1.0 <= min_score <= 1.0:
        raise ValueError("min_score must be between -1 and 1.")


def search_top_k(
    query_vector: list[float],
    chunks: list[TextChunk],
    chunk_vectors: list[list[float]],
    *,
    k: int = 3,
    min_score: float | None = None,
) -> list[SearchHit]:
    """Rank normalized vectors by cosine similarity, keeping scores >= min_score."""
    validate_search_options(k, min_score)

    hits = []
    for chunk, vector in zip(chunks, chunk_vectors, strict=True):
        score = sumprod(query_vector, vector)
        if min_score is None or score >= min_score:
            hits.append(SearchHit(chunk=chunk, score=score))

    hits.sort(key=lambda hit: hit.score, reverse=True)
    return hits[:k]
