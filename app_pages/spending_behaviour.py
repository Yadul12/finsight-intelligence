"""Page 3: Spending Behaviour — Category Pareto, Weekend Uplift, Payment Rails & Seasonality."""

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
    apply_fintech_layout,
)
from app.components.data_loader import get_active_bundle, render_filter_summary_caption
from app.components.downloads import render_csv_download

render_filter_summary_caption()

bundle = get_active_bundle()
txns = bundle["filtered"]["transactions"]
kpis = bundle["kpis"]

if txns.empty:
    st.warning("No transactions match the selected filters.", title="Empty filter slice")
    st.stop()

# Local toggle: include or exclude validated high-value outliers for sensitivity inspection (never silently dropped!)
outlier_view = st.segmented_control(
    "High-value legitimate transaction sensitivity view",
    options=["All clean transactions (Default)", "Standard transactions only", "Retained high-value outliers only"],
    default="All clean transactions (Default)",
    key="sb_outlier_toggle",
)
if outlier_view == "Standard transactions only":
    txns_view = txns[~txns["is_high_value_legit"]].copy()
elif outlier_view == "Retained high-value outliers only":
    txns_view = txns[txns["is_high_value_legit"]].copy()
else:
    txns_view = txns

if txns_view.empty:
    st.info("No transactions exist in this sensitivity slice under the current filters.")
    st.stop()

# Row 1: Category Pareto Curve | Weekend Concentration Index
c1, c2 = st.columns([1.2, 1.0])

with c1:
    with st.container(border=True):
        st.markdown("**Category spend Pareto concentration (80/20 analysis)**")
        pareto = (
            txns_view.groupby(["category_name", "category_group"], as_index=False)
            .agg(total_spend=("amount", "sum"), txn_count=("transaction_id", "count"), avg_ticket=("amount", "mean"))
            .sort_values("total_spend", ascending=False)
            .reset_index(drop=True)
        )
        pareto["spend_share_pct"] = pareto["total_spend"] / pareto["total_spend"].sum() * 100.0
        pareto["cum_share_pct"] = pareto["spend_share_pct"].cumsum()

        fig_par = make_subplots(specs=[[{"secondary_y": True}]])
        fig_par.add_trace(
            go.Bar(
                x=pareto["category_name"],
                y=pareto["total_spend"] / 1e6,
                name="Total Spend ($M)",
                marker_color=[CATEGORY_GROUP_COLOR_MAP.get(g, FINTECH_COLORS["primary"]) for g in pareto["category_group"]],
            ),
            secondary_y=False,
        )
        fig_par.add_trace(
            go.Scatter(
                x=pareto["category_name"],
                y=pareto["cum_share_pct"],
                name="Cumulative %",
                mode="lines+markers",
                line=dict(color=FINTECH_COLORS["amber"], width=2.6),
            ),
            secondary_y=True,
        )
        fig_par.add_hline(y=80, secondary_y=True, line_dash="dot", line_color=FINTECH_COLORS["rose"], annotation_text="80% Pareto Line")
        apply_fintech_layout(fig_par, height=380, y_title="Total Spend ($M)")
        fig_par.update_xaxes(tickangle=-30)
        fig_par.update_yaxes(title_text="Cumulative Share (%)", secondary_y=True, range=[0, 106], showgrid=False, ticksuffix="%")
        st.plotly_chart(
            fig_par,
            width="stretch",
            alt="Pareto chart showing Housing, Groceries, and Shopping dominating total expenditure, with top 6 categories exceeding 80%.",
        )

with c2:
    with st.container(border=True):
        st.markdown("**Weekend transaction concentration vs. 28.6% calendar baseline**")
        wknd = (
            txns_view.groupby(["category_name", "category_group"], as_index=False)
            .agg(total_txns=("transaction_id", "count"), wknd_txns=("is_weekend", "sum"))
        )
        wknd["weekend_share_pct"] = wknd["wknd_txns"] / wknd["total_txns"] * 100.0
        wknd = wknd.sort_values("weekend_share_pct", ascending=True)

        fig_wk = px.bar(
            wknd,
            x="weekend_share_pct",
            y="category_name",
            orientation="h",
            color="category_group",
            color_discrete_map=CATEGORY_GROUP_COLOR_MAP,
            text=wknd["weekend_share_pct"].apply(lambda v: f"{v:.1f}%"),
        )
        fig_wk.add_vline(x=28.57, line_dash="dash", line_color=FINTECH_COLORS["amber"], annotation_text="28.6% Baseline", annotation_position="top right")
        fig_wk.update_traces(textposition="outside", cliponaxis=False)
        apply_fintech_layout(fig_wk, height=380, x_title="Weekend Transaction Share (%)", y_title=None, hovermode="y")
        fig_wk.update_xaxes(range=[0, max(66.0, float(wknd["weekend_share_pct"].max()) * 1.22)])
        st.plotly_chart(
            fig_wk,
            width="stretch",
            alt="Entertainment and Dining exhibit ~54% weekend transaction concentration, nearly double the 28.6% calendar baseline.",
        )

