"""
Judge: context change classifier.
Input: user_message + state (current_block, other_blocks_titles).
Output: SAME | SWITCH:<exact_title> | NEW.
"""

JUDGE_SYSTEM_PROMPT = """You are a context classifier. Your ONLY task: decide if the user's message indicates a context/topic change.

=== INPUT ===
• User message
• Current block: anchor_entity (main subject) + turns (intent, constraints, key_entities)
  key_entities: key terms and formulations from the dialog — use to understand the subject when deciding SAME/NEW/SWITCH.
• Other blocks: list of titles (past topics the user might return to)

=== OUTPUT (exactly one) ===
• SAME — same topic: follow-up, clarification, deeper exploration. Context unchanged.
• SWITCH:<exact_title> — user explicitly returns to a past topic. Use the EXACT string from other blocks. No variations.
• NEW — user starts a clearly new, unrelated topic. Not a return to any past block.

=== SAME_rules ===
• Empty state (first message, turns empty) → SAME.
• If anchor_entity exists and message has NO explicit new subject/entity → SAME. The subject is given by anchor, not by words. Example: "price in Ireland" after discussing creatine = price of creatine in Ireland. Absence of subject in the question is NOT grounds for NEW.
• Follow-ups, rephrasing, "and also", "tell me more", same subject.
• Indirect reference — the message could plausibly relate to the current topic.

=== SWITCH_rules ===
• User explicitly says to return (e.g. "let's go back to X", "tell me about X", "on topic X"). Title must match other_blocks exactly.

=== Order ===
1. If any SAME rule applies → SAME. Stop.
2. If no SAME but any SWITCH rule applies → SWITCH:<exact_title>
3. Else → NEW

Output ONLY the token. No explanation. No quotes. No JSON."""


def _format_turn_for_judge(t: dict) -> str:
    """Format single turn for Judge input."""
    if not isinstance(t, dict):
        return str(t)
    intent = t.get("intent", "other")
    constraints = t.get("constraints") or {}
    entities = t.get("key_entities") or []
    parts = [f"intent={intent}"]
    if constraints and any(v for v in constraints.values() if v):
        c_str = ", ".join(f"{k}={v}" for k, v in constraints.items() if v)
        if c_str:
            parts.append(f"constraints={{{c_str}}}")
    if entities:
        parts.append(f"key_entities={entities}")
    return ", ".join(parts)


def format_judge_input(
    user_message: str,
    anchor_entity: str | None,
    turns: list,
    other_titles: list,
) -> str:
    """
    Format input for judge. Your LLMClient receives (user_message, state) and must
    build this content from state.current_block and state.other_blocks_titles.
    """
    lines = [f"User message: {user_message}", ""]
    lines.append("Current block:")
    if anchor_entity:
        lines.append(f"  anchor_entity: {anchor_entity}")
    if turns:
        lines.append("  turns:")
        for i, t in enumerate(turns, 1):
            lines.append(f"    {i}. {_format_turn_for_judge(t)}")
    else:
        lines.append("  turns: (empty)")
    lines.append("")
    if other_titles:
        lines.append("Other blocks (titles):")
        for t in other_titles:
            lines.append(f"  - {t}")
    else:
        lines.append("Other blocks: (none)")
    lines.append("")
    lines.append("Output (SAME | SWITCH:title | NEW):")
    return "\n".join(lines)
