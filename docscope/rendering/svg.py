"""Sanitize standalone SVGs and Markdown image assets without loading resources."""

import re
from xml.etree import ElementTree as ET

from defusedxml import ElementTree as SafeET

from ..runtime.files import DocumentError

FORBIDDEN = {
    "script",
    "foreignObject",
    "iframe",
    "object",
    "embed",
    "audio",
    "video",
    "a",
    "animate",
    "animateMotion",
    "animateTransform",
    "set",
}
SAFE_STYLE = {
    "fill",
    "fill-opacity",
    "stroke",
    "stroke-width",
    "stroke-opacity",
    "stroke-dasharray",
    "stroke-linecap",
    "stroke-linejoin",
    "opacity",
    "font-family",
    "font-size",
    "font-weight",
    "font-style",
    "text-anchor",
    "dominant-baseline",
    "display",
    "visibility",
    "stop-color",
    "stop-opacity",
    "color",
}


def style(value: str) -> str:
    declarations = []
    for declaration in value.split(";"):
        key, separator, content = declaration.partition(":")
        if not separator or key.strip().lower() not in SAFE_STYLE:
            continue
        if re.search(r"url\s*\((?!\s*#[\w.-]+\s*\))|expression|@|\\", content, re.I):
            continue
        declarations.append(key.strip() + ":" + content.strip())
    return ";".join(declarations)


def sanitize_svg(data: bytes) -> bytes:
    try:
        root = SafeET.fromstring(data)
    except Exception as exc:
        raise DocumentError("invalid_svg", "This SVG is not valid safe XML.", 422) from exc
    if root.tag.split("}")[-1] != "svg":
        raise DocumentError("invalid_svg", "This file is not an SVG image.", 422)
    for parent in root.iter():
        for child in list(parent):
            tag = child.tag.split("}")[-1]
            if tag in FORBIDDEN:
                parent.remove(child)
            elif tag == "style":
                rules = []
                for selector, body in re.findall(r"([^{}]+)\{([^{}]+)\}", child.text or ""):
                    if re.fullmatch(r"[\w.#,\s>:+*-]+", selector.strip()):
                        cleaned = style(body)
                        if cleaned:
                            rules.append(selector.strip() + "{" + cleaned + "}")
                child.text = "\n".join(rules)
        for attribute, value in list(parent.attrib.items()):
            name = attribute.split("}")[-1].lower()
            if name.startswith("on") or name in {"src", "srcset"}:
                del parent.attrib[attribute]
            elif name == "href":
                if not value.startswith("#") and not re.fullmatch(
                    r"data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/=\s]+", value
                ):
                    del parent.attrib[attribute]
            elif name == "style":
                parent.attrib[attribute] = style(value)
            elif re.search(r"url\s*\(", value, re.I) and not re.fullmatch(
                r"url\(\s*#[\w.-]+\s*\)", value
            ):
                del parent.attrib[attribute]
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
