"""
Router schemas: Rule, RuleMatch, RouterResult, RequestSignature.
"""

from dataclasses import dataclass, field
from typing import List


@dataclass
class RequestSignature:
    """Request signature: result of rules mapping."""

    tool_ids: List[str] = field(default_factory=list)
    rules_block: str = ""
    extract_grounding: bool = False


@dataclass
class Rule:
    """Rule from config."""

    id: str
    description: str
    affects_signature: bool = False
    priority: int = 0


@dataclass
class RuleMatch:
    """Rule with confidence from router."""

    id: str
    confidence: float


@dataclass
class RouterResult:
    """Router result."""

    rules: List[RuleMatch] = field(default_factory=list)
