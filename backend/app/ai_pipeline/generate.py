import json
import re

from .llm import generate_response

try:  # Optional RAG stack; the default demo path does not need it.
    from .embeddings import generate_embeddings
    from .vector_db import search_chunks
except Exception:  # noqa: BLE001 - missing optional deps must not break imports
    generate_embeddings = None  # type: ignore[assignment]
    search_chunks = None  # type: ignore[assignment]
from .prompts import (
    MEDICAL_PROMPT,
    TAX_PROMPT,
    TECH_PROMPT,
    OPPOSING_AGENT_PROMPT
)


PROMPTS = {
    "medical": MEDICAL_PROMPT,
    "tax": TAX_PROMPT,
    "tech": TECH_PROMPT
}


REQUIRED_RESPONSE_KEYS = {
    "domain",
    "draft_letter",
    "citations",
    "checklist",
    "risk_check"
}

REQUIRED_CITATION_KEYS = {
    "page",
    "source_url",
    "text"
}

REQUIRED_REVIEW_KEYS = {
    "potential_weaknesses",
    "missing_information",
    "suggested_improvements",
    "overall_risk_assessment"
}

# Prepended to every generation request. Keeps the model on the exact 5-key
# contract and forces the checklist to be grounded in the actual document.
STRICT_SYSTEM_PROMPT = """
You are an expert analyst. Read the provided document. Output ONLY a valid JSON object with these exact 5 keys: domain, draft_letter, citations, checklist, risk_check. The checklist must be specific to the document's contents.

Output contract:
- "domain": exactly "{domain}".
- "draft_letter": a complete, professional, ready-to-send letter grounded in the documents.
- "citations": a JSON array of objects shaped exactly {{"page": <integer page number>, "text": "<verbatim quote from that page>"}}. Use the exact page numbers shown in the document. Return an empty array if there is no supporting quote.
- "checklist": a JSON array of concrete, document-specific strings telling the user exactly what to attach, confirm, sign or submit for THIS document. Do not use generic boilerplate.
- "risk_check": a string describing the real weaknesses, missing information and risks of this case.

Do not add Markdown, code fences or any text outside the JSON object.
"""


_FENCE = re.compile(r"```(?:json|javascript|js)?", re.IGNORECASE)


def strip_code_fences(text: str) -> str:
    """Remove Markdown code fences (```` ``` ```` or ```` ```json ... ``` ````)."""
    text = text.strip()
    if "```" in text:
        text = _FENCE.sub("", text).replace("```", "").strip()
    return text


def _extract_json(raw_response: str) -> str:
    """Strip Markdown fences and surrounding prose before json.loads."""
    text = strip_code_fences(raw_response)
    if not text.startswith("{"):
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    return text


def parse_json_response(raw_response: str, error_message: str) -> dict:
    """Parse and validate a JSON object returned by the LLM."""

    if not isinstance(raw_response, str) or not raw_response.strip():
        raise ValueError(error_message)

    try:
        data = json.loads(_extract_json(raw_response))
    except json.JSONDecodeError as exc:
        snippet = " ".join(raw_response.strip().split())[:400]
        raise ValueError(f"{error_message} Raw response: {snippet!r}") from exc

    if not isinstance(data, dict):
        raise ValueError("AI response must be a JSON object.")

    return data


