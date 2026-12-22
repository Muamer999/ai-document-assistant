"""Compare a German question with two fictional English documents."""

from math import sumprod

from document_assistant.embeddings import embed_chunks, embed_query
from document_assistant.ingestion.chunking import chunk_document


def main() -> None:
    chunks = chunk_document("garden.txt", "The garden grows tomatoes and basil.")
    chunks += chunk_document("harbor.txt", "The harbor office opens at nine.")
    question = "Wann öffnet das Hafenbüro?"

    vectors = embed_chunks(chunks)
    query = embed_query(question)

    print(f"Question: {question}")
    print(f"Dimensions: {len(query)}")
    for chunk, vector in zip(chunks, vectors, strict=True):
        similarity = sumprod(query, vector)
        print(f"{similarity:.4f}  {chunk.filename}  {chunk.text}")


if __name__ == "__main__":
    main()
