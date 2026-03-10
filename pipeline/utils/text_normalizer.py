"""
Text normalization for AI responses.
Converts markdown to HTML, normalizes tags, handles line breaks.
"""

import html
import re

from ..channel_config import ChannelConfig


def normalize_ai_response(text: str, channel_config: ChannelConfig) -> str:
    """channel_id=tg: full TG-specific. channel_id=web: keep pre/code."""
    if not text:
        return text
    channel_id = channel_config.channel_id
    text = html.unescape(text)
    text = _smart_handle_body_tags(text)
    text = _remove_forbidden_tags(text, channel_id=channel_id)
    text = _markdown_to_html(text)
    text = _normalize_html_tags(text)
    text = _normalize_line_breaks(text)
    text = _normalize_colon_lists(text)
    text = _normalize_lists(text)
    text = _escape_special_chars(text, channel_id=channel_id)
    return text


def truncate_to_max_length(
    text: str,
    max_chars: int = 2500,
    suffix: str | None = None,
    acceptable_exceedance: int = 500,
) -> str:
    """Truncate to max_chars. Does not cut inside HTML tags."""
    if not text:
        return text
    soft_limit = max_chars + acceptable_exceedance
    if len(text) <= soft_limit:
        return text
    exceedance = len(text) - max_chars
    if suffix is None:
        suffix = "…" if exceedance <= acceptable_exceedance else f"\n\n… (limit {max_chars} characters)"
    max_content = max_chars - len(suffix)
    if len(text) <= max_content:
        return text
    search_region = text[: max_content + 1]

    def _inside_tag(t: str, pos: int) -> bool:
        last_lt = t.rfind("<", 0, pos)
        last_gt = t.rfind(">", 0, pos)
        return last_lt != -1 and last_lt > last_gt

    for find_s, add in [("\n\n", 2), ("\n", 1), (" ", 1)]:
        idx = search_region.rfind(find_s)
        if idx != -1:
            break_pos = idx + add
            if break_pos <= max_content and not _inside_tag(text, break_pos):
                return text[:break_pos] + suffix
    return text[:max_content] + suffix


def _smart_handle_body_tags(text: str) -> str:
    pattern = re.compile(r"(<body[^>]*>)(.*?)(</body[^>]*>)", re.DOTALL | re.IGNORECASE)

    def process_body_pair(m):
        return "\n" + m.group(2) + "\n"

    text = pattern.sub(process_body_pair, text)

    def replace_standalone_body(match):
        pos = match.start()
        before = text[:pos].rstrip()
        if not before or before[-1] in [":", "-", ".", "!", "?", ";", "\n"]:
            return "\n"
        return ""

    text = re.sub(r"<body[^>]*>", replace_standalone_body, text, flags=re.IGNORECASE)
    text = re.sub(r"</body[^>]*>", "\n", text, flags=re.IGNORECASE)
    return text


def _remove_forbidden_tags(text: str, channel_id: str = "tg") -> str:
    forbidden_tags = [
        "body", "div", "span", "p", "h1", "h2", "h3", "h4", "h5", "h6",
        "table", "tr", "td", "th", "thead", "tbody", "tfoot",
        "section", "article", "header", "footer", "nav", "aside", "main",
        "blockquote", "hr",
    ]
    if channel_id == "tg":
        forbidden_tags = [*forbidden_tags, "pre"]
    for tag in forbidden_tags:
        text = re.sub(rf"<{tag}[^>]*>", "", text, flags=re.IGNORECASE)
        text = re.sub(rf"</{tag}[^>]*>", "", text, flags=re.IGNORECASE)
    return text


def _markdown_to_html(text: str) -> str:
    code_placeholders = []

    def protect_code(match):
        placeholder = f"<CODE_PLACEHOLDER_{len(code_placeholders)}>"
        code_placeholders.append(match.group(1))
        return placeholder

    text = re.sub(r"`([^`]+)`", protect_code, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"__([^_]+)__", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"~~([^~]+)~~", r"<s>\1</s>", text)
    for i, code in enumerate(code_placeholders):
        text = text.replace(f"<CODE_PLACEHOLDER_{i}>", f"<code>{code}</code>")
    return text


def _normalize_html_tags(text: str) -> str:
    replacements = {
        r"<strong>": "<b>", r"</strong>": "</b>",
        r"<em>": "<i>", r"</em>": "</i>",
        r"<ins>": "<u>", r"</ins>": "</u>",
        r"<strike>": "<s>", r"</strike>": "</s>",
    }
    for old, new in replacements.items():
        text = re.sub(old, new, text, flags=re.IGNORECASE)
    return text