def generate_ai_response(
    user_query: str,
    domain: str = "medical",
    top_k: int = 5,
    document_id: str = None
):
    """
    Retrieve relevant PDF or webpage content and generate
    a structured, source-grounded AI response.

    If document_id is provided, retrieval is restricted
    to that specific document.
    """

    # Step 1: Validate input
    if domain not in PROMPTS:
        raise ValueError("Domain must be medical, tax, or tech.")

    if not isinstance(user_query, str) or not user_query.strip():
        raise ValueError("User query cannot be empty.")

    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
        raise ValueError("top_k must be a positive integer.")

    if document_id is not None:
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id cannot be empty.")

    if generate_embeddings is None or search_chunks is None:
        raise RuntimeError(
            "RAG dependencies are not installed (sentence-transformers / pinecone). "
            "Use generate_ai_response_from_pages for the document-grounded path."
        )

    # Step 2: Generate query embedding
    query_embedding = generate_embeddings([
        {"text": user_query}
    ])[0]

    # Step 3: Retrieve relevant chunks
    results = search_chunks(
        query_embedding,
        top_k=top_k,
        document_id=document_id
    )

    if not results.matches:
        raise ValueError("No relevant document content was found.")

    # Step 4: Prepare retrieved context
    retrieved_chunks = []

    for match in results.matches:
        data = match.to_dict()

        text = data.get("text")
        retrieved_document_id = data.get("document_id")

        if not isinstance(text, str) or not text.strip():
            continue

        # Additional protection against cross-document results.
        if (
            document_id is not None
            and retrieved_document_id != document_id
        ):
            continue

        page = data.get("page")
        source_url = data.get("source_url")

        # Validate PDF page metadata
        if page is not None:
            if isinstance(page, bool):
                raise ValueError("Invalid PDF page metadata.")

            try:
                numeric_page = float(page)
            except (TypeError, ValueError):
                raise ValueError("Invalid PDF page metadata.")

            if not numeric_page.is_integer() or numeric_page < 1:
                raise ValueError("Invalid PDF page metadata.")

            page = int(numeric_page)

        # Validate webpage URL metadata
        if source_url is not None:
            if not isinstance(source_url, str) or not source_url.startswith(
                ("https://", "http://")
            ):
                raise ValueError("Invalid webpage source URL metadata.")

        retrieved_chunks.append({
            "text": text,
            "document_id": retrieved_document_id,
            "page": page,
            "source_url": source_url
        })

    if not retrieved_chunks:
        raise ValueError("No usable document content was retrieved.")

    # Step 5: Build context with source information
    context_parts = []

    for chunk in retrieved_chunks:

        if chunk["page"] is not None:
            source_label = (
                f"PDF Document: {chunk['document_id']}\n"
                f"Page: {chunk['page']}"
            )

        elif chunk["source_url"]:
            source_label = (
                f"Webpage Document: {chunk['document_id']}\n"
                f"Source URL: {chunk['source_url']}"
            )

        else:
            source_label = (
                f"Document: {chunk['document_id']}\n"
                "Source information unavailable."
            )

        context_parts.append(
            f"{source_label}\n{chunk['text']}"
        )

    context = "\n\n".join(context_parts)

    # Step 6: Prepare source-grounded LLM input
    user_prompt = f"""
USER REQUEST:
{user_query}

RETRIEVED DOCUMENT CONTEXT:
{context}

STRICT SOURCE-GROUNDING RULES:

1. Treat the retrieved context as the only source of factual
   and procedural information.

2. Do not invent laws, rules, deadlines, forms, addresses,
   submission methods, eligibility conditions, or requirements.

3. Do not use general knowledge to fill gaps in the documents.

4. Do not present commonly used documents or procedures
   as mandatory unless the retrieved context explicitly
   supports that statement.

5. The draft may contain clearly labelled placeholders for
   information that the user must provide.

6. Do not invent the user's name, claim number, medical
   history, dates, provider details, or other personal facts.

7. If the retrieved context does not contain enough
   information to complete a section, say that the
   information must be verified.

8. The checklist must contain only items explicitly
   supported by the retrieved context or clearly identified
   as information the user needs to provide.

9. If the context does not support any checklist items,
   return an empty checklist.

10. The risk_check must identify actual limitations of
    the available evidence. Do not invent possible legal,
    medical, or procedural consequences.

11. Do not claim that a particular action is required
    unless the retrieved context supports it.

CITATION INSTRUCTIONS:

1. Every citation must use an exact quotation from a
   retrieved chunk.

2. Never invent quotations, page numbers, or URLs.

3. PDF citations must contain the actual page number
   and source_url must be null.

4. Webpage citations must contain the exact source URL
   and page must be null.

5. Do not cite information that is not supported by
   the retrieved context.

6. If no supporting citation exists, return an empty
   citations array.

HUMAN REVIEW:

The output is an AI-generated draft, not a verified
legal, medical, or professional decision.

A human must review it before use.

Return ONLY valid JSON using exactly these five keys:
domain, draft_letter, citations, checklist, risk_check.

Every citation must contain exactly:
- page
- source_url
- text

Do not add Markdown or text outside the JSON.
"""

    # Step 7: Generate AI response
    raw_response = generate_response(
        STRICT_SYSTEM_PROMPT.format(domain=domain) + "\n" + PROMPTS[domain],
        user_prompt,
    )

    response_data = parse_json_response(
        raw_response,
        "The AI did not return valid JSON."
    )

    # Step 8: Validate response structure
    if set(response_data.keys()) != REQUIRED_RESPONSE_KEYS:
        raise ValueError(
            "AI response does not match the required JSON structure."
        )

    if response_data["domain"] != domain:
        raise ValueError("AI returned an incorrect domain.")

    if not isinstance(response_data["draft_letter"], str):
        raise ValueError("draft_letter must be a string.")

    if not isinstance(response_data["citations"], list):
        raise ValueError("citations must be a list.")

    if not isinstance(response_data["checklist"], list):
        raise ValueError("checklist must be a list.")

    if not all(
        isinstance(item, str)
        for item in response_data["checklist"]
    ):
        raise ValueError("Every checklist item must be a string.")

    if not isinstance(response_data["risk_check"], str):
        raise ValueError("risk_check must be a string.")

    # Step 9: Verify citations against retrieved sources
    verified_citations = []

    for citation in response_data["citations"]:

        if not isinstance(citation, dict):
            continue

        if set(citation.keys()) != REQUIRED_CITATION_KEYS:
            continue

        quoted_text = citation.get("text")
        citation_page = citation.get("page")
        citation_url = citation.get("source_url")

        if not isinstance(quoted_text, str) or not quoted_text.strip():
            continue

        # A citation cannot refer to both source types.
        if citation_page is not None and citation_url is not None:
            continue

        citation_verified = False

        for chunk in retrieved_chunks:

            # Verify PDF citation
            if chunk["page"] is not None:

                if (
                    citation_page == chunk["page"]
                    and citation_url is None
                    and quoted_text in chunk["text"]
                ):
                    citation_verified = True
                    break

            # Verify webpage citation
            elif chunk["source_url"]:

                if (
                    citation_page is None
                    and citation_url == chunk["source_url"]
                    and quoted_text in chunk["text"]
                ):
                    citation_verified = True
                    break

        if citation_verified and citation not in verified_citations:
            verified_citations.append(citation)

    response_data["citations"] = verified_citations

    # Step 10: Run independent Opposing Agent review
    review = review_ai_response(
        response_data,
        context
    )

    # Step 11: Add independent review to risk_check
    review_text = (
        "\n\nIndependent Review:\n"
        + review["overall_risk_assessment"]
        + "\nPotential weaknesses: "
        + "; ".join(review["potential_weaknesses"])
        + "\nMissing information: "
        + "; ".join(review["missing_information"])
        + "\nSuggested improvements: "
        + "; ".join(review["suggested_improvements"])
    )

    response_data["risk_check"] += review_text

    return response_data


