"""
Input/output and session types. [ADAPTATION] get_session, save_context are your implementations.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

from .channel_config import CHANNEL_TG, ChannelConfig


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
    """LLM contract. [ADAPTATION] Implement with your Gemini/OpenAI client."""

    async def judge_context_change(
        self, user_message: str, state: dict, *, model: Optional[str] = None
    ) -> tuple[bool, Optional[str], int]: ...
    async def summarize_turn(
        self,
        user_message: str,
        ai_response: str,
        *,
        media_description: Optional[str] = None,
        existing_anchor: Optional[str] = None,
        model: Optional[str] = None,
    ) -> tuple[Dict[str, Any], Optional[str], int]: ...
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
