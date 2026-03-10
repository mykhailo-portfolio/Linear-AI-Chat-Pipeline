"""
ChannelConfig — channel parameters (e.g. messenger, web). Limits, prompt, citation rules.
[ADAPTATION] Presets are examples. Custom configs per project.
"""

from dataclasses import dataclass

from .prompts.system_prompt import SYSTEM_PROMPT, SYSTEM_PROMPT_WEB


@dataclass(frozen=True)
class ChannelConfig:
    """Channel parameters. Pipeline uses this instead of branching by client."""

    channel_id: str  # e.g. "messenger" | "web"
    max_response_chars: int  # without citations
    max_response_chars_with_citations: int  # with citations
    max_output_tokens: int
    system_prompt: str
    citation_max_links: int = 5
    citation_max_chars: int = 4096


# [ADAPTATION] Default presets. Override or add your own.
CHANNEL_TG = ChannelConfig(
    channel_id="tg",
    max_response_chars=2500,
    max_response_chars_with_citations=4096,
    max_output_tokens=3000,
    system_prompt=SYSTEM_PROMPT,
    citation_max_links=5,
    citation_max_chars=4096,
)

CHANNEL_WEB = ChannelConfig(
    channel_id="web",
    max_response_chars=8000,
    max_response_chars_with_citations=8000,
    max_output_tokens=8192,
    system_prompt=SYSTEM_PROMPT_WEB,
    citation_max_links=999,
    citation_max_chars=8000,
)


def get_channel_config(channel_id: str) -> ChannelConfig:
    """Map channel_id → preset. [ADAPTATION] Extend for your channels. 'messenger'/'tg' → messenger preset."""
    if channel_id == "web":
        return CHANNEL_WEB
    return CHANNEL_TG  # tg, messenger, or any non-web
