# AI Document Assistant

A Python application for asking questions about documents using
retrieval-augmented generation (RAG).

## Project status

The API extracts text from TXT and PDF files. The Python modules also support
source-aware chunking, local embeddings and in-memory semantic search.
Persistent retrieval and answer generation are planned.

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

### Planned

- Semantic retrieval with ChromaDB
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

```powershell
py -3.13 -m uv run --locked uvicorn document_assistant.main:app --reload
```

- Health endpoint: http://127.0.0.1:8000/health
- API documentation: http://127.0.0.1:8000/docs

Stop the development server with Ctrl+C.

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

The upload endpoint processes files for extraction only.
Persistent document storage and indexing are planned.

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
