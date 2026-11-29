"""Presentation layer: the React Bits component, theme CSS and HTML tables.

The calculator in ``core/`` never imports this module. ``app.py`` builds plain
data (``Card`` objects, tables) and this module decides how it is drawn.
"""
from __future__ import annotations

import html
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from core import config as cfg
from core.formatting import format_inr, format_percent

_HERE = Path(__file__).resolve().parent
_DIST = _HERE / "bits" / "dist"
_THEME_CSS = _HERE / "theme.css"

_FONTS = (
    "@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500"
    "&family=IBM+Plex+Sans:wght@400;500&display=swap');"
)

# The built React bundle is committed, so Community Cloud needs no Node step.
_component = (
    components.declare_component("repo_rate_bits", path=str(_DIST))
    if (_DIST / "index.html").exists()
    else None
)


# --------------------------------------------------------------------------- #
# Data shapes
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Delta:
    """A change versus the previous scenario. ``tone`` is good, bad or neutral."""

    text: str
    tone: str = "neutral"
    direction: str = "none"  # up, down or none


@dataclass(frozen=True)
class Card:
    """One metric card. Numeric cards count up; text cards render as given."""

    label: str
    text: str
    value: float | None = None
    prefix: str = ""
    suffix: str = ""
    decimals: int = 0
    indian: bool = False
    sub: str = ""
    delta: Delta | None = None
    featured: bool = False

    def props(self) -> dict[str, Any]:
        data = asdict(self)
        if self.delta:
            data["delta"] = {"text": self.delta.text, "tone": self.delta.tone, "dir": self.delta.direction}
        return data


def inr_card(label: str, amount: float, **kwargs: Any) -> Card:
    """Rupee amount, shown with lakh/crore grouping."""
    whole = int(round(amount))
    return Card(label, format_inr(amount), value=whole, prefix="₹", indian=True, **kwargs)


def percent_card(label: str, rate: float, **kwargs: Any) -> Card:
    """Percentage with two decimals."""
    return Card(label, format_percent(rate), value=round(rate, 2), suffix="%", decimals=2, **kwargs)


def text_card(label: str, text: str, **kwargs: Any) -> Card:
    """A value that is words, not a number (for example a duration)."""
    return Card(label, text, **kwargs)


# --------------------------------------------------------------------------- #
# Theme
# --------------------------------------------------------------------------- #
def inject_theme() -> None:
    """Load fonts and the app stylesheet."""
    css = _THEME_CSS.read_text(encoding="utf-8")
    # One line, no comments: Markdown would otherwise split the block at blank lines.
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css).strip()
    st.markdown(f"<style>{_FONTS} {css}</style>", unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# React Bits components
# --------------------------------------------------------------------------- #
def render_header(headline: str, tagline: str, meta: str, links: list[tuple[str, str]]) -> None:
    """Top bar plus animated headline (BlurText)."""
    if _component is None:
        st.markdown(f"## {headline}")
        st.markdown(tagline)
        return
    _component(
        kind="header",
        brand=cfg.APP_TITLE,
        headline=headline,
        tagline=tagline,
        meta=meta,
        links=[{"label": label, "href": href} for label, href in links],
        key="header",
        default=None,
    )


def render_cards(cards: list[Card], key: str) -> None:
    """Metric cards: CountUp figures on SpotlightCard surfaces."""
    if _component is None:
        cells = "".join(_fallback_card(card) for card in cards)
        st.markdown(f'<div class="fb-cards">{cells}</div>', unsafe_allow_html=True)
        return
    _component(kind="cards", items=[card.props() for card in cards], key=key, default=None)


def _fallback_card(card: Card) -> str:
    delta = (
        f'<div class="fb-delta {card.delta.tone}">{html.escape(card.delta.text)}</div>' if card.delta else ""
    )
    sub = f'<div class="fb-sub">{html.escape(card.sub)}</div>' if card.sub else ""
    return (
        f'<div class="fb-card"><div class="fb-label">{html.escape(card.label)}</div>'
        f'<div class="fb-value">{html.escape(card.text)}</div>{sub}{delta}</div>'
    )


# --------------------------------------------------------------------------- #
# HTML tables
# --------------------------------------------------------------------------- #
def ledger_html(title: str, rows: list[tuple[str, str]], total: tuple[str, str], note: str = "") -> str:
    """Passbook-style list: label, dotted leader, figure."""
    body = "".join(
        f'<div class="row"><span>{html.escape(label)}</span><i></i><b>{html.escape(value)}</b></div>'
        for label, value in rows
    )
    foot = f'<p class="note">{html.escape(note)}</p>' if note else ""
    return (
        f'<div class="ledger"><h4>{html.escape(title)}</h4>{body}'
        f'<div class="row total"><span>{html.escape(total[0])}</span><i></i>'
        f"<b>{html.escape(total[1])}</b></div>{foot}</div>"
    )


def comparison_html(frame: pd.DataFrame, picked: str) -> str:
    """Bank comparison table. The first row is the lowest total interest."""
    heads = ["Bank", "Interest rate", "EMI", "Total interest", "Total payable", "Processing fee", ""]
    head = "".join(f"<th{' class=\"l\"' if i in (0, 6) else ''}>{h}</th>" for i, h in enumerate(heads))
    rows = []
    for i, row in frame.reset_index(drop=True).iterrows():
        notes = []
        if i == 0:
            notes.append('<span class="best">Lowest interest</span>')
        if row["Bank"] == picked:
            notes.append('<span class="pick">Your pick</span>')
        rows.append(
            f'<tr class="{"top" if i == 0 else ""}">'
            f'<td class="l name">{html.escape(str(row["Bank"]))}</td>'
            f'<td>{format_percent(row["Interest Rate"])}</td>'
            f'<td>{format_inr(row["EMI"])}</td>'
            f'<td>{format_inr(row["Total Interest"])}</td>'
            f'<td>{format_inr(row["Total Payable"])}</td>'
            f'<td>{format_inr(row["Processing Fee"])}</td>'
            f'<td class="l">{" ".join(notes)}</td></tr>'
        )
    return f'<div class="cmp-wrap"><table class="cmp"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
