from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import chromadb

from document_assistant.ingestion.chunking import TextChunk
from document_assistant.retrieval import SearchHit, validate_search_options


@contextmanager
def open_index(path: Path) -> Generator[chromadb.Collection]:
    """Open the local E5 index and release its files when the caller finishes."""
    with chromadb.PersistentClient(path=str(path.resolve())) as client:
        collection = client.get_or_create_collection(
            name="multilingual_e5_small_chunks",
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
        )
        if collection.configuration_json["hnsw"]["space"] != "cosine":
            raise ValueError("The existing index must use cosine distance.")
        yield collection


def has_document(collection: chromadb.Collection, filename: str) -> bool:
    """One matching chunk is enough to identify an existing filename."""
    result = collection.get(where={"filename": filename}, limit=1, include=[])
    return bool(result["ids"])


def upsert_chunks(
    collection: chromadb.Collection,
    chunks: list[TextChunk],
    vectors: list[list[float]],
) -> None:
    """Insert or update individual source ranges identified by filename and offsets."""
    if len(chunks) != len(vectors):
        raise ValueError("Each chunk needs exactly one embedding.")
    if not chunks:
        return

    ids = []
    metadatas = []
    for chunk in chunks:
        page = chunk.page_number or 0
        ids.append(f"{chunk.filename}:{page}:{chunk.start_char}:{chunk.end_char}")
        metadata = {
            "filename": chunk.filename,
            "start_char": chunk.start_char,
            "end_char": chunk.end_char,
        }
        if chunk.page_number is not None:
            metadata["page_number"] = chunk.page_number
        metadatas.append(metadata)

    collection.upsert(
        ids=ids,
        documents=[chunk.text for chunk in chunks],
        metadatas=metadatas,
        embeddings=vectors,
    )


def search_index(
    collection: chromadb.Collection,
    query_vector: list[float],
    *,
    k: int = 3,
    min_score: float | None = None,
) -> list[SearchHit]:
    """Return the nearest passages with the same score convention as search_top_k."""
    validate_search_options(k, min_score)
    result = collection.query(
        query_embeddings=[query_vector],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    # Chroma groups results by query. We submitted one question.
    hits = []
    for text, metadata, distance in zip(
        result["documents"][0],
        result["metadatas"][0],
        result["distances"][0],
        strict=True,
    ):
        score = 1.0 - distance
        if min_score is None or score >= min_score:
            chunk = TextChunk(text=text, **metadata)
            hits.append(SearchHit(chunk=chunk, score=score))
    return hits
