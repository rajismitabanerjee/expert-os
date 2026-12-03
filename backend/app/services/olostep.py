import os
import requests
from dotenv import load_dotenv
from urllib.parse import urlparse

load_dotenv()

API_URL = "https://api.olostep.com/v1/scrapes"


def scrape_url(url: str) -> dict:
    """
    Scrape a public webpage using Olostep
    and return Markdown content with source metadata.
    """

    api_key = os.getenv("OLOSTEP_API_KEY")

    if not api_key:
        raise ValueError("OLOSTEP_API_KEY is missing from .env")

    # Validate URL
    parsed_url = urlparse(url)

    if (
        parsed_url.scheme not in ("https", "http")
        or not parsed_url.netloc
    ):
        raise ValueError("A valid webpage URL is required.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "url_to_scrape": url,
        "formats": ["markdown"]
    }

    response = requests.post(
        API_URL,
        headers=headers,
        json=payload,
        timeout=120
    )

    response.raise_for_status()

    data = response.json()

    if not isinstance(data, dict):
        raise ValueError("Invalid response received from Olostep.")

    result = data.get("result", data)

    markdown = result.get("markdown_content")

    if not markdown:
        raise ValueError("Olostep returned no Markdown content.")

    metadata = result.get("page_metadata") or {}

    if not isinstance(metadata, dict):
        metadata = {}

    return {
        "source_url": url,
        "url": url,
        "title": metadata.get("title", ""),
        "text": markdown,
        "source": "olostep",
        "request_id": data.get("id")
    }