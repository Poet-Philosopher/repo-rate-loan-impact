"""Plotly chart builders. Pure functions that return ``go.Figure`` objects."""
from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from . import config as cfg
from .formatting import format_inr, format_inr_compact

# One accent marks the cost (interest); everything else is a neutral step.
ACCENT = "#1f4e9e"
INTEREST_COLOR = ACCENT
PRINCIPAL_COLOR = "#d4d4d8"
EMI_COLOR = "#3f3f46"
MARKER_CURRENT = "#ffffff"
MARKER_NEW = ACCENT
TEXT_PRIMARY = "#18181b"
TEXT_SECONDARY = "#52525b"
TEXT_MUTED = "#71717a"
GRID_COLOR = "rgba(24,24,27,0.07)"
FONT_SANS = "IBM Plex Sans, system-ui, sans-serif"
FONT_MONO = "IBM Plex Mono, ui-monospace, monospace"
CHART_HEIGHT = 380
PIE_HEIGHT = 340
TICK_COUNT = 5
NICE_STEPS = (1, 2, 2.5, 5, 10)
MARGINS = {"l": 8, "r": 24, "t": 48, "b": 8}
LEGEND_BELOW = {"orientation": "h", "yanchor": "top", "y": -0.2, "x": 0, "font": {"size": 12.5, "color": TEXT_SECONDARY}}


def _nice_ticks(max_value: float) -> tuple[list[float], list[str]]:
    """Axis ticks in lakh/crore units for a 0..max_value axis."""
    if max_value <= 0:
        return [], []
    raw_step = max_value / TICK_COUNT
    magnitude = 10 ** math.floor(math.log10(raw_step))
    step = next(m * magnitude for m in NICE_STEPS if m * magnitude >= raw_step)
    values: list[float] = []
    tick = 0.0
    while tick <= max_value + step and len(values) < 3 * TICK_COUNT:
        values.append(tick)
        tick += step
    return values, [format_inr_compact(v) for v in values]


def _title(text: str) -> dict:
    return {"text": text, "x": 0, "xanchor": "left", "font": {"size": 15, "color": TEXT_PRIMARY}}


def _style_axes(fig: go.Figure) -> None:
    """Quiet hairline grid, muted mono tick labels, no zero line."""
    tick_font = {"family": FONT_MONO, "size": 11.5, "color": TEXT_MUTED}
    title_font = {"family": FONT_SANS, "size": 12.5, "color": TEXT_SECONDARY}
    fig.update_xaxes(showgrid=False, zeroline=False, showline=True, linecolor=GRID_COLOR,
                     ticks="", tickfont=tick_font, title_font=title_font)
    fig.update_yaxes(gridcolor=GRID_COLOR, zeroline=False, showline=False, ticks="",
                     tickfont=tick_font, title_font=title_font)


def _base_layout(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title=_title(title),
        height=CHART_HEIGHT,
        margin=MARGINS,
        legend=LEGEND_BELOW,
        hovermode="x unified",
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"family": FONT_SANS, "color": TEXT_SECONDARY},
        hoverlabel={"bgcolor": "#ffffff", "bordercolor": "rgba(24,24,27,0.15)",
                    "font": {"family": FONT_SANS, "size": 12.5, "color": TEXT_PRIMARY}},
    )
    _style_axes(fig)
    return fig


def principal_interest_pie(principal: float, interest: float) -> go.Figure:
    """Ring chart of principal vs total interest, with the interest share in the middle."""
    share = interest / (principal + interest) * cfg.PERCENT if principal + interest else 0.0
    fig = go.Figure(
        go.Pie(
            labels=["Principal", "Interest"],
            values=[principal, interest],
            hole=0.72,
            marker={"colors": [PRINCIPAL_COLOR, INTEREST_COLOR], "line": {"color": "#ffffff", "width": 3}},
            textinfo="none",
            direction="clockwise",
            customdata=[format_inr(principal), format_inr(interest)],
            hovertemplate="%{label}: %{customdata}<br>%{percent}<extra></extra>",
            sort=False,
        )
    )
    fig.add_annotation(text=f"<span style='font-family:{FONT_MONO};font-size:30px;color:{TEXT_PRIMARY}'>{share:.0f}%</span>"
                            f"<br><span style='font-size:12.5px;color:{TEXT_MUTED}'>of total is interest</span>",
                       x=0.5, y=0.5, showarrow=False, align="center")
    fig.update_layout(
        title=_title("Principal vs interest"),
        height=PIE_HEIGHT,
        margin=MARGINS,
        legend=LEGEND_BELOW,
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"family": FONT_SANS, "color": TEXT_SECONDARY},
        hoverlabel={"bgcolor": "#ffffff", "bordercolor": "rgba(24,24,27,0.15)",
                    "font": {"family": FONT_SANS, "size": 12.5, "color": TEXT_PRIMARY}},
    )
    return fig