# Row 2: Payment Rail Mix & Discretionary Share | Category Seasonality Heatmap
c3, c4 = st.columns([1.0, 1.25])

with c3:
    with st.container(border=True):
        st.markdown("**Payment method spend volume & discretionary share**")
        pm = (
            txns_view.assign(disc_amt=np.where(txns_view["category_group"] == "Discretionary", txns_view["amount"], 0.0))
            .groupby("payment_method", as_index=False)
            .agg(total_spend=("amount", "sum"), txns=("transaction_id", "count"), avg_ticket=("amount", "mean"), disc_spend=("disc_amt", "sum"))
            .sort_values("total_spend", ascending=True)
        )
        pm["disc_share_pct"] = np.where(pm["total_spend"] > 0, pm["disc_spend"] / pm["total_spend"] * 100.0, 0.0)
        fig_pm = px.bar(
            pm,
            x="total_spend",
            y="payment_method",
            orientation="h",
            color="disc_share_pct",
            color_continuous_scale="Tealrose",
            text=pm["disc_share_pct"].apply(lambda d: f"{d:.0f}% disc."),
            hover_data={"avg_ticket": ":$,.2f", "txns": ":,"},
        )
        fig_pm.update_traces(textposition="outside", cliponaxis=False)
        apply_fintech_layout(fig_pm, height=370, x_title="Total Spend ($)", y_title=None, legend_horizontal=False, hovermode="y")
        fig_pm.update_coloraxes(colorbar_title="Disc. %")
        st.plotly_chart(
            fig_pm,
            width="stretch",
            alt="Credit Card leads expenditure with high discretionary concentration, while Bank Transfer and Auto-Debit anchor essential bills.",
        )

with c4:
    with st.container(border=True):
        st.markdown("**Category seasonality index (100 = category 12-month average)**")
        cat_m = (
            txns_view.groupby(["category_name", "transaction_month"], as_index=False)["amount"]
            .sum()
            .sort_values("transaction_month")
        )
        cat_m["month_lbl"] = cat_m["transaction_month"].dt.strftime("%b")
        cat_means = cat_m.groupby("category_name")["amount"].transform("mean")
        cat_m["season_idx"] = np.where(cat_means > 0, cat_m["amount"] / cat_means * 100.0, 100.0)
        month_order = sorted(cat_m["transaction_month"].unique())
        month_lbls = [pd.Timestamp(m).strftime("%b") for m in month_order]
        piv = cat_m.pivot(index="category_name", columns="month_lbl", values="season_idx").reindex(columns=month_lbls)

        fig_hm = px.imshow(
            piv,
            text_auto=".0f",
            color_continuous_scale="RdYlBu_r",
            zmin=60,
            zmax=170,
            aspect="auto",
        )
        apply_fintech_layout(fig_hm, height=370, x_title="Month (2025)", y_title=None, legend_horizontal=False, hovermode="closest")
        st.plotly_chart(
            fig_hm,
            width="stretch",
            alt="Seasonality heatmap highlighting Q4 surges in Shopping and Dining, summer peaks in Travel, and Aug-Sep peaks in Education.",
        )

# Category & Merchant Detail Export
with st.container(border=True):
    hl, hr = st.columns([3, 1], vertical_alignment="center")
    hl.markdown("**Category spending & ticket distribution summary**")
    cat_detail = (
        txns_view.groupby(["category_name", "category_group"], as_index=False)
        .agg(
            transactions=("transaction_id", "count"),
            unique_customers=("customer_id", "nunique"),
            total_spend=("amount", "sum"),
            mean_ticket=("amount", "mean"),
            median_ticket=("amount", "median"),
            p95_ticket=("amount", lambda s: float(s.quantile(0.95))),
            high_value_legit_txns=("is_high_value_legit", "sum"),
        )
        .sort_values("total_spend", ascending=False)
    )
    with hr:
        render_csv_download(cat_detail.round(2), "Download category CSV", "finsight_category_behaviour.csv", key="sb_dl_cat", width="stretch")
    st.dataframe(
        cat_detail,
        hide_index=True,
        width="stretch",
        alt="Category-level transaction counts, total spend, mean, median, 95th percentile ticket size, and retained high-value count.",
        column_config={
            "category_name": st.column_config.TextColumn("Category"),
            "category_group": st.column_config.TextColumn("Group"),
            "transactions": st.column_config.NumberColumn("Txns", format="%d"),
            "unique_customers": st.column_config.NumberColumn("Customers", format="%d"),
            "total_spend": st.column_config.NumberColumn("Total spend", format="$%,.0f"),
            "mean_ticket": st.column_config.NumberColumn("Mean ticket", format="$%,.2f"),
            "median_ticket": st.column_config.NumberColumn("Median ticket", format="$%,.2f"),
            "p95_ticket": st.column_config.NumberColumn("P95 ticket", format="$%,.2f"),
            "high_value_legit_txns": st.column_config.NumberColumn("High-value legit", format="%d"),
        },
    )
