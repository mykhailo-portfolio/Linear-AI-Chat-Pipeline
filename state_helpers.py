"""
State structure helpers for stateful conversation flow.

State format (JSON):
{
  "current_block": {
    "block_id": "b0",
    "block_title": null,
    "anchor_entity": null,
    "turns": [{"intent": "...", "constraints": {...}, "key_entities": [...]}]
  },
  "other_blocks_titles": ["..."],
  "other_blocks_history": {"b0": {"title": "...", "turns": [...]}}
}
"""

import json
import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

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


def parse_state(raw: str | None) -> Dict[str, Any] | None:
    """Parse state from string. Returns None if empty/invalid."""
    if not raw or not raw.strip():
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "current_block" in data:
            return data
    except (json.JSONDecodeError, TypeError) as e:
        logger.warning("Failed to parse state: %s", e)
    return None


def initial_state() -> Dict[str, Any]:
    """Fresh state for new session."""
    return {
        "current_block": {
            "block_id": "b0",
            "block_title": None,
            "anchor_entity": None,
            "turns": [],
        },
        "other_blocks_titles": [],
        "other_blocks_history": {},
    }


def get_fallback_turn() -> Dict[str, Any]:
    """Minimal structured turn when summarizer fails."""
    return {
        "intent": "factual_query",
        "constraints": {"location": None, "timeframe": None},
        "key_entities": [],
    }


def next_block_id(state: Dict[str, Any]) -> str:
    """Generate next block_id."""
    existing = set()
    cb = state.get("current_block") or {}
    if cb.get("block_id"):
        existing.add(cb["block_id"])
    for bid in (state.get("other_blocks_history") or {}).keys():
        existing.add(bid)
    idx = 0
    while f"b{idx}" in existing:
        idx += 1
    return f"b{idx}"


def _format_turn(t: Dict[str, Any]) -> str:
    """Format single turn for display."""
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


def state_to_prompt(state: Dict[str, Any], user_message: str) -> str:
    """Format state for model input (turns + other_blocks_titles)."""
    cb = state.get("current_block") or {}
    turns = cb.get("turns") or []
    other_titles = state.get("other_blocks_titles") or []
    lines = ["Current message:", user_message, ""]
    if turns:
        lines.append("Current block (turns):")
        for i, t in enumerate(turns, 1):
            lines.append(f"  {i}. {_format_turn(t)}")
        lines.append("")
    if other_titles:
        lines.append("Other blocks (past topics, titles only):")
        for t in other_titles:
            lines.append(f"  - {t}")
        lines.append("")
    return "\n".join(lines)


def get_existing_titles(state: Dict[str, Any]) -> List[str]:
    """All titles in session (other_blocks + current if has title)."""
    titles = list(state.get("other_blocks_titles") or [])
    cb = state.get("current_block") or {}
    if cb.get("block_title"):
        titles.append(cb["block_title"])
    return titles


def is_empty_session(state: Dict[str, Any] | None) -> bool:
    """True if no history (no turns, no other_blocks). Judge can be skipped."""
    if not state:
        return True
    cb = state.get("current_block") or {}
    turns = cb.get("turns") or []
    history = state.get("other_blocks_history") or {}
    return len(turns) == 0 and len(history) == 0


def state_to_prompt_main(state: Dict[str, Any], user_message: str, *, initial: bool) -> str:
    """Format for main model: anchor + intent + constraints + key_entities. initial=True only at session start."""
    cb = state.get("current_block") or {}
    anchor = cb.get("anchor_entity")
    turns = cb.get("turns") or []
    lines = [f"initial: {str(initial).lower()}", "Current message:", user_message, ""]
    if anchor or turns:
        lines.append("Current block:")
        if anchor:
            lines.append(f"  anchor: {anchor}")
        if turns:
            last_turn = turns[-1] if isinstance(turns[-1], dict) else {}
            intent = last_turn.get("intent", "other")
            constraints = last_turn.get("constraints") or {}
            entities = _collect_key_entities(turns)
            lines.append(f"  intent: {intent}")
            if constraints and any(v for v in constraints.values() if v):
                c_str = ", ".join(f"{k}={v}" for k, v in constraints.items() if v)
                if c_str:
                    lines.append(f"  constraints: {c_str}")
            if entities:
                lines.append(f"  entities: {', '.join(entities)}")
        lines.append("")
    return "\n".join(lines)


def _collect_key_entities(turns: List[Dict[str, Any]], limit: int = 50) -> List[str]:
    seen: set = set()
    result: List[str] = []
    for t in reversed(turns):
        if not isinstance(t, dict):
            continue
        for e in (t.get("key_entities") or [])[::-1]:
            if isinstance(e, str) and e.strip() and e not in seen and len(result) < limit:
                seen.add(e)
                result.insert(0, e)
    return result


def format_block_for_title(state: Dict[str, Any]) -> str:
    """Format current_block (anchor + turns) for block title summarizer."""
    cb = state.get("current_block") or {}
    anchor = cb.get("anchor_entity")
    turns = cb.get("turns") or []
    lines = []
    if anchor:
        lines.append(f"anchor: {anchor}")
    for i, t in enumerate(turns, 1):
        if isinstance(t, dict):
            lines.append(f"  {i}. {_format_turn(t)}")
    return "\n".join(lines) if lines else ""
