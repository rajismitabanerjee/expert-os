import os
from pathlib import Path
from llama_cloud import LlamaCloud
from dotenv import load_dotenv

load_dotenv()


def parse_pdf(pdf_path: str) -> list[dict]:
    """
    Extract text from a PDF while preserving page numbers.
    Returns a list of dictionaries containing page numbers and text.
    """

    file_path = Path(pdf_path)

    if not file_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    api_key = os.getenv("LLAMA_CLOUD_API_KEY")

    if not api_key:
        raise ValueError("LLAMA_CLOUD_API_KEY is missing.")

    client = LlamaCloud(api_key=api_key)

    uploaded_file = client.files.create(
        file=str(file_path),
        purpose="parse"
    )

    result = client.parsing.parse(
        file_id=uploaded_file.id,
        tier="agentic",
        version="latest",
        expand=["markdown"]
    )

    pages = result.markdown.pages

    extracted_pages = []

    for page_number, page in enumerate(pages, start=1):
        if page.success and page.markdown:
            extracted_pages.append({
                "page": page_number,
                "text": page.markdown
            })

    if not extracted_pages:
        raise ValueError("No text could be extracted from the PDF.")

    return extracted_pages