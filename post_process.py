"""
Post-process AI response: citations, normalize, escape, truncate.
[ADAPTATION] Parameters from channel_config. Replace utils with your own if needed.
"""

from .channel_config import ChannelConfig
from .config import ACCEPTABLE_EXCEEDANCE
from .utils.citation_utils import apply_citations, apply_sources_from_text
from .utils.grounding import extract_grounding_chunks
from .utils.html_escape import escape_unsupported_html_tags
from .utils.text_normalizer import normalize_ai_response, truncate_to_max_length


def process_response(
    response_text: str,
    ai_response: dict | None,
    channel_config: ChannelConfig,
    extract_grounding: bool = False,
) -> str:
    """
    Citations → normalize → escape → truncate.
    extract_grounding: from RequestSignature — extract grounding chunks.
    """
    if not response_text:
        return response_text

    chunks: list[tuple[str, str]] = []
    if extract_grounding and ai_response:
        chunks = extract_grounding_chunks(ai_response)

    if chunks:
        response_text = apply_citations(response_text, chunks, channel_config)
    else:
        response_text = apply_sources_from_text(response_text)

    response_text = normalize_ai_response(response_text, channel_config)
    response_text = escape_unsupported_html_tags(response_text, channel_config)

    max_chars = (
        channel_config.max_response_chars_with_citations
        if chunks
        else channel_config.max_response_chars
    )
    response_text = truncate_to_max_length(
        response_text,
        max_chars=max_chars,
        acceptable_exceedance=ACCEPTABLE_EXCEEDANCE,
    )

    return response_text
