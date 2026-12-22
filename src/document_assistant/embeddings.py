from functools import cache

from sentence_transformers import SentenceTransformer

from document_assistant.config import E5_MODEL_NAME
from document_assistant.ingestion.chunking import TextChunk


@cache
def _load_model() -> SentenceTransformer:
    """Load the embedding model on the first request and reuse it locally."""
    return SentenceTransformer(E5_MODEL_NAME, device="cpu")


def _encode(texts: list[str]) -> list[list[float]]:
    """Count the complete model inputs before encoding to prevent silent truncation."""
    if not texts:
        return []

    model = _load_model()
    inputs = model.tokenizer(texts, add_special_tokens=True, truncation=False)
    for ids in inputs["input_ids"]:
        if len(ids) > model.max_seq_length:
            raise ValueError(
                f"E5 input has {len(ids)} tokens, exceeding the limit of "
                f"{model.max_seq_length}."
            )

    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return vectors.tolist()


def embed_chunks(chunks: list[TextChunk]) -> list[list[float]]:
    """Return one passage vector per chunk, in the same order."""
    return _encode(["passage: " + chunk.text for chunk in chunks])


def embed_query(question: str) -> list[float]:
    """Return the normalized E5 vector for a search question."""
    if not question.strip():
        raise ValueError("Question must contain text.")
    return _encode(["query: " + question])[0]
