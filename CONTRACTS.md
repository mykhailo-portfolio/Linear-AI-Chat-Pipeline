# Pipeline contracts

Core contracts that define how modules connect. LLMClient implementation must produce/consume these formats.

---

## State

```json
{
  "current_block": {
    "block_id": "b0",
    "block_title": null,
    "anchor_entity": null,
    "turns": [{"intent": "...", "constraints": {...}, "key_entities": [...]}]
  },
  "other_blocks_titles": ["..."],
  "other_blocks_history": {"b0": {"title": "...", "turns": [...], "anchor_entity": ...}}
}
```

- `anchor_entity` — main subject of current block. Set by summarizer (mode A).
- `turns` — list of Turn. Each turn = one dialog cycle.

---

## Turn (schema.Turn)

Output of `summarize_turn`. One cycle compressed.

| Field | Type | Mode A | Mode B |
|-------|------|--------|--------|
| intent | str | ✓ | ✓ |
| constraints | {location, timeframe} | ✓ | ✓ |
| key_entities | [str] | ✓ | ✓ |
| anchor_entity | str \| null | ✓ | — |

`intent` ∈ INTENT_VALUES: definition, explanation, price, comparison, how_to, troubleshooting, recommendation, factual_query, opinion, clarification, continuation, other.

---

## Judge

**Input:** `user_message`, `state` (dict with current_block, other_blocks_titles).
**Input format:** `prompts/judge_prompt.format_judge_input` — user_message, anchor_entity, turns, other_titles.

**Output (raw LLM):** exactly one token:
- `SAME` — same topic, no rotation
- `SWITCH:<exact_title>` — return to past block. Title must match `other_blocks_titles` exactly.
- `NEW` — new topic, rotation to fresh block

**Parsed:** `(context_changed: bool, return_to_title: str | None, tokens: int)`.

---

## Summarizer

**Input:** `user_message`, `ai_response`, `media_description`, `existing_anchor`.
- `existing_anchor is None` → mode A (output includes anchor_entity)
- `existing_anchor` set → mode B (output intent, constraints, key_entities only)

**Output:** `(turn: Turn, new_anchor: str | None, tokens: int)`.
- Mode A: `new_anchor` = anchor_entity from response
- Mode B: `new_anchor` = None

**Prompts:** `prompts/state_summarizer_prompt.get_state_summarizer_prompt(mode, existing_anchor)`.

---

## Router

**Input:** `prompt` (same as main), `system_prompt` from `prompts/router_prompt.get_router_system_prompt(rules_text)`.

**Output:** `{"rules": [{"id": "rule_id", "confidence": 0.0-1.0}, ...]}`.

---

## Main

**Input:** `prompt` from `state_to_prompt_main(state, user_message, initial)`, `system_prompt` from `channel_config.system_prompt` + rules_block + grounding note.

**Output:** plain text. `extract_plain_response` → `(text, usage_metadata)`.

---

## Data flow

```
User message
    → Judge(state) → SAME | SWITCH | NEW
    → [if SWITCH/NEW] Rotation (close block, save, restore or new)
    → Router(prompt) → rules
    → Main(prompt, system_prompt, tool_ids) → response
    → post_process
    → Summarizer(user_message, response) → Turn
    → state.current_block.turns.append(Turn)
    → state.current_block.anchor_entity = new_anchor (mode A)
```
