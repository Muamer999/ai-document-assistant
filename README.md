# AI Document Assistant

A Python application for asking questions about documents using
retrieval-augmented generation (RAG).

## Project status

The API extracts text from TXT and PDF files, indexes passages in a local
Chroma database and returns matching passages with sources. Answer generation
is planned.

### Implemented

- FastAPI application with a `/health` endpoint
- Interactive API documentation
- Automated API test with pytest
- Dependency management with uv and a committed lockfile
- UTF-8 text extraction with validation for blank and invalid content
- TXT and PDF uploads with typed responses and input validation
- Code quality checks with Ruff and continuous integration with GitHub Actions
- PDF text extraction with preserved page numbers
- Validation for unreadable, encrypted and textless PDFs
- Configurable PDF page limit
- Overlapping chunks with character offsets and original PDF page numbers
- Local multilingual E5 embeddings and in-memory top-K search with sources
- Local Chroma index for storing and querying chunks across process restarts
- API endpoints for indexing uploaded documents and searching across them

### Planned

- List, select and delete indexed documents
- LLM-generated answers with source references
- Web interface and Docker Compose setup

## Development setup

The following instructions use Windows PowerShell and Python 3.13.

### Installation

```powershell
git clone https://github.com/Muamer999/ai-document-assistant.git
cd ai-document-assistant
py -3.13 -m pip install --user uv
py -3.13 -m uv sync --locked
```

### Run the application

Start from the repository root with the optional embedding dependencies
to enable all endpoints. The first use of E5 requires a model download.

```powershell
py -3.13 -m uv run --locked --extra embeddings uvicorn document_assistant.main:app --reload
```

- Health endpoint: http://127.0.0.1:8000/health
- API documentation: http://127.0.0.1:8000/docs

Stop the development server with Ctrl+C.

### Index and search a document

1. Open http://127.0.0.1:8000/docs and expand `POST /documents/index`.
2. Click **Try it out**, choose `examples/harbor.txt` as `file` and click
   **Execute**. Expect HTTP 201 and `{"filename":"harbor.txt","chunk_count":1}`.
3. Expand `POST /documents/search`, click **Try it out** and execute this JSON
   request.

```json
{
  "question": "Wann öffnet das Hafenbüro?",
  "k": 1,
  "min_score": 0.70
}
```

The top hit should contain the original English sentence, the filename,
character offsets and a similarity score. PDF hits also include the original
page number and use offsets within that page. Search covers all indexed files.
The default `k` is 3. By default there is no minimum score. An empty list means
no passages matched. Similarity alone does not guarantee an answer.

The API stores text excerpts, source metadata and vectors in
`.chroma/documents/`, separate from the command-line demo. Use one local
server process. Indexing is synchronous and searches may wait for an upload
to finish. A repeated filename returns HTTP 409 and preserves the existing
passages. Use a distinct filename for another document.

For extraction alone, omit `--extra embeddings`. If Sentence Transformers
is missing, indexing and search return HTTP 503.

### Run the semantic search example

Run the example from the repository root. It embeds three fictional English
passages once, then searches them with four German questions.

```powershell
py -3.13 -m uv run --locked --extra embeddings python -X utf8 examples/semantic_similarity.py --min-score 0.70
```

The first run downloads the optional dependencies and the
[`intfloat/multilingual-e5-small`](https://huggingface.co/intfloat/multilingual-e5-small)
model. Inference runs locally on the CPU. For each question, the example
prints up to two passages ranked by cosine similarity. Omit `--min-score`
to include all scores before ranking. The example threshold of 0.70
keeps scores at or above 0.70 and can yield an empty result.
Each result includes its filename, character range and original text.
The range includes the start position and excludes the end position.

Try comparing the opening and closing time questions. The same harbor
passage can rank first for both, even though it only gives the opening time.

`chunk_document` accepts extracted TXT text or a list of PDF pages. It defaults
to 350 tokens per chunk with 50 tokens of overlap. PDF chunks stay on one page.
The embedding step checks the complete input, including the E5 prefix and
special tokens, against the model's 512-token limit.

### Save and reopen a local Chroma index

Run these commands from the repository root in separate Python processes.
The first embeds the three fictional passages and stores them under
`.chroma/demo/`. The second embeds only the question and searches the saved index.

```powershell
py -3.13 -m uv run --locked --extra embeddings python -X utf8 examples/chroma_search.py --index
py -3.13 -m uv run --locked --extra embeddings python -X utf8 examples/chroma_search.py --question "Wann öffnet das Hafenbüro?" --min-score 0.70
```

The top result should be `harbor.txt[0:32]`. Chroma returns cosine distance,
so the search uses `1 - distance` as the similarity score. Each record stores
the original text, filename, character range and optional PDF page number.
The demo identifies a range by filename, page and offsets. Repeating the
same import updates those records. Replacing entire files is a separate step.

### Run tests

```powershell
py -3.13 -m uv run --locked pytest -v
```

## Document extraction

Upload a `.txt` or `.pdf` file using `POST /documents/extract`.
The multipart form field is named `file`.

Try the endpoint at http://127.0.0.1:8000/docs.

### Supported files and limits

- TXT files must contain non-blank UTF-8 text.
- PDFs must contain extractable text and may have up to 50 pages.
- Individual blank PDF pages are preserved.
- Encrypted PDFs are currently rejected.
- Both formats have a maximum accepted file content size of 10 MiB.

### Response

The response contains the filename, extracted text, character count
and a list of PDF pages. For TXT files, `pages` is an empty list.

Example PDF response:

```json
{
  "filename": "sample_document.pdf",
  "text": "First page content.\n\n\n\n\nThird page content.\n",
  "character_count": 44,
  "pages": [
    {"page_number": 1, "text": "First page content.\n"},
    {"page_number": 2, "text": ""},
    {"page_number": 3, "text": "Third page content.\n"}
  ]
}
```

PDF page numbers represent the original file positions, starting at 1.
The combined text joins page texts with two newline characters.
Its character count includes those separators.

| Status | Meaning |
|---|---|
| 200 | Text extracted successfully |
| 413 | File exceeds the configured size limit |
| 415 | Unsupported file extension |
| 422 | Missing file, invalid content or PDF page limit exceeded |

`POST /documents/extract` leaves the search index unchanged.
Use `POST /documents/index` to persist passages for search.

A synthetic test PDF is included at
`tests/fixtures/sample_document.pdf`.

## PDF extraction

PDF processing is available through the internal Python function
`extract_pdf(content: bytes)`.

It returns a list of `ExtractedPage` objects containing:

- `page_number`: the original page position, starting at 1
- `text`: the extracted text of that page

Individual blank pages are preserved. Documents without extractable
text, encrypted PDFs and documents exceeding the page limit are rejected.

The page limit is defined by `MAX_PDF_PAGES`, currently set to 50.

A synthetic three-page PDF in `tests/fixtures/sample_document.pdf`
provides known text on pages 1 and 3, with a blank page in between.

## Project structure

- `src/document_assistant/`: application code
- `tests/`: automated tests
- `pyproject.toml`: project metadata, dependencies and tool configuration
- `uv.lock`: resolved dependency versions
