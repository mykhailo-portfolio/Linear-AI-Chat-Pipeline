"""
Citation utils: [N] → clickable links.
Provider-agnostic. chunks = [(uri, title), ...].
"""

import html
import re

from ..channel_config import ChannelConfig
from .text_normalizer import truncate_to_max_length


def apply_citations(
    text: str,
    chunks: list[tuple[str, str]],
    channel_config: ChannelConfig,
) -> str:
    """Replace [N] with <a href="uri">title</a>. TG: strip/truncate on limit."""
    if not text or not chunks:
        return text

    max_links = min(channel_config.citation_max_links, len(chunks))
    effective_max = channel_config.citation_max_chars
    used_chunks = chunks[:max_links]
    strict_limit = channel_config.channel_id == "tg"

    if not re.search(r"\[\d+\]", text):
        result = text + _format_sources_block(used_chunks)
        if strict_limit and len(result) > effective_max:
            result = truncate_to_max_length(result, max_chars=effective_max, acceptable_exceedance=0)
        return result

    def replace_citation(match: re.Match) -> str:
        n = int(match.group(1))
        if n > len(used_chunks) or n < 1:
            return ""
        uri, title = used_chunks[n - 1]
        if not uri or not uri.strip():
            return ""
        escaped_uri = html.escape(uri, quote=True)
        link_text = (title or "").strip() or f"[{n}]"
        escaped_text = html.escape(link_text)
        return f'<a href="{escaped_uri}">{escaped_text}</a>'

    result = re.sub(r"\[(\d+)\]", replace_citation, text)

    if strict_limit and len(result) > effective_max:
        result = _strip_citation_links(result)
        result = truncate_to_max_length(result, max_chars=effective_max, acceptable_exceedance=0)

    return result


def _format_sources_block(chunks: list[tuple[str, str]]) -> str:
    links = []
    for uri, title in chunks:
        if not uri or not uri.strip():
            continue
        escaped_uri = html.escape(uri.strip(), quote=True)
        link_text = (title or "").strip() or escaped_uri
        escaped_text = html.escape(link_text)
        links.append(f'<a href="{escaped_uri}">{escaped_text}</a>')
    if not links:
        return ""
    return "\n\nSources: " + ", ".join(links)


def _strip_citation_links(text: str) -> str:
    result = re.sub(r'<a\s+href="[^"]*">[^<]*</a>', "", text, flags=re.IGNORECASE)
    result = re.sub(r"  +", " ", result)
    return result


_SOURCES_MARKERS = re.compile(
    r"\*\*\*(?:Источники|Sources|Джерела):\*\*\*|"
    r"(?:Источники|Sources|Джерела):\s*|"
    r"(?:Источники|Sources|Джерела)\s*:",
    re.IGNORECASE,
)
_DOMAIN_RE = re.compile(
    r"\b([a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?\.[a-zA-Z]{2,}(?:\.[a-zA-Z]{2,})?)\b"
)
_RAW_HTTPS_RE = re.compile(r"https?://[^\s<>\"')\]]+")


def apply_sources_from_text(text: str) -> str:
    """When no grounding metadata: extract domains from Sources block, make links."""
    if not text or not text.strip():
        return text
    match = _SOURCES_MARKERS.search(text)
    if not match:
        return text
    sources_start = match.end()
    sources_section = text[sources_start:]
    domains = list(dict.fromkeys(_DOMAIN_RE.findall(sources_section)))
    if not domains:
        return text
    result = _RAW_HTTPS_RE.sub("", text)
    for domain in domains:
        escaped_domain = html.escape(domain)
        escaped_uri = html.escape(f"https://{domain}", quote=True)
        link = f'<a href="{escaped_uri}">{escaped_domain}</a>'
        pattern = re.compile(r"\b" + re.escape(domain) + r"\b")
        result = pattern.sub(link, result)
    result = re.sub(r"  +", " ", result)
    return result
