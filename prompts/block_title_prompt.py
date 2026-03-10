BLOCK_TITLE_SYSTEM_PROMPT_BASE = """You are a titling component. Your task: produce a title (1–2 sentences) for the given dialog block.

INPUT: structured block (anchor + turns with intent, constraints, key_entities). No narrative text.

RULES:
- Output ONLY the title. No quotes, no extra text.
- Output in English.
- Use anchor and key_entities to build an informative title. Include proper nouns, places, numbers, key terms—whatever helps identify the topic when the user returns.
- Title must be specific enough to distinguish this block from others. If the block covers several subtopics, include 1–3 key terms.
- Be concise but informative: "Coffee: definition, price in Berlin" or "Berlin: population, attractions"."""

RULE_NO_DUPLICATE = """
- Do NOT duplicate any of the existing titles in this session (listed below). Produce a unique title."""


def get_block_title_prompt(existing_titles: list[str] | None = None) -> str:
    """Return system prompt for block title."""
    prompt = BLOCK_TITLE_SYSTEM_PROMPT_BASE
    if existing_titles:
        prompt += RULE_NO_DUPLICATE + "\nExisting titles: " + "; ".join(existing_titles)
    return prompt
