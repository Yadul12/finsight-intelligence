"""Page 5: Savings & Budget Analysis — Overrun Attribution & Declining Savings Watchlist."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.components.charts import (
    FINTECH_COLORS,
    SEGMENT_COLOR_MAP,
    apply_fintech_layout,
    fmt_currency_compact,
)
from app.components.data_loader import get_active_bundle, render_filter_summary_caption
from app.components.downloads import render_csv_download
from src.analytics.cohorts import detect_declining_savings_customers

render_filter_summary_caption()

bundle = get_active_bundle()
cms = bundle["cms"]

if cms.empty:
    st.warning("No customer-month budget records match the selected filters.", title="Empty filter slice")
    st.stop()

budgeted = cms[cms["total_budget_limit"].notna() & (cms["total_budget_limit"] > 0)].copy()
declining = detect_declining_savings_customers(cms)

over_budget_rate = float((budgeted["budget_utilisation_pct"] > 100.0).mean() * 100.0) if not budgeted.empty else 0.0
target_hit_rate = float((budgeted["net_savings"] >= budgeted["savings_target_amount"]).mean() * 100.0) if not budgeted.empty else 0.0
declining_n = int(declining["is_declining_gt_5pp"].sum()) if not declining.empty else 0
declining_pct = (declining_n / len(declining) * 100.0) if not declining.empty else 0.0
total_overrun_usd = float(np.maximum(budgeted["total_spend"] - budgeted["total_budget_limit"], 0.0).sum()) if not budgeted.empty else 0.0

kcols = st.columns(4)
kcols[0].metric("Over-budget month rate", f"{over_budget_rate:.1f}%", "Months > 100% utilisation", delta_color="off", border=True)
kcols[1].metric("Savings target hit rate", f"{target_hit_rate:.1f}%", "Months meeting savings goal", delta_color="off", border=True)
kcols[2].metric("Declining savers (<= -5 pp)", f"{declining_n:,}", f"{declining_pct:.1f}% of multi-month users", delta_color="off", border=True)
kcols[3].metric("Cumulative budget overruns", fmt_currency_compact(total_overrun_usd), "Excess spend above limits", delta_color="off", border=True)

# Row 1: Essential vs Discretionary Budget Utilisation by Segment | H1 vs H2 Savings Erosion
c1, c2 = st.columns(2)

with c1:
    with st.container(border=True):
        st.markdown("**Essential vs. discretionary budget utilisation by segment**")
        b_attr = (
            budgeted.groupby("segment_name", as_index=False)
            .agg(
                ess_spend=("essential_spend", "sum"),
                ess_lim=("essential_budget_limit", "sum"),
                disc_spend=("discretionary_spend", "sum"),
                disc_lim=("discretionary_budget_limit", "sum"),
            )
        )
        b_attr["Essential Util %"] = np.where(b_attr["ess_lim"] > 0, b_attr["ess_spend"] / b_attr["ess_lim"] * 100.0, 0.0)
        b_attr["Discretionary Util %"] = np.where(b_attr["disc_lim"] > 0, b_attr["disc_spend"] / b_attr["disc_lim"] * 100.0, 0.0)
        b_long = b_attr.melt(
            id_vars="segment_name",
            value_vars=["Essential Util %", "Discretionary Util %"],
            var_name="Budget Bucket",
            value_name="Utilisation %",
        )
        fig_bu = px.bar(
            b_long,
            x="segment_name",
            y="Utilisation %",
            color="Budget Bucket",
            barmode="group",
            color_discrete_map={"Essential Util %": FINTECH_COLORS["primary"], "Discretionary Util %": FINTECH_COLORS["amber"]},
            text=b_long["Utilisation %"].apply(lambda v: f"{v:.0f}%"),
        )
        fig_bu.add_hline(y=100, line_dash="dash", line_color=FINTECH_COLORS["rose"], annotation_text="100% Budget Ceiling", annotation_position="top right")
        fig_bu.update_traces(textposition="outside", cliponaxis=False)
        apply_fintech_layout(fig_bu, height=370, x_title=None, y_title="Weighted Budget Utilisation (%)")
        fig_bu.update_yaxes(range=[0, max(145.0, float(b_long["Utilisation %"].max()) * 1.18)])
        fig_bu.update_xaxes(tickangle=-18)
        st.plotly_chart(
            fig_bu,
            width="stretch",
            alt="Cash-Flow Stretched breach essential budgets at 126% while staying under discretionary budgets; Young Urban Spenders breach both.",
        )

with c2:
    with st.container(border=True):
        st.markdown("**H1 vs. H2 2025 savings rate shift (Erosion diagnostic)**")
        half = cms.copy()
        half["period"] = np.where(half["summary_month"].dt.month <= 6, "H1 (Jan-Jun)", "H2 (Jul-Dec)")
        h_agg = (
            half.groupby(["segment_name", "period"], as_index=False)
            .agg(inc=("total_net_income", "sum"), spd=("total_spend", "sum"))
        )
        h_agg["savings_rate_pct"] = np.where(h_agg["inc"] > 0, (h_agg["inc"] - h_agg["spd"]) / h_agg["inc"] * 100.0, 0.0)
        fig_h = px.bar(
            h_agg,
            x="segment_name",
            y="savings_rate_pct",
            color="period",
            barmode="group",
            color_discrete_map={"H1 (Jan-Jun)": FINTECH_COLORS["teal"], "H2 (Jul-Dec)": FINTECH_COLORS["rose"]},
            text=h_agg["savings_rate_pct"].apply(lambda v: f"{v:.1f}%"),
        )
        fig_h.add_hline(y=0, line_color=FINTECH_COLORS["navy"], line_width=1)
        fig_h.update_traces(textposition="outside", cliponaxis=False)
        apply_fintech_layout(fig_h, height=370, x_title=None, y_title="Savings Rate (%)")
        fig_h.update_xaxes(tickangle=-18)
        st.plotly_chart(
            fig_h,
            width="stretch",
            alt="Grouped bar chart showing H2 savings rate dropping sharply across all segments, pushing Young Urban Spenders and Cash-Flow Stretched negative.",
        )

# Row 2: Monthly Savings vs Target Attainment + Declining Savers Erosion Distribution
c3, c4 = st.columns([1.2, 1.0])

with c3:
    with st.container(border=True):
        st.markdown("**Monthly actual savings vs. customer savings target ($M)**")
        m_tgt = (
            budgeted.groupby("summary_month", as_index=False)
            .agg(actual_savings=("net_savings", "sum"), savings_target=("savings_target_amount", "sum"))
            .sort_values("summary_month")
        )
        m_tgt["month_lbl"] = m_tgt["summary_month"].dt.strftime("%b %Y")
        fig_tgt = go.Figure()
        fig_tgt.add_trace(
            go.Bar(x=m_tgt["month_lbl"], y=m_tgt["savings_target"] / 1e6, name="Savings Target ($M)", marker_color="rgba(148,163,184,0.55)")
        )
        fig_tgt.add_trace(
            go.Bar(x=m_tgt["month_lbl"], y=m_tgt["actual_savings"] / 1e6, name="Actual Net Savings ($M)", marker_color=FINTECH_COLORS["emerald"])
        )
        fig_tgt.update_layout(barmode="group")
        apply_fintech_layout(fig_tgt, height=350, y_title="USD ($ Millions)")
        st.plotly_chart(
            fig_tgt,
            width="stretch",
            alt="Monthly actual net savings surpassing targets in H1 before falling below targets during Q4 holiday months.",
        )

with c4:
    with st.container(border=True):
        st.markdown("**Distribution of customer savings-rate drift (Recent 3M vs. Baseline)**")
        if not declining.empty:
            fig_hist = px.histogram(
                declining,
                x="sr_shift_pp",
                color="erosion_severity",
                nbins=40,
                color_discrete_map={
                    "Severe Erosion (<= -10 pp)": FINTECH_COLORS["rose"],
                    "Moderate Erosion (-10 to -5 pp)": FINTECH_COLORS["amber"],
                    "Stable": FINTECH_COLORS["primary"],
                    "Improving (+5 pp)": FINTECH_COLORS["emerald"],
                },
            )
            fig_hist.add_vline(x=-5.0, line_dash="dash", line_color=FINTECH_COLORS["rose"], annotation_text="-5 pp Cutoff", annotation_position="top left")
            apply_fintech_layout(fig_hist, height=350, x_title="Recent 3M Savings Rate Minus Overall Baseline (pp)", y_title="Customers")
            st.plotly_chart(
                fig_hist,
                width="stretch",
                alt="Histogram showing left-skewed tail of customers with severe and moderate declining savings rates.",
            )
        else:
            st.info("Broaden the date window to >= 4 months to compute rolling 3-month savings velocity.")

# Actionable Declining Savings Rate Customer Watchlist
with st.container(border=True):
    hl, hr = st.columns([3, 1], vertical_alignment="center")
    hl.markdown("**Declining savings rate early-warning watchlist (Multi-month active customers <= -5 pp drift)**")
    if not declining.empty:
        watchlist = declining[declining["is_declining_gt_5pp"]].copy()
        with hr:
            render_csv_download(
                watchlist.round(2),
                "Download watchlist CSV",
                "finsight_declining_savings_watchlist.csv",
                key="sb_dl_watch",
                width="stretch",
            )
        st.dataframe(
            watchlist.head(150)[
                ["customer_id", "segment_name", "active_months", "overall_avg_sr", "latest_rolling_3m_sr", "sr_shift_pp", "avg_budget_util", "consec_drop_events", "erosion_severity"]
            ],
            hide_index=True,
            width="stretch",
            alt="Early-warning watchlist of customers whose rolling 3-month savings rate fell by 5 or more percentage points below baseline.",
            column_config={
                "customer_id": st.column_config.TextColumn("Customer ID"),
                "segment_name": st.column_config.TextColumn("Segment"),
                "active_months": st.column_config.NumberColumn("Active mos", format="%d"),
                "overall_avg_sr": st.column_config.NumberColumn("Baseline SR", format="%.1f%%"),
                "latest_rolling_3m_sr": st.column_config.NumberColumn("Recent 3M SR", format="%.1f%%"),
                "sr_shift_pp": st.column_config.NumberColumn("Drift (pp)", format="%+.1f pp"),
                "avg_budget_util": st.column_config.NumberColumn("Avg budget util", format="%.1f%%"),
                "consec_drop_events": st.column_config.NumberColumn("Consec. drops", format="%d"),
                "erosion_severity": st.column_config.TextColumn("Severity"),
            },
        )
    else:
        st.info("At least 4 months of date scope are required to populate the rolling declining-savings watchlist.")
