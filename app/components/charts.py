"""Consistent Plotly Fintech Chart Styling & Formatting Helpers."""

from __future__ import annotations

import plotly.graph_objects as go

FINTECH_COLORS = {
    "navy": "#0F172A",
    "primary": "#0B5ED7",
    "teal": "#0D9488",
    "emerald": "#059669",
    "amber": "#F59E0B",
    "rose": "#DC2626",
    "indigo": "#6366F1",
    "sky": "#0284C7",
    "muted": "#64748B",
}

SEGMENT_COLOR_MAP = {
    "Affluent Wealth Builders": "#6366F1",
    "Disciplined Professionals": "#0B5ED7",
    "Budget-Conscious Families": "#0D9488",
    "Young Urban Spenders": "#F59E0B",
    "Cash-Flow Stretched": "#DC2626",
}

CATEGORY_GROUP_COLOR_MAP = {
    "Essential": "#0B5ED7",
    "Discretionary": "#D97706",
    "Financial Investment": "#059669",
}


def apply_fintech_layout(
    fig: go.Figure,
    *,
    height: int = 380,
    x_title: str | None = None,
    y_title: str | None = None,
    legend_horizontal: bool = True,
    hovermode: str = "x unified",
) -> go.Figure:
    """Apply clean, executive fintech typography, spacing, and subtle gridlines to Plotly figures."""
    legend_cfg = (
        dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title_text="")
        if legend_horizontal
        else dict(title_text="")
    )
    fig.update_layout(
        height=height,
        margin=dict(l=12, r=36, t=36, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=12),
        hovermode=hovermode,
        legend=legend_cfg,
        xaxis=dict(
            title=x_title,
            showgrid=False,
            linecolor="rgba(148,163,184,0.35)",
            zeroline=False,
        ),
        yaxis=dict(
            title=y_title,
            gridcolor="rgba(148,163,184,0.22)",
            zerolinecolor="rgba(148,163,184,0.45)",
        ),
    )
    return fig


def fmt_currency_compact(val: float) -> str:
    """Format large currency figures cleanly ($241.40M, $45.86M, $1,097)."""
    abs_v = abs(val)
    sign = "-" if val < 0 else ""
    if abs_v >= 1_000_000:
        return f"{sign}${abs_v / 1_000_000:,.2f}M"
    if abs_v >= 10_000:
        return f"{sign}${abs_v / 1_000:,.1f}K"
    return f"{sign}${abs_v:,.2f}"
