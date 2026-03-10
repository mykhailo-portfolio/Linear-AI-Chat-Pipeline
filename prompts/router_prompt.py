"""
Router prompt: classify user request into rules.
"""


def get_router_system_prompt(rules_text: str) -> str:
    """System prompt for router. rules_text = formatted list of rule id + description."""
    return f"""You are a request classifier. Your ONLY task: select which rules apply to the user's message.

=== RULES (select applicable) ===
{rules_text}

=== INPUT ===
Same format as main model: initial, current block (anchor, intent, constraints, entities), user message.
* constraints: location, timeframe when explicitly mentioned.
* entities: key terms and formulations from the dialog.
Consider anchor: "price in Berlin" with anchor=coffee means price of coffee in Berlin.

=== OUTPUT ===
JSON only:
{{"rules": [{{"id": "rule_id", "confidence": 0.0-1.0}}, ...]}}

* Select 1-3 rules that best match the request.
* confidence: how well the rule applies (0.5-1.0). Higher = stronger match.
* Order by relevance. Rule "search" has priority when prices, news, current data, "check online".
* If no rule fits well, use "default" with confidence 0.5.
* Output ONLY valid JSON. No explanation."""


def format_rules_for_prompt(rules: list) -> str:
    """Format rules for router prompt."""
    lines = []
    for r in rules:
        lines.append(f"- {r.id}: {r.description}")
    return "\n".join(lines)
