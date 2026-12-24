"""Find up to two English passages per German question using a minimum score."""

from argparse import ArgumentParser

from document_assistant.embeddings import embed_chunks, embed_query
from document_assistant.ingestion.chunking import chunk_document
from document_assistant.retrieval import search_top_k


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--min-score", type=float, help="Minimum cosine similarity from -1 to 1."
    )
    args = parser.parse_args()
    if args.min_score is not None and not -1.0 <= args.min_score <= 1.0:
        parser.error("--min-score must be between -1 and 1.")

    chunks = chunk_document("garden.txt", "The garden grows tomatoes and basil.")
    chunks += chunk_document("harbor.txt", "The harbor office opens at nine.")
    chunks += chunk_document("library.txt", "Library books are due after two weeks.")
    vectors = embed_chunks(chunks)

    questions = [
        "Wann öffnet das Hafenbüro?",
        "Was wird im Garten angebaut?",
        "Wann schließt das Hafenbüro?",
        "Wie ist das Wetter in Wien?",
    ]
    for question in questions:
        query = embed_query(question)
        hits = search_top_k(query, chunks, vectors, k=2, min_score=args.min_score)

        print(f"Question: {question}")
        print(f"Dimensions: {len(query)}")
        if not hits:
            print("No passage meets the minimum score.")
        for rank, hit in enumerate(hits, start=1):
            chunk = hit.chunk
            source = f"{chunk.filename}[{chunk.start_char}:{chunk.end_char}]"
            print(f"{rank}. {hit.score:.4f}  {source}  {chunk.text}")


if __name__ == "__main__":
    main()
