"""Indian number formatting helpers (lakh / crore grouping, rupee symbol)."""
from __future__ import annotations

import math

from . import config as cfg

RUPEE = "₹"
GROUP_SIZE_FIRST = 3
GROUP_SIZE_REST = 2


def format_indian_number(value: float, decimals: int = 0) -> str:
    """Format ``value`` with Indian digit grouping, e.g. 2000000 -> '20,00,000'."""
    rounded = round(abs(value), decimals)
    text = f"{rounded:.{decimals}f}"
    integer, _, fraction = text.partition(".")
    if len(integer) > GROUP_SIZE_FIRST:
        head, tail = integer[:-GROUP_SIZE_FIRST], integer[-GROUP_SIZE_FIRST:]
        groups: list[str] = []
        while len(head) > GROUP_SIZE_REST:
            groups.insert(0, head[-GROUP_SIZE_REST:])
            head = head[:-GROUP_SIZE_REST]
        if head:
            groups.insert(0, head)
        integer = ",".join(groups + [tail])
    sign = "-" if value < 0 and rounded != 0 else ""
    return f"{sign}{integer}" + (f".{fraction}" if decimals else "")


def format_inr(value: float, decimals: int = 0) -> str:
    """Format an amount like '₹20,00,000' ('—' for missing values)."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    number = format_indian_number(value, decimals)
    if number.startswith("-"):
        return f"-{RUPEE}{number[1:]}"
    return f"{RUPEE}{number}"


def _trim(number: float, decimals: int = 2) -> str:
    return f"{number:.{decimals}f}".rstrip("0").rstrip(".")


def format_inr_words(value: float) -> str:
    """Return '20 Lakh' / '1.5 Crore' style text ('' below one lakh)."""
    magnitude = abs(value)
    if magnitude >= cfg.INR_PER_CRORE:
        return f"{_trim(value / cfg.INR_PER_CRORE)} Crore"
    if magnitude >= cfg.INR_PER_LAKH:
        return f"{_trim(value / cfg.INR_PER_LAKH)} Lakh"
    return ""


def format_inr_compact(value: float) -> str:
    """Short axis label such as '₹5 L' or '₹1.5 Cr'."""
    magnitude = abs(value)
    if magnitude >= cfg.INR_PER_CRORE:
        return f"{RUPEE}{_trim(value / cfg.INR_PER_CRORE)} Cr"
    if magnitude >= cfg.INR_PER_LAKH:
        return f"{RUPEE}{_trim(value / cfg.INR_PER_LAKH)} L"
    return f"{RUPEE}{format_indian_number(value)}"


def format_percent(value: float, decimals: int = 2) -> str:
    """Format a percentage value, e.g. 8.5 -> '8.50%'."""
    return f"{value:.{decimals}f}%"


def format_duration(total_months: int) -> str:
    """Format a month count as '20 years 3 months'."""
    years, months = divmod(int(total_months), cfg.MONTHS_PER_YEAR)
    parts = []
    if years:
        parts.append(f"{years} year{'s' if years != 1 else ''}")
    if months or not parts:
        parts.append(f"{months} month{'s' if months != 1 else ''}")
    return " ".join(parts)
