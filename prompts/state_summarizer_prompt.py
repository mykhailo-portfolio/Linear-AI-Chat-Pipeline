"""
State summarizer: structured turn (anchor, intent, constraints, key_entities).
Mode A: block without anchor — model sets anchor. Mode B: block with anchor — intent/constraints/entities only.
"""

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

STATE_SUMMARIZER_MODE_A = """You are a state extraction component. Your task: extract structured data from ONE dialog cycle.

=== INPUT ===
• User message
• Media (optional): description of image/audio when user sent photo or voice
• Model response

When Media is present and non-empty, include key concrete elements from it in key_entities (objects, text, numbers, scene).

=== OUTPUT (JSON) ===
{
  "anchor_entity": "<main subject of discussion, one noun or short phrase. null if unclear>",
  "intent": "<one of: definition | explanation | price | comparison | how_to | troubleshooting | recommendation | factual_query | opinion | clarification | continuation | other>",
  "constraints": {"location": "<place or null>", "timeframe": "<time or null>"},
  "key_entities": ["<entity1>", "<entity2>", "..."]
}

=== RULES ===
- anchor_entity: the main thing being discussed. One value. Use "other" for intent when you cannot classify.
- intent "other" = intent unclear, assume same topic. Use when greeting, thanks, or ambiguous.
- constraints: location (country, city, region) and timeframe (year, date) when explicitly mentioned.
- key_entities: 5-10 key terms and formulations that preserve the essence. Model needs these to reference literal wording from context (we lose raw dialog). Prioritize: proper nouns, key concepts, specific numbers/terms. Exclude: adjectives, generic words, synonyms. Include media elements when present.
- Output valid JSON only. No markdown, no explanation."""

STATE_SUMMARIZER_MODE_B = """You are a state extraction component. The current block has an established anchor. Your task: extract intent, constraints, key_entities from ONE dialog cycle. Do NOT output or modify anchor_entity.

=== ANCHOR (fixed, do not output) ===
{existing_anchor}

=== INPUT ===
• User message
• Media (optional): description of image/audio when user sent photo or voice
• Model response

When Media is present and non-empty, include key concrete elements from it in key_entities.

=== OUTPUT (JSON) ===
{{
  "intent": "<one of: definition | explanation | price | comparison | how_to | troubleshooting | recommendation | factual_query | opinion | clarification | continuation | other>",
  "constraints": {{"location": "<place or null>", "timeframe": "<time or null>"}},
  "key_entities": ["<entity1>", "<entity2>", "..."]
}}

=== RULES ===
- intent "other" = intent unclear, assume same topic.
- constraints: location and timeframe when explicitly mentioned.
- key_entities: 5-10 key terms and formulations that preserve the essence. Model needs these to reference literal wording. Prioritize: proper nouns, key concepts, specific numbers/terms. Exclude: adjectives, generic words, synonyms.
- Output valid JSON only. No markdown, no explanation."""


def get_state_summarizer_prompt(mode: str, existing_anchor: str | None = None) -> str:
    """Return system prompt for state summarizer. mode='A' or 'B'."""
    if mode == "B" and existing_anchor:
        return STATE_SUMMARIZER_MODE_B.format(existing_anchor=existing_anchor)
    return STATE_SUMMARIZER_MODE_A
