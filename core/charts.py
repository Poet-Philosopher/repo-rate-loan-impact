"""Plotly chart builders. Pure functions that return ``go.Figure`` objects."""
from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from . import config as cfg
from .formatting import format_inr, format_inr_compact

PRINCIPAL_COLOR = "#1f6feb"
INTEREST_COLOR = "#f78166"
MARKER_CURRENT = "#6e7781"
MARKER_NEW = "#8250df"
CHART_HEIGHT = 380
TICK_COUNT = 5
NICE_STEPS = (1, 2, 2.5, 5, 10)
MARGINS = {"l": 10, "r": 10, "t": 50, "b": 10}
LEGEND_BELOW = {"orientation": "h", "yanchor": "top", "y": -0.18, "x": 0}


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


def _base_layout(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title={"text": title, "x": 0, "font": {"size": 16}},
        height=CHART_HEIGHT,
        margin=MARGINS,
        legend=LEGEND_BELOW,
        hovermode="x unified",
        template="plotly_white",
    )
    return fig


def principal_interest_pie(principal: float, interest: float) -> go.Figure:
    """Donut chart of principal vs total interest."""
    fig = go.Figure(
        go.Pie(
            labels=["Principal", "Interest"],
            values=[principal, interest],
            hole=0.5,
            marker={"colors": [PRINCIPAL_COLOR, INTEREST_COLOR]},
            textinfo="percent",
            customdata=[format_inr(principal), format_inr(interest)],
            hovertemplate="%{label}: %{customdata}<br>%{percent}<extra></extra>",
            sort=False,
        )
    )
    fig.update_layout(
        title={"text": "Principal vs interest", "x": 0, "font": {"size": 16}},
        height=CHART_HEIGHT,
        margin=MARGINS,
        legend=LEGEND_BELOW,
        template="plotly_white",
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
            line={"color": INTEREST_COLOR, "width": 3},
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
            line={"color": PRINCIPAL_COLOR, "width": 3, "dash": "dash"},
            customdata=[format_inr(v) for v in curve["EMI"]],
            hovertemplate="EMI: %{customdata}<extra></extra>",
        ),
        secondary_y=True,
    )
    for label, point, color, symbol in (
        ("Current repo", current, MARKER_CURRENT, "circle"),
        ("New repo", new, MARKER_NEW, "diamond"),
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
                    marker={"size": 13, "color": color, "symbol": symbol,
                            "line": {"width": 2, "color": "white"}},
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
    fig.update_layout(barmode="stack")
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
            line={"color": PRINCIPAL_COLOR, "width": 3},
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
