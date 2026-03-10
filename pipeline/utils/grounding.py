"""
Extract grounding chunks (uri, title) from API response.
Provider-agnostic: parses groundingMetadata.groundingChunks.
"""

from typing import Any


def extract_grounding_chunks(response: dict[str, Any] | None) -> list[tuple[str, str]]:
    """
    Parse groundingMetadata.groundingChunks from response.
    Returns list of (uri, title) in order ([1] → chunks[0], ...).
    """
    if not response:
        return []
    meta = response.get("groundingMetadata") or response.get("grounding_metadata") or {}
    if not meta:
        candidates = response.get("candidates") or []
        if candidates:
            candidate = candidates[0]
            meta = candidate.get("groundingMetadata") or candidate.get("grounding_metadata") or {}
    raw_chunks = meta.get("groundingChunks") or meta.get("grounding_chunks") or []
    result: list[tuple[str, str]] = []
    for chunk in raw_chunks:
        web = chunk.get("web") or {}
        uri = (web.get("uri") or "").strip() if isinstance(web.get("uri"), str) else ""
        title = (web.get("title") or "").strip() if isinstance(web.get("title"), str) else ""
        if uri:
            result.append((uri, title))
    return result
