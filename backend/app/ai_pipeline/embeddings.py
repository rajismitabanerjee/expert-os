from sentence_transformers import SentenceTransformer

# Load a local embedding model
model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")


def generate_embeddings(chunks: list[dict]) -> list[list[float]]:
    """
    Convert document chunks into 384-dimensional embeddings.
    """

    if not chunks:
        return []

    texts = [chunk["text"] for chunk in chunks]

    embeddings = model.encode(
        texts,
        normalize_embeddings=True
    )

    return embeddings.tolist()