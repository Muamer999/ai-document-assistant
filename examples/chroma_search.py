"""Index fictional passages once and search them in a separate process."""

from argparse import ArgumentParser
from pathlib import Path

from document_assistant.chroma_index import open_index, search_index, upsert_chunks
from document_assistant.embeddings import embed_chunks, embed_query
from document_assistant.ingestion.chunking import chunk_document

INDEX_PATH = Path(__file__).resolve().parents[1] / ".chroma" / "demo"


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--index", action="store_true", help="Store the demo passages.")
    action.add_argument("--question", help="Search the saved passages.")
    parser.add_argument("--min-score", type=float)
    args = parser.parse_args()

    with open_index(INDEX_PATH) as collection:
        if args.index:
            chunks = chunk_document(
                "garden.txt", "The garden grows tomatoes and basil."
            )
            chunks += chunk_document("harbor.txt", "The harbor office opens at nine.")
            chunks += chunk_document(
                "library.txt", "Library books are due after two weeks."
            )
            upsert_chunks(collection, chunks, embed_chunks(chunks))
            print(f"Stored passages: {collection.count()} in {INDEX_PATH}")
            return

        if not collection.count():
            parser.error("The demo index is empty. Run with --index first.")

        query = embed_query(args.question)
        hits = search_index(collection, query, k=2, min_score=args.min_score)
        if not hits:
            print("No passage meets the minimum score.")
        for hit in hits:
            chunk = hit.chunk
            source = f"{chunk.filename}[{chunk.start_char}:{chunk.end_char}]"
            print(f"{hit.score:.4f}  {source}  {chunk.text}")


if __name__ == "__main__":
    main()
