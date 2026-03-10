"""
Portfolio pipeline: full flow from message in to response out.
Single entry point: process_user_message. [ADAPTATION] get_session, save_context, LLMClient.
"""

from .ai_actions import process_user_message, process_with_ai, validate_user_input
from .channel_config import CHANNEL_TG, CHANNEL_WEB, ChannelConfig, get_channel_config
from .config import (
    AGENT_MODEL,
    GOOGLE_SEARCH_GROUNDING,
    ROUTER_ENABLED,
    SUMMARIZATION_MODEL,
    MAX_RESPONSE_SYMBOLS,
)
from .context import ContextManager
from .schemas import (
    AIInput,
    AIResult,
    INTENT_VALUES,
    Session,
    Turn,
    LLMClient,
    PipelineServices,
)
from .state_helpers import initial_state, parse_state, is_empty_session

__all__ = [
    "INTENT_VALUES",
    "Turn",
    "process_user_message",
    "process_with_ai",
    "validate_user_input",
    "ContextManager",
    "AIInput",
    "AIResult",
    "Session",
    "LLMClient",
    "PipelineServices",
    "ChannelConfig",
    "CHANNEL_TG",
    "CHANNEL_WEB",
    "get_channel_config",
    "initial_state",
    "parse_state",
    "is_empty_session",
    "AGENT_MODEL",
    "SUMMARIZATION_MODEL",
    "MAX_RESPONSE_SYMBOLS",
    "GOOGLE_SEARCH_GROUNDING",
    "ROUTER_ENABLED",
]
