"""Page 1: Executive Overview — Portfolio Cash Flow, Certified KPIs & Segment Summary."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from app.components.charts import (
    CATEGORY_GROUP_COLOR_MAP,
    FINTECH_COLORS,
    SEGMENT_COLOR_MAP,
    apply_fintech_layout,
    fmt_currency_compact,
)
from app.components.data_loader import get_active_bundle, render_filter_summary_caption
from app.components.downloads import render_csv_download

render_filter_summary_caption()

bundle = get_active_bundle()
kpis = bundle["kpis"]
monthly = bundle["monthly"]
cms = bundle["cms"]
txns = bundle["filtered"]["transactions"]

if txns.empty or monthly.empty:
    st.warning("No transactions match the current sidebar filters. Reset or broaden filters to view analytics.", title="Empty filter slice")
    st.stop()

# Certified Executive KPI Strip (2 clean rows of 5 equal-width bordered metric cards with sparklines)
spark_inc = monthly["total_income"].round(0).tolist()
spark_exp = monthly["total_expenditure"].round(0).tolist()
spark_sav = monthly["net_savings"].round(0).tolist()
spark_sr = monthly["savings_rate_pct"].round(1).tolist()
spark_mac = monthly["active_customers"].astype(int).tolist()

r1 = st.columns(5)
r1[0].metric(
    "Total net income :green[:material/verified:]",
    fmt_currency_compact(kpis["total_income"]),
    f"{kpis['unique_active_customers']:,} active custs",
    delta_color="off",
    border=True,
    height="stretch",
    chart_data=spark_inc,
    chart_type="area",
    help="Sum of net_amount across filtered income_records. Reconciled to sql/03_kpi_validation.sql.",
)
r1[1].metric(
    "Total expenditure :green[:material/verified:]",
    fmt_currency_compact(kpis["total_expenditure"]),
    f"{kpis['total_transactions']:,} txns",
    delta_color="off",
    border=True,
    height="stretch",
    chart_data=spark_exp,
    chart_type="area",
    help="Sum of cleaned transaction amounts (includes validated high-value legitimate transactions).",
)
r1[2].metric(
    "Total net savings :green[:material/verified:]",
    fmt_currency_compact(kpis["total_savings"]),
    f"{kpis['savings_rate_pct']:.2f}% rate",
    delta_color="normal" if kpis["total_savings"] >= 0 else "inverse",
    border=True,
    height="stretch",
    chart_data=spark_sav,
    chart_type="bar",
    help="Total Net Income minus Total Expenditure across the selected scope.",
)
r1[3].metric(
    "Avg transaction value",
    f"${kpis['avg_transaction_value']:,.2f}",
    f"{kpis['avg_monthly_spending_growth_pct']:+.2f}% avg MoM",
    delta_color="off",
    border=True,
    height="stretch",
    chart_data=monthly["avg_txn_value"].round(0).tolist(),
    chart_type="line",
    help="Mean transaction ticket size and average month-over-month spending growth across filtered months.",
)
r1[4].metric(
    "Avg budget utilisation",
    f"{kpis['avg_budget_utilisation_pct']:.2f}%",
    f"Weighted {kpis['weighted_budget_utilisation_pct']:.2f}%",
    delta_color="inverse" if kpis["avg_budget_utilisation_pct"] > 100 else "normal",
    border=True,
    height="stretch",
    help="Mean customer-month expenditure divided by monthly total_budget_limit (>100% indicates budget overrun).",
)

# Secondary engagement ribbon
r2 = st.columns(4)
r2[0].metric(
    "Avg monthly active users",
    f"{kpis['avg_monthly_active_customers']:,.1f}",
    f"Latest month: {kpis['latest_monthly_active_customers']:,}",
    delta_color="off",
    border=True,
    height="stretch",
    chart_data=spark_mac,
    chart_type="line",
)
r2[1].metric(
    "M1 cohort retention",
    f"{kpis['m1_customer_retention_pct']:.2f}%",
    "2025 acquisition cohorts",
    delta_color="off",
    border=True,
    height="stretch",
    help="Share of Jan-Nov 2025 acquired customers transacting again in lifecycle Month 1.",
)
r2[2].metric(
    "Portfolio savings rate",
    f"{kpis['savings_rate_pct']:.2f}%",
    f"{kpis['savings_rate_pct'] - 18.0:+.2f} pp vs 18% target",
    delta_color="normal" if kpis["savings_rate_pct"] >= 18.0 else "inverse",
    border=True,
    height="stretch",
    chart_data=spark_sr,
    chart_type="line",
)
hv_count = int(txns["is_high_value_legit"].sum())
hv_share = (txns.loc[txns["is_high_value_legit"], "amount"].sum() / kpis["total_expenditure"] * 100.0) if kpis["total_expenditure"] > 0 else 0.0
r2[3].metric(
    "Retained high-value txns",
    f"{hv_count:,}",
    f"{hv_share:.1f}% of spend preserved",
    delta_color="off",
    border=True,
    height="stretch",
    help="Validated large legitimate transactions retained after quarantining system errors.",
)

# Row 1 Charts: Monthly Income vs Spend + Savings Rate | Top Categories
c1, c2 = st.columns([1.45, 1.0])

with c1:
    with st.container(border=True):
        hdr_l, hdr_r = st.columns([1.7, 1.0], vertical_alignment="center")
        hdr_l.markdown("**Monthly cash flow & savings rate trajectory**")
        view_mode = hdr_r.segmented_control(
            "Cash flow display mode",
            options=["Monthly", "YTD"],
            default="Monthly",
            key="exec_cf_mode",
            label_visibility="collapsed",
        )
        if view_mode == "YTD":
            fig_cf = go.Figure()
            fig_cf.add_trace(
                go.Scatter(
                    x=monthly["month_label"],
                    y=monthly["ytd_income"] / 1e6,
                    name="YTD Net Income ($M)",
                    mode="lines+markers",
                    line=dict(color=FINTECH_COLORS["emerald"], width=2.5),
                )
            )
            fig_cf.add_trace(
                go.Scatter(
                    x=monthly["month_label"],
                    y=monthly["ytd_spend"] / 1e6,
                    name="YTD Expenditure ($M)",
                    mode="lines+markers",
                    line=dict(color=FINTECH_COLORS["primary"], width=2.5),
                )
            )
            fig_cf.add_trace(
                go.Scatter(
                    x=monthly["month_label"],
                    y=monthly["ytd_savings"] / 1e6,
                    name="YTD Net Savings ($M)",
                    mode="lines+markers",
                    fill="tozeroy",
                    fillcolor="rgba(13,148,136,0.12)",
                    line=dict(color=FINTECH_COLORS["teal"], width=2.5, dash="dot"),
                )
            )
            apply_fintech_layout(fig_cf, height=370, y_title="Cumulative USD ($M)")
            alt_cf = "Cumulative year-to-date income, expenditure, and net savings rising steadily across 2025."
        else:
            fig_cf = make_subplots(specs=[[{"secondary_y": True}]])
            fig_cf.add_trace(
                go.Bar(
                    x=monthly["month_label"],
                    y=monthly["total_income"] / 1e6,
                    name="Net Income ($M)",
                    marker_color=FINTECH_COLORS["emerald"],
                    opacity=0.88,
                ),
                secondary_y=False,
            )
            fig_cf.add_trace(
                go.Bar(
                    x=monthly["month_label"],
                    y=monthly["total_expenditure"] / 1e6,
                    name="Expenditure ($M)",
                    marker_color=FINTECH_COLORS["primary"],
                    opacity=0.88,
                ),
                secondary_y=False,
            )
            fig_cf.add_trace(
                go.Scatter(
                    x=monthly["month_label"],
                    y=monthly["savings_rate_pct"],
                    name="Savings Rate (%)",
                    mode="lines+markers",
                    line=dict(color=FINTECH_COLORS["amber"], width=2.8),
                    marker=dict(size=7, color=FINTECH_COLORS["amber"]),
                ),
                secondary_y=True,
            )
            fig_cf.update_layout(barmode="group")
            apply_fintech_layout(fig_cf, height=370, y_title="USD ($M)")
            fig_cf.update_yaxes(title_text="Savings Rate (%)", secondary_y=True, showgrid=False, ticksuffix="%")
            alt_cf = "Monthly income and expenditure growing through 2025 while portfolio savings rate compresses in Q4."

        st.plotly_chart(fig_cf, width="stretch", alt=alt_cf)

with c2:
    with st.container(border=True):
        st.markdown("**Expenditure by category & essentiality**")
        cat_agg = (
            txns.groupby(["category_name", "category_group"], as_index=False)
            .agg(total_spend=("amount", "sum"), txns=("transaction_id", "count"))
            .sort_values("total_spend", ascending=True)
        )
        cat_agg["pct_income"] = (cat_agg["total_spend"] / kpis["total_income"] * 100.0) if kpis["total_income"] > 0 else 0.0
        fig_cat = px.bar(
            cat_agg,
            x="total_spend",
            y="category_name",
            color="category_group",
            orientation="h",
            color_discrete_map=CATEGORY_GROUP_COLOR_MAP,
            text=cat_agg["total_spend"].apply(lambda v: f"${v/1e6:.1f}M" if v >= 1e6 else f"${v/1e3:.0f}K"),
            hover_data={"pct_income": ":.2f", "txns": ":,"},
        )
        fig_cat.update_traces(textposition="outside", cliponaxis=False)
        apply_fintech_layout(fig_cat, height=370, x_title="Total Expenditure ($)", y_title=None, hovermode="y unified")
        fig_cat.update_xaxes(range=[0, float(cat_agg["total_spend"].max()) * 1.24])
        st.plotly_chart(
            fig_cat,
            width="stretch",
            alt="Housing and Rent leads expenditure by a wide margin, followed by Groceries and Shopping.",
        )

# Segment Executive Scorecard Table + Export
with st.container(border=True):
    top_l, top_r = st.columns([3, 1], vertical_alignment="center")
    top_l.markdown("**Segment financial discipline scorecard**")
    seg_table = (
        cms.groupby("segment_name", as_index=False)
        .agg(
            active_customers=("customer_id", "nunique"),
            active_cust_months=("summary_month", "count"),
            total_income=("total_net_income", "sum"),
            total_spend=("total_spend", "sum"),
            net_savings=("net_savings", "sum"),
            avg_budget_util_pct=("budget_utilisation_pct", "mean"),
            over_budget_pct=("budget_utilisation_pct", lambda s: float((s > 100).mean() * 100.0)),
        )
    )
    seg_table["savings_rate_pct"] = np.where(seg_table["total_income"] > 0, seg_table["net_savings"] / seg_table["total_income"] * 100.0, 0.0)
    seg_table = seg_table.sort_values("savings_rate_pct", ascending=False).reset_index(drop=True)

    with top_r:
        render_csv_download(
            seg_table.round(2),
            "Download scorecard CSV",
            "finsight_segment_scorecard.csv",
            key="exec_dl_seg",
            width="stretch",
        )

    st.dataframe(
        seg_table,
        hide_index=True,
        width="stretch",
        alt="Segment financial scorecard comparing active users, income, spend, savings rate, and budget utilisation.",
        column_config={
            "segment_name": st.column_config.TextColumn("Customer segment"),
            "active_customers": st.column_config.NumberColumn("Active custs", format="%d"),
            "active_cust_months": st.column_config.NumberColumn("Cust-months", format="%d"),
            "total_income": st.column_config.NumberColumn("Net income", format="$%,.0f"),
            "total_spend": st.column_config.NumberColumn("Expenditure", format="$%,.0f"),
            "net_savings": st.column_config.NumberColumn("Net savings", format="$%,.0f"),
            "savings_rate_pct": st.column_config.NumberColumn("Savings rate", format="%.2f%%"),
            "avg_budget_util_pct": st.column_config.NumberColumn("Avg budget util", format="%.1f%%"),
            "over_budget_pct": st.column_config.ProgressColumn("Over-budget months", min_value=0, max_value=100, format="%.1f%%"),
        },
    )
