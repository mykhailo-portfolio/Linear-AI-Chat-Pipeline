"""
Pipeline config. [ADAPTATION] Override or pass from your app (e.g. env, client-specific limits).
"""

import os

AGENT_MODEL = os.getenv("AGENT_MODEL", "models/gemini-2.5-flash")
SUMMARIZATION_MODEL = "models/gemini-2.5-flash-lite"
MAX_RESPONSE_SYMBOLS = int(os.getenv("MAX_RESPONSE_SYMBOLS", "2500"))
ACCEPTABLE_EXCEEDANCE = 500
GOOGLE_SEARCH_GROUNDING = os.getenv("GOOGLE_SEARCH_GROUNDING", "false").lower() in ("true", "1", "yes")
ROUTER_ENABLED = os.getenv("ROUTER_ENABLED", "true").lower() in ("true", "1", "yes")
FALLBACK_BLOCK_TITLE = "Untitled"
MAX_USER_MESSAGE_SYMBOLS = int(os.getenv("MAX_USER_MESSAGE_SYMBOLS", "16000"))
MAX_DOCUMENT_TEXT_SYMBOLS = int(os.getenv("MAX_DOCUMENT_TEXT_SYMBOLS", "50000"))
