def chunk_text(
    pages: list[dict],
    chunk_size: int = 1000,
    overlap: int = 150
) -> list[dict]:
    """
    Split PDF pages or scraped webpages into overlapping chunks.
    Preserve PDF page numbers and webpage source URLs.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size.")

    chunks = []

    for page in pages:
        page_number = page.get("page")
        source_url = page.get("source_url") or page.get("url")
        text = page.get("text", "").strip()

        if not text:
            continue

        start = 0

        while start < len(text):
            end = min(start + chunk_size, len(text))

            if end < len(text):
                boundary = text.rfind(" ", start, end)
                if boundary > start:
                    end = boundary

            chunk = text[start:end].strip()

            if chunk:
                chunk_data = {
                    "text": chunk
                }

                if page_number is not None:
                    chunk_data["page"] = page_number

                if source_url:
                    chunk_data["source_url"] = source_url

                chunks.append(chunk_data)

            if end == len(text):
                break

            start = end - overlap

    return chunks