def _normalize_line_breaks(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def _normalize_colon_lists(text: str) -> str:
    if not text or re.search(r"<(ul|ol|li)[^>]*>", text, re.IGNORECASE):
        return text
    original_text = text
    colon_list_pattern = r":(\s*)((?:\d+[.)]|[-*]))"

    def add_newline_after_colon(match):
        return ":\n" + match.group(1) + match.group(2)

    text = re.sub(colon_list_pattern, add_newline_after_colon, text)
    list_item_pattern = r"([^\n])(\s+)(\d+[.)]|[-*])(\s+)"

    def add_newline_before_item(match):
        before_char, spaces_before, marker, spaces_after = match.group(1), match.group(2), match.group(3), match.group(4)
        if before_char == "\n" or before_char == ":":
            return match.group(0)
        match_pos = match.start()
        text_before = original_text[max(0, match_pos - 500) : match_pos]
        if ":" in text_before:
            return before_char + "\n" + spaces_before + marker + spaces_after
        return match.group(0)

    text = re.sub(list_item_pattern, add_newline_before_item, text)
    return text


def _normalize_lists(text: str) -> str:
    result_parts = []
    last_pos = 0

    for match in re.finditer(r"<(ul|ol)[^>]*>(.*?)</\1>", text, flags=re.DOTALL | re.IGNORECASE):
        result_parts.append(text[last_pos : match.start()])
        list_content = match.group(2)
        items = []
        closed_items = re.findall(r"<li[^>]*>(.*?)</li>", list_content, re.DOTALL | re.IGNORECASE)
        items.extend([item.strip() for item in closed_items if item.strip()])
        unclosed_pattern = r"<li[^>]*>((?:(?!</li>)(?!<li[^>]*>).)*?)(?=<li[^>]*>|$)"
        for unclosed_match in re.finditer(unclosed_pattern, list_content, re.DOTALL | re.IGNORECASE):
            item_content = unclosed_match.group(1).strip()
            if item_content and item_content not in items:
                items.append(item_content)
        if items:
            list_items = []
            for i, item in enumerate(items, 1):
                cleaned = re.sub(
                    r"<(?!/?(?:b|i|u|s|code|strong|em|ins|strike))[^>]+>", "", item, flags=re.IGNORECASE
                )
                cleaned = re.sub(
                    r"</(?!(?:b|i|u|s|code|strong|em|ins|strike))[^>]+>", "", cleaned, flags=re.IGNORECASE
                )
                cleaned = cleaned.strip()
                if cleaned:
                    list_items.append(f"{i}. {cleaned}")
            if list_items:
                list_text = "\n".join(list_items)
                if match.start() > 0 and text[match.start() - 1] not in ["\n", "\r"]:
                    list_text = "\n" + list_text
                next_pos = match.end()
                while next_pos < len(text) and text[next_pos] in [" ", "\t"]:
                    next_pos += 1
                if next_pos < len(text) and text[next_pos] not in ["\n", "\r"]:
                    list_text = list_text + "\n"
                result_parts.append(list_text)
        last_pos = match.end()

    result_parts.append(text[last_pos:])
    text = "".join(result_parts)
    text = re.sub(r"<li[^>]*>(.*?)</li>", r"\1", text, flags=re.DOTALL | re.IGNORECASE)

    lines = text.split("\n")
    result_lines = []
    in_list = False
    list_counter = 0
    consecutive_empty_lines = 0

    for line in lines:
        md_list_match = re.match(r"^[\s]*([-*+]|\d+\.)\s+(.+)$", line)
        if md_list_match:
            marker, content = md_list_match.group(1), md_list_match.group(2).strip()
            if re.match(r"^\d+\.$", marker):
                existing_number = int(marker.rstrip("."))
                result_lines.append(f"{existing_number}. {content}")
                in_list = True
                list_counter = existing_number
            else:
                list_counter = 1 if not in_list else list_counter + 1
                in_list = True
                result_lines.append(f"{list_counter}. {content}")
            consecutive_empty_lines = 0
        else:
            if not line.strip():
                consecutive_empty_lines += 1
                if consecutive_empty_lines >= 2 and in_list:
                    in_list = False
                    list_counter = 0
                result_lines.append(line)
            else:
                if in_list:
                    in_list = False
                    list_counter = 0
                consecutive_empty_lines = 0
                result_lines.append(line)

    return "\n".join(result_lines)


def _escape_special_chars(text: str, channel_id: str = "tg") -> str:
    tag_placeholders = []
    allowed = r"b|i|u|s|code|strong|em|ins|strike|br|a"
    if channel_id == "web":
        allowed += r"|pre"
    tag_pattern = rf"</?(?:{allowed})[^>]*>"

    def protect_tag(match):
        placeholder = f"__HTML_TAG_{len(tag_placeholders)}__"
        tag_placeholders.append(match.group(0))
        return placeholder

    text = re.sub(tag_pattern, protect_tag, text, flags=re.IGNORECASE)
    text = re.sub(r"&(?!amp;|lt;|gt;|quot;|#\d+;|#x[0-9a-fA-F]+;)", "&amp;", text)
    text = text.replace("<", "&lt;").replace(">", "&gt;")
    for i, tag in enumerate(tag_placeholders):
        text = text.replace(f"__HTML_TAG_{i}__", tag)
    return text