def sensitivity_chart(
    curve: pd.DataFrame, current: dict[str, float], new: dict[str, float]
) -> go.Figure:
    """Total interest (left axis) and EMI (right axis) vs repo rate."""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=curve["Repo Rate"],
            y=curve["Total Interest"],
            name="Total interest",
            mode="lines",
            line={"color": INTEREST_COLOR, "width": 2.5, "shape": "spline", "smoothing": 0.6},
            customdata=[format_inr(v) for v in curve["Total Interest"]],
            hovertemplate="Total interest: %{customdata}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=curve["Repo Rate"],
            y=curve["EMI"],
            name="EMI",
            mode="lines",
            line={"color": EMI_COLOR, "width": 2, "dash": "dot", "shape": "spline", "smoothing": 0.6},
            customdata=[format_inr(v) for v in curve["EMI"]],
            hovertemplate="EMI: %{customdata}<extra></extra>",
        ),
        secondary_y=True,
    )
    for label, point, color, symbol in (
        ("Current repo", current, MARKER_CURRENT, "circle"),
        ("New repo", new, MARKER_NEW, "circle"),
    ):
        for axis_is_secondary, key in ((False, "Total Interest"), (True, "EMI")):
            fig.add_trace(
                go.Scatter(
                    x=[point["Repo Rate"]],
                    y=[point[key]],
                    mode="markers",
                    name=f"{label} ({point['Repo Rate']:.2f}%)",
                    showlegend=not axis_is_secondary,
                    legendgroup=label,
                    marker={"size": 12, "color": color, "symbol": symbol,
                            "line": {"width": 2, "color": TEXT_PRIMARY if color == MARKER_CURRENT else "#ffffff"}},
                    customdata=[format_inr(point[key])],
                    hovertemplate=f"{label}: %{{customdata}}<extra></extra>",
                ),
                secondary_y=axis_is_secondary,
            )
    _base_layout(fig, "Sensitivity: repo rate vs your loan cost")
    fig.update_xaxes(title_text="Repo rate (%)", ticksuffix="%")
    left_vals, left_text = _nice_ticks(float(curve["Total Interest"].max()))
    right_vals, right_text = _nice_ticks(float(curve["EMI"].max()))
    fig.update_yaxes(title_text="Total interest", tickvals=left_vals, ticktext=left_text,
                     secondary_y=False, rangemode="tozero")
    fig.update_yaxes(title_text="EMI", tickvals=right_vals, ticktext=right_text,
                     secondary_y=True, rangemode="tozero", showgrid=False)
    return fig


def yearly_stacked_bar(yearly: pd.DataFrame) -> go.Figure:
    """Stacked bars of principal and interest paid in each year."""
    fig = go.Figure()
    for column, color in (("Principal Paid", PRINCIPAL_COLOR), ("Interest Paid", INTEREST_COLOR)):
        fig.add_trace(
            go.Bar(
                x=yearly["Year"],
                y=yearly[column],
                name=column.replace(" Paid", ""),
                marker_color=color,
                customdata=[format_inr(v) for v in yearly[column]],
                hovertemplate=f"{column}: %{{customdata}}<extra></extra>",
            )
        )
    _base_layout(fig, "Principal vs interest paid each year")
    fig.update_layout(barmode="stack", bargap=0.28)
    vals, text = _nice_ticks(float(yearly["Total Paid"].max()))
    fig.update_yaxes(tickvals=vals, ticktext=text, title_text="Paid in year")
    fig.update_xaxes(title_text="Year", dtick=1 if len(yearly) <= 15 else None)
    return fig


def balance_line(monthly: pd.DataFrame, principal: float) -> go.Figure:
    """Outstanding balance over time (x axis in years)."""
    years = [0.0] + [m / cfg.MONTHS_PER_YEAR for m in monthly["Month"]]
    balance = [principal] + list(monthly["Closing Balance"])
    fig = go.Figure(
        go.Scatter(
            x=years,
            y=balance,
            mode="lines",
            fill="tozeroy",
            fillcolor="rgba(31,78,158,0.07)",
            line={"color": ACCENT, "width": 2.5},
            name="Outstanding balance",
            customdata=[format_inr(v) for v in balance],
            hovertemplate="Year %{x:.1f}: %{customdata}<extra></extra>",
        )
    )
    _base_layout(fig, "Outstanding balance over time")
    vals, text = _nice_ticks(principal)
    fig.update_yaxes(tickvals=vals, ticktext=text, title_text="Balance", rangemode="tozero")
    fig.update_xaxes(title_text="Years")
    return fig
