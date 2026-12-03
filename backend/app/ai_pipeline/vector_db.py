"""Pinecone vector store (optional RAG path; requires pinecone and PINECONE_API_KEY)."""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

NAMESPACE = "expert-os"
EMBEDDING_DIMENSION = 384


def _index_name() -> str:
    return os.getenv("PINECONE_INDEX_NAME", "expert-os-local")


def _pinecone_sdk():
    try:
        from pinecone import Pinecone
    except ImportError as exc:
        raise RuntimeError(
            "pinecone is not installed. Install it (pip install pinecone) to use "
            "the RAG vector path."
        ) from exc
    return Pinecone


def get_pinecone_index():
    api_key = (os.getenv("PINECONE_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("PINECONE_API_KEY is missing from backend/.env.")

    Pinecone = _pinecone_sdk()
    pc = Pinecone(api_key=api_key)

    index_name = _index_name()
    if not pc.indexes.exists(index_name):
        raise ValueError(f"Pinecone index '{index_name}' does not exist.")

    return pc.index(index_name)


def store_chunks(
    chunks: list[dict],
    embeddings: list[list[float]],
    document_id: str,
    source_url: str = None,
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
            "text": text,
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

    response = index.documents.upsert(namespace=NAMESPACE, documents=documents)

    return response.upserted_count


def search_chunks(
    query_embedding: list[float],
    top_k: int = 5,
    document_id: str = None,
):
    """Retrieve relevant chunks, optionally restricted to one document."""

    if not isinstance(query_embedding, list):
        raise ValueError("Query embedding must be a list.")

    if len(query_embedding) != EMBEDDING_DIMENSION:
        raise ValueError("Incorrect query embedding dimension.")

    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
        raise ValueError("top_k must be a positive integer.")

    if document_id is not None:
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id cannot be empty.")

    try:
        from pinecone import DenseVectorQuery
    except ImportError as exc:
        raise RuntimeError(
            "pinecone is not installed. Install it (pip install pinecone) to use "
            "the RAG vector path."
        ) from exc

    index = get_pinecone_index()

    search_arguments = {
        "namespace": NAMESPACE,
        "top_k": top_k,
        "score_by": [DenseVectorQuery(field="embedding", values=query_embedding)],
        "include_fields": ["title", "text", "page", "document_id", "source_url"],
    }

    if document_id is not None:
        search_arguments["filter"] = {"document_id": {"$eq": document_id}}

    return index.documents.search(**search_arguments)
