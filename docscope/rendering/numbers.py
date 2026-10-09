"""Display common saved spreadsheet number formats without evaluating formulas."""

import re
from datetime import date, datetime, time
from decimal import Decimal


def formatted(value, pattern: str) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (datetime, date, time)):
        if isinstance(value, datetime):
            return (
                value.isoformat(sep=" ", timespec="seconds")
                if value.time() != time()
                else value.date().isoformat()
            )
        return value.isoformat()
    if not isinstance(value, (int, float, Decimal)):
        return str(value)
    if pattern in {"General", "@", ""}:
        return str(value)
    sections = pattern.split(";")
    section = (
        sections[1]
        if value < 0 and len(sections) > 1
        else sections[2] if value == 0 and len(sections) > 2 else sections[0]
    )
    section = re.sub(
        r"\[(?:Red|Blue|Green|Black|White|Yellow|Color\d+|[<>=][^\]]+)\]", "", section, flags=re.I
    )
    number = abs(value) if value < 0 and len(sections) > 1 else value
    decimals = re.search(r"\.([0#]+)", section)
    precision = len(decimals[1]) if decimals else 0
    if "%" in section:
        number *= 100
    if re.search(r"[Ee][+-]0", section):
        rendered = f"{number:.{precision}E}"
    elif "/" in section and "#" in section:
        from fractions import Fraction

        rendered = str(Fraction(float(number)).limit_denominator(100))
    elif re.search(r"[0#]", section):
        rendered = format(number, ("," if "," in section else "") + f".{precision}f")
    else:
        return str(value)
    if "%" in section:
        rendered += "%"
    currency = re.search(r"[$€£¥₹]", section)
    if currency:
        rendered = currency[0] + rendered
    if value < 0 and "(" in section and ")" in section:
        rendered = "(" + rendered + ")"
    literals = re.findall(r'"([^\"]*)"', section)
    if literals:
        first = section.find('"')
        digit = min([i for i, c in enumerate(section) if c in "0#"] or [len(section)])
        rendered = (
            ("".join(literals) + rendered) if first < digit else (rendered + "".join(literals))
        )
    return rendered