def generate_ai_response_from_pages(
    pages: list[dict],
    domain: str = "medical",
    user_query: str = "",
    max_context_chars: int = 60_000,
) -> dict:
    """Document-grounded generation without Pinecone or embeddings.

    Uses the page text extracted by the caller directly as context. This is the
    default provider path: it needs only an LLM key, so it runs with the base
    runtime dependencies.
    """

    if domain not in PROMPTS:
        raise ValueError("Domain must be medical, tax, or tech.")

    if not isinstance(pages, list) or not pages:
        raise ValueError("No document pages were provided.")

    query = (user_query or "").strip() or (
        "Analyze the attached case documents and draft a response."
    )

    blocks: list[str] = []
    valid_pages: set[int] = set()
    used = 0

    for page in pages:
        if not isinstance(page, dict):
            continue

        number = page.get("page")
        text = page.get("text")

        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            continue

        if not isinstance(text, str) or not text.strip():
            continue

        label = page.get("source") or "Document"
        block = f"{label} - Page {number}\n{text.strip()}"

        if used + len(block) > max_context_chars:
            break

        blocks.append(block)
        valid_pages.add(number)
        used += len(block)

    if not blocks:
        raise ValueError("No usable page text was provided.")

    context = "\n\n".join(blocks)

    user_prompt = f"""CASE REQUEST:
{query}

SOURCE DOCUMENTS (rulebook and case file, with page numbers):
{context}

Using ONLY the source documents above, produce the JSON response the system prompt requires.

RULES:
- Use the exact page numbers shown above for every citation.
- Quote citations verbatim from the source text.
- Do not invent facts, rules, deadlines, page numbers or URLs.
- If evidence is missing, say so in risk_check.

Return ONLY the JSON object."""

    system_prompt = STRICT_SYSTEM_PROMPT.format(domain=domain) + "\n" + PROMPTS[domain]
    raw_response = generate_response(system_prompt, user_prompt)
    return _coerce_result(
        parse_json_response(raw_response, "The AI did not return valid JSON."),
        domain,
        valid_pages,
    )


