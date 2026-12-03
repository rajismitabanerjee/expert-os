"""LlamaParse PDF extraction (optional; requires llama-cloud and LLAMA_CLOUD_API_KEY)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def parse_pdf(pdf_path: str) -> list[dict]:
    """Extract text from a PDF while preserving page numbers."""
    file_path = Path(pdf_path)

    if not file_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    api_key = (os.getenv("LLAMA_CLOUD_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("LLAMA_CLOUD_API_KEY is missing from backend/.env.")

    try:
        from llama_cloud import LlamaCloud
    except ImportError as exc:
        raise RuntimeError(
            "llama-cloud is not installed. Install it (pip install llama-cloud) "
            "to use LlamaParse."
        ) from exc

    client = LlamaCloud(api_key=api_key)

    uploaded_file = client.files.create(file=str(file_path), purpose="parse")
    result = client.parsing.parse(
        file_id=uploaded_file.id,
        tier="agentic",
        version="latest",
        expand=["markdown"],
    )

    extracted_pages = [
        {"page": page_number, "text": page.markdown}
        for page_number, page in enumerate(result.markdown.pages, start=1)
        if page.success and page.markdown
    ]

    if not extracted_pages:
        raise ValueError("No text could be extracted from the PDF.")

    return extracted_pages
