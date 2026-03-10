"""
Single entry point: process_user_message -> process_with_ai.
[ADAPTATION] get_session (resolve session), save/send after return.
Post-process (citations, normalize, truncate) is built into process_response.
"""

import logging
from typing import Optional, Tuple

from .config import (
    AGENT_MODEL,
    GOOGLE_SEARCH_GROUNDING,
    MAX_DOCUMENT_TEXT_SYMBOLS,
    MAX_USER_MESSAGE_SYMBOLS,
    ROUTER_ENABLED,
)
from .post_process import process_response
from .router import build_signature_from_rules, load_rules, resolve_selected_rules
from .router_schemas import RequestSignature, RuleMatch, RouterResult
from .schemas import AIInput, AIResult, PipelineServices, Session
from .state_helpers import initial_state, is_empty_session, parse_state

logger = logging.getLogger(__name__)


def _estimate_tokens(text: str) -> int:
    return max(0, len(text or "") // 4)


def _error_message(_exc: BaseException) -> str:
    """[ADAPTATION] Map API/client errors to user-facing message."""
    return "Something went wrong. Please try again."


def validate_user_input(input_data: AIInput) -> dict:
    """[ADAPTATION] Optional: tighten limits per client."""
    if not input_data.user_text or not input_data.user_text.strip():
        if not input_data.content_parts:
            return {"valid": False, "error_message": "Message cannot be empty."}
        return {"valid": True}
    max_len = MAX_DOCUMENT_TEXT_SYMBOLS if input_data.is_from_document else MAX_USER_MESSAGE_SYMBOLS
    if len(input_data.user_text) > max_len:
        return {"valid": False, "error_message": f"Message too long. Max {max_len} characters."}
    return {"valid": True}


async def process_user_message(
    services: PipelineServices,
    user_id: int,
    input_data: AIInput,
    session_id: Optional[str] = None,
) -> Tuple[str, Optional[dict]]:
    """
    Single entry point. Returns (response_text, context_update_params).
    On error: (error_message, None). On success: (response_text, dict for update_context).
    [ADAPTATION] services.get_session(user_id, session_id, client) must return Session or None.
    After return: caller persists via context_manager.update_context(...) and sends response_text (optionally post_process).
    """
    try:
        channel_id = input_data.channel_config.channel_id
        # [ADAPTATION] Resolve session (e.g. from DB by user_id/session_id)
        session = await services.get_session(user_id, session_id, channel_id)
        if not session:
            return ("Failed to get session. Try again or /start.", None)

        return await process_with_ai(
            services=services,
            session=session,
            input_data=input_data,
            user_id=user_id,
        )
    except Exception as e:
        logger.error("Error processing message: %s", e, exc_info=True)
        return ("An error occurred. Please try again later.", None)


async def process_with_ai(
    services: PipelineServices,
    session: Session,
    input_data: AIInput,
    user_id: int = 0,
) -> Tuple[str, Optional[dict]]:
    """Full pipeline: validate -> judge -> rotation -> session title (if new) -> main call -> build result."""
    try:
        validation_result = validate_user_input(input_data)
        if not validation_result["valid"]:
            return (validation_result.get("error_message", "Invalid message."), None)

        state_raw = session.state
        state = parse_state(state_raw)

        use_judge = not is_empty_session(state)
        rotated_state = None
        rotated_history = None
        tokens_judge = 0
        ctx_changed = False
        ret_title = None

        if use_judge:
            ctx_changed, ret_title, tokens_judge = await services.llm_client.judge_context_change(
                user_message=input_data.user_text, state=state or {}
            )
            if ctx_changed:
                rotated_state, rotated_history = await services.context_manager.apply_rotation_before_main(
                    session=session,
                    context_changed=True,
                    return_to_title=ret_title,
                    user_message=input_data.user_text,
                )
            else:
                rotated_state = state if state else initial_state()

        if not use_judge:
            rotated_state = state if state else initial_state()

        session_title = None
        session_title_tokens = 0
        if not use_judge and not session.title:
            try:
                session_title, session_title_tokens = await services.llm_client.generate_session_title(
                    input_data.user_text or ""
                )
            except Exception as e:
                logger.warning("Session title generation failed: %s", e)
            if not session_title:
                session_title = "New chat"

        initial = not use_judge
        channel_config = input_data.channel_config
        prompt = services.context_manager.prepare_prompt_main(
            user_message=input_data.user_text, state=rotated_state, initial=initial
        )

        # Router → selected_rules → signature
        selected_rules: list = []
        if ROUTER_ENABLED:
            all_rules = load_rules()
            from .prompts.router_prompt import format_rules_for_prompt, get_router_system_prompt

            router_system = get_router_system_prompt(format_rules_for_prompt(all_rules))
            router_data, _ = await services.llm_client.route_request(
                prompt=prompt,
                system_prompt=router_system,
            )
            if router_data and router_data.get("rules"):
                router_result = RouterResult(
                    rules=[
                        RuleMatch(id=r["id"], confidence=r["confidence"])
                        for r in router_data["rules"]
                    ]
                )
                selected_rules = resolve_selected_rules(router_result, all_rules)

        signature: RequestSignature = build_signature_from_rules(
            selected_rules,
            grounding_enabled=GOOGLE_SEARCH_GROUNDING,
        )

        system_prompt = services.context_manager.get_system_prompt(
            channel_config,
            rules_block=signature.rules_block,
            add_grounding_note=signature.extract_grounding,
        )

        try:
            ai_response = await services.llm_client.send_message_plain(
                prompt=prompt,
                system_prompt=system_prompt,
                model=AGENT_MODEL,
                cached_content_name=None,
                content_parts=input_data.content_parts,
                tool_ids=signature.tool_ids,
                max_output_tokens=channel_config.max_output_tokens,
            )
        except Exception as api_err:
            tokens_in = _estimate_tokens(system_prompt + prompt)
            await services.context_manager.record_error_tokens(session.session_id, tokens_in, tokens_error_output=0)
            return (_error_message(api_err), None)

        if not ai_response:
            tokens_in = _estimate_tokens(system_prompt + prompt)
            await services.context_manager.record_error_tokens(session.session_id, tokens_in, tokens_error_output=0)
            return (_error_message(Exception("Empty response")), None)

        response_text, usage_metadata = services.llm_client.extract_plain_response(ai_response)

        response_text = process_response(
            response_text or "",
            ai_response,
            channel_config,
            extract_grounding=signature.extract_grounding,
        )

        if not response_text or not response_text.strip():
            logger.warning("Empty response after processing")
            return ("Failed to produce a response. Try rephrasing.", None)

        result = AIResult(
            response_text=response_text,
            usage_metadata=usage_metadata,
            tokens_describe=input_data.tokens_describe,
            media_description=input_data.media_description,
            tokens_judge=tokens_judge,
            context_changed=ctx_changed,
            return_to_title=ret_title,
            rotation_applied=ctx_changed,
            rotated_state=rotated_state if ctx_changed else None,
            rotated_history=rotated_history if ctx_changed else None,
        )

        context_update_params = {
            "session": session,
            "user_message": input_data.user_text,
            "result": result,
            "session_title": session_title,
            "session_title_tokens": session_title_tokens,
        }
        return (response_text, context_update_params)

    except Exception as e:
        logger.error("Error in AI processing: %s", e, exc_info=True)
        return ("An error occurred. Please try again later.", None)
