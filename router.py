"""
Router: load rules, resolve selected rules, build RequestSignature.
"""

import json
import logging
from pathlib import Path
from typing import List

from .router_schemas import RequestSignature, Rule, RuleMatch, RouterResult

logger = logging.getLogger(__name__)

RULES_PATH = Path(__file__).resolve().parent / "config" / "rules.json"
ROUTER_RULES_LIMIT = 3
DEFAULT_RULE_ID = "default"


def build_signature_from_rules(
    selected_rules: List[Rule],
    grounding_enabled: bool = True,
) -> RequestSignature:
    """
    Single place: rule → request impact.
    grounding_enabled: master switch (GOOGLE_SEARCH_GROUNDING).
    selected_rules empty = legacy: grounding follows grounding_enabled.
    """
    if not selected_rules:
        return RequestSignature(
            tool_ids=["search"] if grounding_enabled else [],
            rules_block="",
            extract_grounding=grounding_enabled,
        )
    tool_ids: List[str] = []
    extract_grounding = False
    for r in selected_rules:
        if not r.affects_signature:
            continue
        if r.id == "search" and grounding_enabled:
            tool_ids.append("search")
            extract_grounding = True
    rules_block = _build_rules_block(selected_rules)
    return RequestSignature(tool_ids=tool_ids, rules_block=rules_block, extract_grounding=extract_grounding)


def load_rules() -> List[Rule]:
    """Load rules from config/rules.json."""
    try:
        data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning("Failed to load rules from %s: %s", RULES_PATH, e)
        return _default_rules()
    rules = []
    for item in data:
        if isinstance(item, dict) and item.get("id"):
            rules.append(
                Rule(
                    id=item["id"],
                    description=item.get("description", ""),
                    affects_signature=item.get("affects_signature", False),
                    priority=item.get("priority", 0),
                )
            )
    return rules if rules else _default_rules()


def _default_rules() -> List[Rule]:
    """Fallback when config missing."""
    return [
        Rule(
            id="default",
            description="General: answer from knowledge, use search if needed.",
            affects_signature=False,
            priority=0,
        ),
    ]


def resolve_selected_rules(
    router_result: RouterResult,
    all_rules: List[Rule],
    limit: int = ROUTER_RULES_LIMIT,
) -> List[Rule]:
    """
    Sort by confidence (desc), prioritize affects_signature, take top N.
    Returns Rule objects (not RuleMatch).
    """
    rules_by_id = {r.id: r for r in all_rules}
    matches = [m for m in router_result.rules if m.id in rules_by_id]
    if not matches:
        default = rules_by_id.get(DEFAULT_RULE_ID)
        if default:
            return [default]
        return all_rules[:1] if all_rules else []

    def key(m: RuleMatch) -> tuple:
        r = rules_by_id.get(m.id)
        sig = 1 if (r and r.affects_signature) else 0
        return (-sig, -m.confidence)

    matches.sort(key=key)
    selected = matches[:limit]
    return [rules_by_id[m.id] for m in selected]


def _build_rules_block(selected_rules: List[Rule]) -> str:
    """Build RULES block for main prompt."""
    if not selected_rules:
        return ""
    lines = ["=== RULES ==="]
    for r in selected_rules:
        lines.append(f"* {r.id}: {r.description}")
    return "\n".join(lines)
