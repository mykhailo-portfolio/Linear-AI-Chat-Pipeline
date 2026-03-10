"""
Context management: prompt preparation, rotation, state update after turn.
[ADAPTATION] save_context(session_id, updates) is your persistence.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

from .channel_config import ChannelConfig
from .config import FALLBACK_BLOCK_TITLE, SUMMARIZATION_MODEL
from .schemas import AIResult, Session
from .state_helpers import (
    format_block_for_title,
    get_existing_titles,
    get_fallback_turn,
    initial_state,
    next_block_id,
    parse_state,
    state_to_prompt_main,
)

logger = logging.getLogger(__name__)


class ContextManager:
    """
    Prepares prompt from state; apply_rotation_before_main; update_context (summarize turn, append).
    Uses save_context(session_id, updates) instead of a repo.
    """

    def __init__(
        self,
        llm_client: Any,  # LLMClient protocol
        save_context: Callable[[str, Dict[str, Any]], Awaitable[None]],
    ):
        self.llm_client = llm_client
        self.save_context = save_context

    def prepare_prompt_main(self, user_message: str, state: Dict[str, Any] | None, *, initial: bool) -> str:
        """Prompt for main model: current block only. initial=True only at session start."""
        if not state:
            state = initial_state()
        return state_to_prompt_main(state, user_message, initial=initial)

    def get_system_prompt(
        self,
        channel_config: ChannelConfig,
        rules_block: str = "",
        add_grounding_note: bool = False,
    ) -> str:
        """System prompt for main model. rules_block, add_grounding_note from RequestSignature."""
        base = channel_config.system_prompt
        if rules_block:
            base += "\n\n" + rules_block
        if add_grounding_note:
            base += "\n\nSearch tool is available — use it when you need fresh/current data. Do not search blindly. When you use it: output only your answer as plain text. No search UI, carousels, chips."
        return base

    async def apply_rotation_before_main(
        self,
        session: Session,
        context_changed: bool,
        return_to_title: Optional[str],
        user_message: str,
    ) -> tuple[Dict[str, Any], Optional[str]]:
        """Close current block, optionally restore another. Persists via save_context."""
        if not context_changed:
            return (parse_state(session.state) or initial_state(), None)

        state = parse_state(session.state) or initial_state()
        cb = state.get("current_block") or {}
        history = dict(state.get("other_blocks_history") or {})
        other_titles = list(state.get("other_blocks_titles") or [])
        old_context = session.conversation_context or ""

        block_title = cb.get("block_title")
        if block_title is None:
            try:
                block_content = format_block_for_title(state)
                block_title, _ = await self.llm_client.summarize_block_for_title(
                    block_content,
                    existing_titles=get_existing_titles(state),
                    model=SUMMARIZATION_MODEL,
                )
            except Exception as e:
                logger.warning("Block title generation failed: %s", e)
                block_title = FALLBACK_BLOCK_TITLE
            if not block_title:
                block_title = FALLBACK_BLOCK_TITLE

        block_id = cb.get("block_id") or next_block_id(state)
        history[block_id] = {
            "title": block_title,
            "turns": cb.get("turns") or [],
            "anchor_entity": cb.get("anchor_entity"),
        }
        other_titles = [block_title] + other_titles
        state["other_blocks_titles"] = other_titles
        state["other_blocks_history"] = history

        block_content = old_context if old_context and old_context != "empty" else ""
        new_history = f"--- {block_title} ---\n{block_content}\n" + (session.conversation_history or "")

        if return_to_title:
            restored = None
            for bid, hblock in list(history.items()):
                if hblock.get("title") == return_to_title:
                    restored = (bid, hblock)
                    break
            if restored:
                bid, hblock = restored
                del history[bid]
                other_titles = [t for t in other_titles if t != return_to_title]
                state["other_blocks_history"] = history
                state["other_blocks_titles"] = other_titles
                state["current_block"] = {
                    "block_id": bid,
                    "block_title": return_to_title,
                    "anchor_entity": hblock.get("anchor_entity"),
                    "turns": list(hblock.get("turns") or []),
                }
            else:
                next_id = next_block_id(state)
                state["current_block"] = {"block_id": next_id, "block_title": None, "turns": []}
        else:
            next_id = next_block_id(state)
            state["current_block"] = {
                "block_id": next_id,
                "block_title": None,
                "anchor_entity": None,
                "turns": [],
            }

        state_json = json.dumps(state, ensure_ascii=False)
        await self.save_context(
            session.session_id,
            {
                "state": state_json,
                "conversation_history": new_history,
                "summary_count": (session.summary_count or 0) + 1,
            },
        )
        return (state, new_history)

    async def update_context(
        self,
        session: Session,
        user_message: str,
        result: AIResult,
        session_title: Optional[str] = None,
        session_title_tokens: int = 0,
    ) -> bool:
        """Summarize turn, append to state, persist. [ADAPTATION] save_context receives full updates dict."""
        try:
            um = result.usage_metadata
            total_tokens = um.get("total_token_count") or um.get("totalTokenCount") or 0
            prompt_tokens = um.get("prompt_token_count") or um.get("promptTokenCount") or 0
            response_tokens = um.get("candidates_token_count") or um.get("candidatesTokenCount") or 0
            reasoning_tokens = um.get("thoughts_token_count") or um.get("thoughtsTokenCount") or 0

            new_tokens_total = (session.tokens_total or 0) + total_tokens
            new_tokens_input = (session.tokens_input or 0) + prompt_tokens
            new_tokens_output = (session.tokens_output or 0) + response_tokens
            new_tokens_reasoning = (session.tokens_reasoning or 0) + reasoning_tokens
            new_chain_count = (session.chain_count or 0) + 1
            new_part = f"user: {user_message}, model: {result.response_text}"

            state_pre = (
                result.rotated_state
                if (result.rotation_applied and result.rotated_state is not None)
                else (parse_state(session.state) or initial_state())
            )
            existing_anchor = (state_pre.get("current_block") or {}).get("anchor_entity")

            try:
                turn, new_anchor, summarizer_tokens = await self.llm_client.summarize_turn(
                    user_message,
                    result.response_text,
                    media_description=result.media_description,
                    existing_anchor=existing_anchor,
                    model=SUMMARIZATION_MODEL,
                )
            except Exception as e:
                logger.warning("[SUM] exception -> fallback: %s", e, exc_info=True)
                turn = get_fallback_turn()
                new_anchor = None
                summarizer_tokens = 0

            state = (
                result.rotated_state
                if (result.rotation_applied and result.rotated_state is not None)
                else (parse_state(session.state) or initial_state())
            )
            cb = state.get("current_block") or {}
            history = state.get("other_blocks_history") or {}
            other_titles = state.get("other_blocks_titles") or []
            old_context = session.conversation_context or ""
            old_history = session.conversation_history or ""

            if not result.context_changed or result.rotation_applied:
                turns = list(cb.get("turns") or [])
                turns.append(turn)
                cb_update = {**cb, "turns": turns}
                if new_anchor and not cb.get("anchor_entity"):
                    cb_update["anchor_entity"] = new_anchor
                state["current_block"] = cb_update
                if result.rotation_applied and result.rotated_history is not None:
                    new_context = new_part
                    new_history = result.rotated_history
                else:
                    new_context = f"{old_context}\n{new_part}" if old_context and old_context != "empty" else new_part
                    new_history = old_history
                new_summary_count = (session.summary_count or 0) + (1 if result.rotation_applied else 0)
            else:
                turns_to_close = list(cb.get("turns") or []) + [turn]
                cb_with_turn = {**cb, "turns": turns_to_close}
                if new_anchor and not cb.get("anchor_entity"):
                    cb_with_turn["anchor_entity"] = new_anchor
                state_with_turn = {**state, "current_block": cb_with_turn}
                block_title = cb_with_turn.get("block_title")
                if block_title is None:
                    try:
                        block_content = format_block_for_title(state_with_turn)
                        block_title, block_title_tokens = await self.llm_client.summarize_block_for_title(
                            block_content,
                            existing_titles=get_existing_titles(state_with_turn),
                            model=SUMMARIZATION_MODEL,
                        )
                        summarizer_tokens += block_title_tokens
                    except Exception as e:
                        logger.warning("Block title generation failed: %s", e)
                        block_title = FALLBACK_BLOCK_TITLE
                if not block_title:
                    block_title = FALLBACK_BLOCK_TITLE
                block_id = cb_with_turn.get("block_id") or next_block_id(state)
                history[block_id] = {
                    "title": block_title,
                    "turns": turns_to_close,
                    "anchor_entity": cb_with_turn.get("anchor_entity"),
                }
                other_titles = [block_title] + other_titles
                state["other_blocks_titles"] = other_titles
                state["other_blocks_history"] = history
                block_content = old_context if old_context and old_context != "empty" else new_part
                new_history = f"--- {block_title} ---\n{block_content}\n" + (old_history or "")
                new_summary_count = (session.summary_count or 0) + 1
                if result.return_to_title:
                    restored = None
                    for bid, hblock in history.items():
                        if hblock.get("title") == result.return_to_title:
                            restored = (bid, hblock)
                            break
                    if restored:
                        bid, hblock = restored
                        del history[bid]
                        other_titles = [t for t in other_titles if t != result.return_to_title]
                        state["other_blocks_history"] = history
                        state["other_blocks_titles"] = other_titles
                        state["current_block"] = {
                            "block_id": bid,
                            "block_title": result.return_to_title,
                            "anchor_entity": hblock.get("anchor_entity"),
                            "turns": list(hblock.get("turns") or []) + [turn],
                        }
                    else:
                        next_id = next_block_id(state)
                        state["current_block"] = {
                            "block_id": next_id,
                            "block_title": None,
                            "anchor_entity": new_anchor,
                            "turns": [turn],
                        }
                else:
                    next_id = next_block_id(state)
                    state["current_block"] = {
                        "block_id": next_id,
                        "block_title": None,
                        "anchor_entity": new_anchor,
                        "turns": [turn],
                    }
                new_context = new_part

            state_json = json.dumps(state, ensure_ascii=False)
            display_list: List[Dict[str, str]] = []
            try:
                if session.display_history:
                    display_list = json.loads(session.display_history)
                if not isinstance(display_list, list):
                    display_list = []
            except (TypeError, json.JSONDecodeError):
                display_list = []
            ts = datetime.now(timezone.utc).isoformat()
            display_list.append({"role": "user", "content": user_message, "timestamp": ts})
            display_list.append({"role": "assistant", "content": result.response_text, "timestamp": ts})
            display_history_json = json.dumps(display_list, ensure_ascii=False)

            new_tokens_summarize = (
                (session.tokens_summarize or 0) + summarizer_tokens + result.tokens_judge + session_title_tokens
            )
            new_tokens_describe = (session.tokens_describe or 0) + result.tokens_describe
            new_tokens_total = (
                new_tokens_total
                + summarizer_tokens
                + result.tokens_describe
                + result.tokens_judge
                + session_title_tokens
            )

            updates = {
                "conversation_context": new_context,
                "conversation_history": new_history,
                "display_history": display_history_json,
                "chain_count": new_chain_count,
                "summary_count": new_summary_count,
                "tokens_total": new_tokens_total,
                "tokens_input": new_tokens_input,
                "tokens_output": new_tokens_output,
                "tokens_reasoning": new_tokens_reasoning,
                "tokens_summarize": new_tokens_summarize,
                "tokens_describe": new_tokens_describe,
                "state": state_json,
            }
            if session_title is not None and not session.title:
                updates["title"] = session_title
            await self.save_context(session.session_id, updates)
            return True
        except Exception as e:
            logger.error("Error updating context: %s", e, exc_info=True)
            return False

    async def record_error_tokens(
        self,
        session_id: str,
        tokens_error_input: int,
        tokens_error_output: int = 0,
    ) -> None:
        """Record tokens spent on failed request. [ADAPTATION] save_context merges/accumulates as needed."""
        await self.save_context(
            session_id,
            {
                "tokens_error_input": tokens_error_input,
                "tokens_error_output": tokens_error_output,
            },
        )