def _coerce_result(data: dict, domain: str, valid_pages: set[int]) -> dict:
    """Validate the 5-key shape and keep only citations pointing at real pages."""
    if not isinstance(data, dict):
        raise ValueError("AI response must be a JSON object.")

    missing = REQUIRED_RESPONSE_KEYS - set(data)
    if missing:
        raise ValueError(f"AI response is missing required keys: {sorted(missing)}")

    raw_domain = data.get("domain")
    if isinstance(raw_domain, str) and raw_domain.strip():
        if raw_domain.strip().lower() != domain:
            raise ValueError(f"AI returned an incorrect domain: {raw_domain!r}")

    draft = data.get("draft_letter")
    if not isinstance(draft, str) or not draft.strip():
        raise ValueError("draft_letter must be a non-empty string.")

    risk = data.get("risk_check")
    if not isinstance(risk, str):
        raise ValueError("risk_check must be a string.")

    checklist = data.get("checklist")
    if not isinstance(checklist, list) or not all(isinstance(i, str) for i in checklist):
        raise ValueError("checklist must be a list of strings.")

    citations: list[dict] = []
    for citation in data.get("citations") or []:
        if not isinstance(citation, dict):
            continue

        quoted = citation.get("text")
        page = citation.get("page")

        if not isinstance(quoted, str) or not quoted.strip():
            continue
        if isinstance(page, bool):
            continue

        try:
            page = int(page)
        except (TypeError, ValueError):
            continue

        if page not in valid_pages:
            continue

        citations.append({"page": page, "source_url": None, "text": quoted.strip()})

    return {
        "domain": domain,
        "draft_letter": draft,
        "citations": citations,
        "checklist": checklist,
        "risk_check": risk,
    }


def review_ai_response(
    draft_response: dict,
    document_context: str
):
    """
    Independently review an AI-generated response
    for unsupported claims and missing evidence.
    """

    review_prompt = f"""
Review the following AI-generated response.

ORIGINAL DOCUMENT CONTEXT:
{document_context}

GENERATED RESPONSE:
{json.dumps(draft_response, indent=2)}

YOUR TASK:

Identify specific problems in the generated response.

STRICT REVIEW RULES:

1. Use only the original document context as evidence.

2. Identify a weakness only when you can point to a
   specific unsupported or contradictory statement.

3. Do not introduce external facts, laws, deadlines,
   procedures, forms, addresses, or requirements.

4. Do not suggest specific submission methods or
   timeframes unless they appear in the context.

5. Do not describe a common document as mandatory
   unless the context explicitly says so.

6. Do not flag a missing detail as an error if the
   source simply does not provide that information.

7. Missing information should describe what is absent
   from the available context, not invent what must
   be supplied.

8. Suggested improvements must be limited to changes
   that can be justified using the provided context.

9. Do not invent weaknesses just to fill the response.

10. If the response is appropriately cautious and
    supported by the context, return empty arrays.

11. Do not repeat the same issue in multiple categories.

12. A human must review the final response.

Return ONLY valid JSON using exactly this structure:

{{
    "potential_weaknesses": [],
    "missing_information": [],
    "suggested_improvements": [],
    "overall_risk_assessment": ""
}}

Every array item must be a string.

Do not include Markdown or text outside the JSON.
"""

    raw_review = generate_response(
        OPPOSING_AGENT_PROMPT,
        review_prompt
    )

    review_data = parse_json_response(
        raw_review,
        "Opposing Agent did not return valid JSON."
    )

    if set(review_data.keys()) != REQUIRED_REVIEW_KEYS:
        raise ValueError(
            "Invalid Opposing Agent response structure."
        )

    for key in (
        "potential_weaknesses",
        "missing_information",
        "suggested_improvements"
    ):

        if not isinstance(review_data[key], list):
            raise ValueError(f"{key} must be a list.")

        if not all(
            isinstance(item, str)
            for item in review_data[key]
        ):
            raise ValueError(
                f"Every item in {key} must be a string."
            )

    if not isinstance(
        review_data["overall_risk_assessment"],
        str
    ):
        raise ValueError("Invalid overall risk assessment.")

    return review_data