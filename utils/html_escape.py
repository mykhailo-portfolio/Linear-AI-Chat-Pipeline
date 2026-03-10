"""Escape unsupported HTML tags. TG: b,i,u,s,code,a. Web: +pre."""

import re

from ..channel_config import ChannelConfig


def escape_unsupported_html_tags(text: str, channel_config: ChannelConfig) -> str:
    allowed_tags = {"b", "strong", "i", "em", "u", "ins", "s", "strike", "code", "a"}
    if channel_config.channel_id == "web":
        allowed_tags = {*allowed_tags, "pre"}

    parts = []
    i = 0
    in_code = False
    open_tags = []

    while i < len(text):
        if text[i : i + 6] == "<code>":
            parts.append("<code>")
            i += 6
            in_code = True
            open_tags.append("code")
            continue
        elif text[i : i + 7] == "</code>":
            parts.append("</code>")
            i += 7
            in_code = False
            if open_tags and open_tags[-1] == "code":
                open_tags.pop()
            continue

        if in_code:
            if text[i] == "<":
                parts.append("&lt;")
                i += 1
            elif text[i] == ">":
                parts.append("&gt;")
                i += 1
            else:
                parts.append(text[i])
                i += 1
        else:
            match = re.match(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)([^>]*)>", text[i:])
            if match:
                full_tag = match.group(0)
                is_closing = match.group(1) == "/"
                tag_name = match.group(2).lower()

                if tag_name in allowed_tags:
                    if is_closing:
                        if open_tags and open_tags[-1] == tag_name:
                            open_tags.pop()
                            parts.append(full_tag)
                        else:
                            parts.append(full_tag.replace("<", "&lt;").replace(">", "&gt;"))
                    else:
                        open_tags.append(tag_name)
                        parts.append(full_tag)
                else:
                    parts.append(full_tag.replace("<", "&lt;").replace(">", "&gt;"))
                i += len(full_tag)
            else:
                parts.append(text[i])
                i += 1

    while open_tags:
        tag = open_tags.pop()
        if tag != "code":
            parts.append(f"</{tag}>")

    return "".join(parts)
