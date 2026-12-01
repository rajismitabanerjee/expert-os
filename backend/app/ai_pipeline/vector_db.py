import os
from dotenv import load_dotenv
from pinecone import Pinecone, DenseVectorQuery

load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "expert-os-local")
NAMESPACE = "expert-os"
EMBEDDING_DIMENSION = 384


def get_pinecone_index():
    if not PINECONE_API_KEY:
        raise ValueError("PINECONE_API_KEY is missing from .env")

    pc = Pinecone(api_key=PINECONE_API_KEY)

    if not pc.indexes.exists(INDEX_NAME):
        raise ValueError(
            f"Pinecone index '{INDEX_NAME}' does not exist."
        )

    return pc.index(INDEX_NAME)


def store_chunks(
    chunks: list[dict],
    embeddings: list[list[float]],
    document_id: str,
    source_url: str = None
):
    """Store PDF or webpage chunks in Pinecone."""

    if not isinstance(document_id, str) or not document_id.strip():
        raise ValueError("document_id cannot be empty.")

    if len(chunks) != len(embeddings):
        raise ValueError("Number of chunks and embeddings must match.")

    if not chunks:
        return 0

    index = get_pinecone_index()
    documents = []

    for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):

        if not isinstance(embedding, list):
            raise ValueError("Each embedding must be a list.")

        if len(embedding) != EMBEDDING_DIMENSION:
            raise ValueError("Incorrect embedding dimension.")

        text = chunk.get("text", "").strip()

        if not text:
            raise ValueError("Chunk text cannot be empty.")

        document = {
            "_id": f"{document_id}-chunk-{i}",
            "embedding": embedding,
            "title": text,
            "document_id": document_id,
            "text": text
        }

        page_number = chunk.get("page")

        if page_number is not None:
            if (
                isinstance(page_number, bool)
                or not isinstance(page_number, int)
                or page_number < 1
            ):
                raise ValueError("Invalid PDF page number.")

            document["page"] = page_number

        chunk_source_url = chunk.get("source_url") or source_url

        if chunk_source_url:
            if not chunk_source_url.startswith(("https://", "http://")):
                raise ValueError("Invalid source URL.")

            document["source_url"] = chunk_source_url

        documents.append(document)

    response = index.documents.upsert(
        namespace=NAMESPACE,
        documents=documents
    )

    return response.upserted_count


def search_chunks(
    query_embedding: list[float],
    top_k: int = 5,
    document_id: str = None
):
    """
    Retrieve relevant chunks.
    When document_id is provided, restrict retrieval to that document.
    """

    if not isinstance(query_embedding, list):
        raise ValueError("Query embedding must be a list.")

    if len(query_embedding) != EMBEDDING_DIMENSION:
        raise ValueError("Incorrect query embedding dimension.")

    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
        raise ValueError("top_k must be a positive integer.")

    if document_id is not None:
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id cannot be empty.")

    index = get_pinecone_index()

    search_arguments = {
        "namespace": NAMESPACE,
        "top_k": top_k,
        "score_by": [
            DenseVectorQuery(
                field="embedding",
                values=query_embedding
            )
        ],
        "include_fields": [
            "title",
            "text",
            "page",
            "document_id",
            "source_url"
        ]
    }

    if document_id is not None:
        search_arguments["filter"] = {
            "document_id": {"$eq": document_id}
        }

    return index.documents.search(**search_arguments)