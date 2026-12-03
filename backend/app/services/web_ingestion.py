import hashlib

from .olostep import scrape_url

from ..ai_pipeline.chunker import chunk_text
from ..ai_pipeline.embeddings import generate_embeddings
from ..ai_pipeline.vector_db import store_chunks


def ingest_webpage(url: str) -> dict:
    """
    Scrape a webpage, generate embeddings,
    and store its chunks in Pinecone.
    """

    # Step 1: Scrape webpage
    scraped_data = scrape_url(url)

    # Step 2: Prepare content for chunking
    pages = [{
        "text": scraped_data["text"],
        "source_url": scraped_data["source_url"]
    }]

    # Step 3: Split webpage into chunks
    chunks = chunk_text(pages)

    if not chunks:
        raise ValueError("No usable content found on the webpage.")

    # Step 4: Generate embeddings
    embeddings = generate_embeddings(chunks)

    # Step 5: Generate unique document ID
    document_id = hashlib.sha256(
        url.encode("utf-8")
    ).hexdigest()[:16]

    # Step 6: Store chunks in Pinecone
    stored_count = store_chunks(
        chunks=chunks,
        embeddings=embeddings,
        document_id=document_id,
        source_url=url
    )

    return {
        "status": "success",
        "title": scraped_data["title"],
        "source_url": url,
        "document_id": document_id,
        "total_chunks": len(chunks),
        "stored_chunks": stored_count
    }