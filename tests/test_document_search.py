from collections.abc import Iterator
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from document_assistant.api import documents
from document_assistant.ingestion import chunking
from document_assistant.main import app


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    # Use real Chroma storage, but keep the test independent of Hugging Face.
    monkeypatch.setattr(documents, "INDEX_PATH", tmp_path)

    def offsets(text: str) -> list[tuple[int, int]]:
        return [(0, len(text))]

    monkeypatch.setattr(chunking, "load_e5_offset_provider", lambda: offsets)
    embeddings = Mock()
    embeddings.embed_chunks.side_effect = lambda chunks: [[0.8, 0.6] for _ in chunks]
    embeddings.embed_query.return_value = [1.0, 0.0]
    monkeypatch.setattr(documents, "_get_embeddings", lambda: embeddings)
    with TestClient(app) as test_client:
        yield test_client


def test_only_indexed_text_is_searchable(client: TestClient) -> None:
    files = {"file": ("harbor.txt", b"The harbor office opens at nine.")}
    query = {"question": "When does the office open?", "k": 1}
    assert client.post("/documents/extract", files=files).status_code == 200
    assert client.post("/documents/search", json=query).json() == []

    response = client.post("/documents/index", files=files)
    assert response.status_code == 201
    assert response.json() == {"filename": "harbor.txt", "chunk_count": 1}

    duplicate = client.post("/documents/index", files={"file": ("harbor.txt", b"New")})
    assert duplicate.status_code == 409
    hits = client.post("/documents/search", json=query).json()
    assert hits == [
        {
            "score": pytest.approx(0.8),
            "chunk": {
                "filename": "harbor.txt",
                "text": "The harbor office opens at nine.",
                "start_char": 0,
                "end_char": 32,
                "page_number": None,
            },
        }
    ]
    strict_query = {**query, "min_score": 0.9}
    assert client.post("/documents/search", json=strict_query).json() == []


def test_pdf_search_keeps_original_page_numbers(client: TestClient) -> None:
    pdf = Path(__file__).parent / "fixtures" / "sample_document.pdf"
    response = client.post(
        "/documents/index", files={"file": (pdf.name, pdf.read_bytes())}
    )
    assert response.json()["chunk_count"] == 2
    query = {"question": "Which pages have text?"}
    hits = client.post("/documents/search", json=query).json()
    assert sorted(hit["chunk"]["page_number"] for hit in hits) == [1, 3]
    top_hit = client.post("/documents/search", json={**query, "k": 1})
    assert len(top_hit.json()) == 1


@pytest.mark.parametrize(
    "query",
    [
        {"question": "  "},
        {"question": "Hi", "k": 0},
        {"question": "Hi", "min_score": 2},
    ],
)
def test_invalid_search_request(client: TestClient, query: dict) -> None:
    assert client.post("/documents/search", json=query).status_code == 422
