from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException, UploadFile

from document_assistant.api.schemas import (
    ExtractionResponse,
    IndexResponse,
    PageResponse,
    SearchRequest,
)
from document_assistant.chroma_index import (
    has_document,
    open_index,
    search_index,
    upsert_chunks,
)
from document_assistant.config import MAX_UPLOAD_BYTES
from document_assistant.ingestion.chunking import chunk_document
from document_assistant.ingestion.extractors import extract_pdf, extract_txt
from document_assistant.ingestion.models import ExtractedPage
from document_assistant.retrieval import SearchHit

router = APIRouter(prefix="/documents", tags=["documents"])
INDEX_PATH = Path(".chroma/documents")
# Serialize access to the local index in the single API process.
_index_lock = Lock()


def _read_document(file: UploadFile) -> tuple[str, str | list[ExtractedPage]]:
    """Validate the upload and retain the original pages for PDF chunking."""
    filename = file.filename or ""
    normalized_name = filename.lower()

    if not normalized_name.endswith((".txt", ".pdf")):
        raise HTTPException(
            status_code=415,
            detail="Only .txt and .pdf files are supported.",
        )

    content = file.file.read(MAX_UPLOAD_BYTES + 1)

    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the configured size limit.",
        )

    try:
        if normalized_name.endswith(".pdf"):
            return filename, extract_pdf(content)
        return filename, extract_txt(content)
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=422,
            detail="File must be UTF-8 encoded.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


def _get_embeddings():
    """Keep extraction available without the optional model dependencies."""
    try:
        from document_assistant import embeddings
    except ModuleNotFoundError as exc:
        if exc.name != "sentence_transformers":
            raise
        raise HTTPException(
            status_code=503,
            detail="Start the API with --extra embeddings to enable semantic search.",
        ) from exc
    return embeddings


@router.post("/extract", response_model=ExtractionResponse)
def extract_document(file: UploadFile) -> ExtractionResponse:
    filename, source = _read_document(file)
    pages = []
    if isinstance(source, str):
        text = source
    else:
        text = "\n\n".join(page.text for page in source)
        pages = [
            PageResponse(page_number=page.page_number, text=page.text)
            for page in source
        ]

    return ExtractionResponse(
        filename=filename,
        text=text,
        character_count=len(text),
        pages=pages,
    )


@router.post("/index", status_code=201)
def index_document(file: UploadFile) -> IndexResponse:
    """Store an uploaded document once, using its filename as the identifier."""
    filename, source = _read_document(file)
    embeddings = _get_embeddings()
    with _index_lock, open_index(INDEX_PATH) as collection:
        if has_document(collection, filename):
            raise HTTPException(status_code=409, detail="Filename already indexed.")

        try:
            chunks = chunk_document(filename, source)
            if not chunks:
                raise ValueError("Document contains no indexable text.")
            vectors = embeddings.embed_chunks(chunks)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        upsert_chunks(collection, chunks, vectors)

    return IndexResponse(filename=filename, chunk_count=len(chunks))


@router.post("/search")
def search_documents(request: SearchRequest) -> list[SearchHit]:
    """Find relevant passages in all indexed documents."""
    embeddings = _get_embeddings()
    try:
        query_vector = embeddings.embed_query(request.question)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    with _index_lock, open_index(INDEX_PATH) as collection:
        return search_index(
            collection, query_vector, k=request.k, min_score=request.min_score
        )
