# AI Chat Pipeline

A modular conversation pipeline for LLM-powered chat applications. Handles context management, topic switching, summarization, and response post-processing. Provider-agnostic: plug in your Gemini, OpenAI, or other LLM client.

## What it does

Long conversations blow up context size and cost. This pipeline keeps growth **linear** instead of exponential:

1. **Judge** — On each message, decides: same topic (SAME), return to a past topic (SWITCH), or new topic (NEW).
2. **Rotation** — When the topic changes, the current block is closed (summarized to a short title), archived, and a fresh block starts. Only the current block's structured state goes to the main model.
3. **Summarization** — After each turn, the raw exchange is replaced by a compact structured turn (intent, constraints, key_entities). Intentional loss of verbatim text in exchange for token savings.
4. **Router** — Classifies the request into rules (search, definition, reasoning, etc.) and adjusts the main call (e.g. injects web search when needed).
5. **Post-process** — Citations, normalization, HTML escaping, truncation — all driven by channel config.

**Flow:** validate → judge → rotation → router → main LLM call → post-process → update context.

## Pipeline flow

```mermaid
flowchart TD
    A[User Message] --> B[Validate + Normalize]
    B --> C[Judge Context Change]
    C -->|SAME| D[Current Block]
    C -->|SWITCH| E[Rotation + Restore Block]
    C -->|NEW| F[New Block]
    D --> G[Router → Rules + Grounding control]
    E --> G
    F --> G
    G --> H[Main LLM]
    H --> I[Isolated Summarizer → structured turn]
    I --> J[Update State + Token Accounting]
    J --> K[Post-process: citations, HTML, truncate]
```

## Entry point

```python
response_text, context_update_params = await process_user_message(
    services, user_id, input_data, session_id=None
)
```

On success: persist via `context_manager.update_context(**context_update_params)` and send `response_text` to the user.

## Integration points

| Where | What |
|-------|------|
| **get_session** | `services.get_session(user_id, session_id, channel_id)` → `Session` or `None`. Your store (DB, cache). |
| **save_context** | `ContextManager(save_context=...)`. Called with `(session_id, updates)`. Your persistence. |
| **LLMClient** | Judge, summarize_turn, summarize_block_for_title, generate_session_title, route_request, send_message_plain (tool_ids, max_output_tokens), extract_plain_response. Your Gemini/OpenAI client. |
| **AIInput** | Use `channel_config=get_channel_config("messenger")` or `CHANNEL_WEB` for web. Override `ChannelConfig` for custom limits. |
| **validate_user_input** | Optional: tighten limits per channel. |
| **Post-process** | Built into `process_response`. Parameters from `channel_config`. |
| **Error message** | `_error_message(exc)` in ai_actions: map API errors to user-facing text. |

## Structure

- **`ai_actions.py`** — `process_user_message`, `process_with_ai`, `validate_user_input`. Single entry, full flow.
- **`context.py`** — `ContextManager`: prompt prep, rotation, update_context, record_error_tokens. Uses `save_context(session_id, updates)` instead of a repo.
- **`state_helpers.py`** — State shape and helpers: `parse_state`, `initial_state`, `is_empty_session`, `state_to_prompt_main`, `format_block_for_title`, etc.
- **`channel_config.py`** — `ChannelConfig`, presets (e.g. messenger, web). Limits, system prompt, citation rules.
- **`router.py`** — Load rules, resolve selected rules, build `RequestSignature` (tool_ids, rules_block, extract_grounding).
- **`post_process.py`** — Citations, normalize, escape, truncate. Uses `channel_config`.
- **`schemas.py`** — `AIInput`, `AIResult`, `Session`, `LLMClient`, `PipelineServices`.
- **`config.py`** — Constants (models, limits). [ADAPTATION] Override or pass from app.
- **`prompts/`** — Judge, state summarizer (mode A/B), block title, session title, router, system prompt (messenger/web).

## Usage

1. Implement `LLMClient` (your Gemini/OpenAI client), `PipelineServices` (llm_client, context_manager, get_session), and `save_context(session_id, updates)`.
2. Build `ContextManager(llm_client, save_context)` and inject it into your services with `get_session`.
3. Call `process_user_message(services, user_id, input_data, session_id=None)`.
4. On success: `await context_manager.update_context(**context_update_params)`, then send `response_text` to the user.

## Update plans (fundamental)

| Area | Direction |
|------|-----------|
| **Provider-agnostic parsing** | Replace hardcoded response field names (tokens, grounding chunks) with provider config. Add provider → field-path mapping; new LLM = new config, no parser changes. |
| **Hybrid grounding** | At request/month threshold: switch to external search (e.g. Perplexity) + summarization tool; main LLM answers from summary + sources instead of native grounding. |
| **Streaming** | SSE on backend, live response chunks on frontend. Requires streaming support in LLMClient and incremental state updates. |

## Dependencies

Standard library + typing. No Gemini/Telegram deps; your code provides `LLMClient` and persistence.
