"""
Input/output and session types. [ADAPTATION] get_session, save_context are your implementations.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol, TypedDict

from .channel_config import CHANNEL_TG, ChannelConfig


# --- Core data contracts (Judge, Summarizer, State) ---

INTENT_VALUES = (
    "definition",
    "explanation",
    "price",
    "comparison",
    "how_to",
    "troubleshooting",
    "recommendation",
    "factual_query",
    "opinion",
    "clarification",
    "continuation",
    "other",
)


class Turn(TypedDict, total=False):
    """
    Structured turn from summarize_turn. One dialog cycle compressed.
    anchor_entity: only in mode A (block has no anchor yet).
    """

    intent: str  # one of INTENT_VALUES
    constraints: Dict[str, Optional[str]]  # {"location": ..., "timeframe": ...}
    key_entities: List[str]  # 5-10 terms preserving literal wording
    anchor_entity: Optional[str]  # mode A only


# Judge raw output: exactly one token.
# SAME — same topic, no rotation
# SWITCH:<exact_title> — return to past block, title must match other_blocks_titles
# NEW — new topic, rotation to fresh block


@dataclass
class AIInput:
    """User input for one cycle. [ADAPTATION] channel_config: use get_channel_config(client) or your preset."""

    user_text: str
    tokens_describe: int = 0
    media_description: Optional[str] = None
    content_parts: Optional[List[Any]] = None
    is_from_document: bool = False
    channel_config: ChannelConfig = field(default_factory=lambda: CHANNEL_TG)


@dataclass
class AIResult:
    """Model response and metadata for context update."""

    response_text: str
    usage_metadata: Dict[str, Any] = field(default_factory=dict)
    tokens_describe: int = 0
    media_description: Optional[str] = None
    tokens_judge: int = 0
    context_changed: bool = False
    return_to_title: Optional[str] = None
    rotation_applied: bool = False
    rotated_state: Optional[Dict[str, Any]] = None
    rotated_history: Optional[str] = None


@dataclass
class Session:
    """Minimal session for pipeline. [ADAPTATION] Your store returns this from get_session."""

    session_id: str
    user_id: int = 0
    state: Optional[str] = None
    title: Optional[str] = None
    tokens_total: Optional[int] = None
    tokens_input: Optional[int] = None
    tokens_output: Optional[int] = None
    tokens_reasoning: Optional[int] = None
    tokens_summarize: Optional[int] = None
    tokens_describe: Optional[int] = None
    conversation_context: Optional[str] = None
    conversation_history: Optional[str] = None
    display_history: Optional[str] = None
    summary_count: Optional[int] = None
    chain_count: Optional[int] = None


class LLMClient(Protocol):
    """
    LLM contract. [ADAPTATION] Implement with your client.
    See CONTRACTS.md for input/output formats (Judge, Summarizer, Router).
    """

    async def judge_context_change(
        self, user_message: str, state: dict, *, model: Optional[str] = None
    ) -> tuple[bool, Optional[str], int]:
        """
        Input: user_message, state (dict with current_block, other_blocks_titles).
        Output: (context_changed, return_to_title, tokens).
        LLM must return: SAME | SWITCH:<exact_title> | NEW. See prompts/judge_prompt.
        """
        ...
    async def summarize_turn(
        self,
        user_message: str,
        ai_response: str,
        *,
        media_description: Optional[str] = None,
        existing_anchor: Optional[str] = None,
        model: Optional[str] = None,
    ) -> tuple[Dict[str, Any], Optional[str], int]:
        """
        Input: user_message, ai_response, media_description, existing_anchor (None=mode A).
        Output: (turn: Turn, new_anchor, tokens). turn → state.current_block.turns.
        See prompts/state_summarizer_prompt for schema.
        """
        ...
    async def summarize_block_for_title(
        self, content: Any, *, existing_titles: Optional[List[str]] = None, model: Optional[str] = None
    ) -> tuple[Optional[str], int]: ...
    async def generate_session_title(
        self, user_message: str, *, model: Optional[str] = None
    ) -> tuple[Optional[str], int]: ...
    async def route_request(
        self, prompt: str, system_prompt: str, *, model: Optional[str] = None
    ) -> tuple[Optional[Dict[str, Any]], int]: ...
    async def send_message_plain(
        self,
        prompt: str,
        system_prompt: str,
        *,
        model: str = "",
        cached_content_name: Optional[str] = None,
        content_parts: Optional[List[Any]] = None,
        tool_ids: Optional[List[str]] = None,
        max_output_tokens: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]: ...
    def extract_plain_response(self, response: Dict[str, Any]) -> tuple[Optional[str], Dict[str, Any]]: ...


class PipelineServices(Protocol):
    """Services for the pipeline. [ADAPTATION] Provide llm_client, context_manager, get_session."""

    @property
    def llm_client(self) -> LLMClient: ...
    @property
    def context_manager(self) -> Any: ...  # ContextManager
    async def get_session(
        self, user_id: int, session_id: Optional[str], channel_id: str
    ) -> Optional[Session]: ...
