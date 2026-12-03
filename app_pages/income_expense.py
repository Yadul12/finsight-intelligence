"""Page 2: Income & Expense Analysis — Income Streams, Employment Volatility & Allocation."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.components.charts import (
    CATEGORY_GROUP_COLOR_MAP,
    FINTECH_COLORS,
    apply_fintech_layout,
    fmt_currency_compact,
)
from app.components.data_loader import get_active_bundle, render_filter_summary_caption
from app.components.downloads import render_csv_download

render_filter_summary_caption()

bundle = get_active_bundle()
inc = bundle["filtered"]["income_records"]
txns = bundle["filtered"]["transactions"]
custs = bundle["filtered"]["customers"]
cms = bundle["cms"]
monthly = bundle["monthly"]

if inc.empty or txns.empty:
    st.warning("No income or transaction records match the selected filters.", title="Empty filter slice")
    st.stop()

gross_tot = float(inc["gross_amount"].sum())
tax_tot = float(inc["tax_deducted"].sum())
net_tot = float(inc["net_amount"].sum())
eff_tax = (tax_tot / gross_tot * 100.0) if gross_tot > 0 else 0.0
ess_spend = float(txns.loc[txns["is_essential"], "amount"].sum())
disc_spend = float(txns.loc[txns["category_group"] == "Discretionary", "amount"].sum())
inv_spend = float(txns.loc[txns["category_group"] == "Financial Investment", "amount"].sum())

kcols = st.columns(4)
kcols[0].metric("Gross income", fmt_currency_compact(gross_tot), f"Effective tax {eff_tax:.1f}%", delta_color="off", border=True)
kcols[1].metric("Essential spend", fmt_currency_compact(ess_spend), f"{ess_spend / net_tot * 100:.1f}% of net income", delta_color="off", border=True)
kcols[2].metric("Discretionary spend", fmt_currency_compact(disc_spend), f"{disc_spend / net_tot * 100:.1f}% of net income", delta_color="off", border=True)
kcols[3].metric("Personal investment", fmt_currency_compact(inv_spend), f"{inv_spend / net_tot * 100:.1f}% of net income", delta_color="off", border=True)

# Row 1: Cash-Flow Waterfall (Gross -> Tax -> Essentials -> Discretionary -> Investment -> Net Savings) + Income Source Mix
c1, c2 = st.columns([1.25, 1.0])

with c1:
    with st.container(border=True):
        st.markdown("**Portfolio cash-flow waterfall (Gross income to Net savings)**")
        net_sav = net_tot - (ess_spend + disc_spend + inv_spend)
        wf = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=["absolute", "relative", "subtotal", "relative", "relative", "relative", "total"],
                x=["Gross Income", "Tax Deducted", "Net Income", "Essential Spend", "Discretionary", "Personal Inv.", "Net Savings"],
                y=[gross_tot / 1e6, -tax_tot / 1e6, 0, -ess_spend / 1e6, -disc_spend / 1e6, -inv_spend / 1e6, 0],
                text=[
                    f"${gross_tot/1e6:.1f}M",
                    f"-${tax_tot/1e6:.1f}M",
                    f"${net_tot/1e6:.1f}M",
                    f"-${ess_spend/1e6:.1f}M",
                    f"-${disc_spend/1e6:.1f}M",
                    f"-${inv_spend/1e6:.1f}M",
                    f"${net_sav/1e6:.1f}M",
                ],
                textposition="outside",
                increasing=dict(marker=dict(color=FINTECH_COLORS["emerald"])),
                decreasing=dict(marker=dict(color=FINTECH_COLORS["rose"])),
                totals=dict(marker=dict(color=FINTECH_COLORS["primary"])),
                connector=dict(line=dict(color="rgba(148,163,184,0.45)")),
            )
        )
        apply_fintech_layout(wf, height=380, y_title="USD ($ Millions)", legend_horizontal=False, hovermode="x")
        st.plotly_chart(
            wf,
            width="stretch",
            alt="Cash-flow waterfall showing how taxes, essential expenses, and discretionary spending leave net savings.",
        )

with c2:
    with st.container(border=True):
        st.markdown("**Net income composition by source**")
        src_df = (
            inc.groupby("income_source", as_index=False)
            .agg(net_amount=("net_amount", "sum"), records=("income_id", "count"), customers=("customer_id", "nunique"))
            .sort_values("net_amount", ascending=True)
        )
        src_df["share_pct"] = src_df["net_amount"] / net_tot * 100.0
        fig_src = px.bar(
            src_df,
            x="net_amount",
            y="income_source",
            orientation="h",
            text=src_df["share_pct"].apply(lambda p: f"{p:.1f}%"),
            color_discrete_sequence=[FINTECH_COLORS["teal"]],
            hover_data={"records": ":,", "customers": ":,"},
        )
        fig_src.update_traces(textposition="outside", cliponaxis=False)
        apply_fintech_layout(fig_src, height=380, x_title="Total Net Income ($)", y_title=None, hovermode="y")
        st.plotly_chart(
            fig_src,
            width="stretch",
            alt="Primary Salary dominates household net income, supplemented by Freelance, Bonuses, Dividends, and Side Income.",
        )

# Row 2: Monthly Essential vs Discretionary % of Income + Employment Volatility
c3, c4 = st.columns(2)

with c3:
    with st.container(border=True):
        st.markdown("**Monthly expenditure share of net income (Essential vs. Discretionary)**")
        m_mix = monthly.copy()
        m_mix["Essential %"] = np.where(m_mix["total_income"] > 0, m_mix["essential_spend"] / m_mix["total_income"] * 100.0, 0.0)
        m_mix["Discretionary %"] = np.where(m_mix["total_income"] > 0, m_mix["discretionary_spend"] / m_mix["total_income"] * 100.0, 0.0)
        m_mix["Investment %"] = np.where(m_mix["total_income"] > 0, m_mix["investment_spend"] / m_mix["total_income"] * 100.0, 0.0)
        fig_mix = go.Figure()
        for col_name, color_hex in [
            ("Essential %", CATEGORY_GROUP_COLOR_MAP["Essential"]),
            ("Discretionary %", CATEGORY_GROUP_COLOR_MAP["Discretionary"]),
            ("Investment %", CATEGORY_GROUP_COLOR_MAP["Financial Investment"]),
        ]:
            fig_mix.add_trace(go.Bar(x=m_mix["month_label"], y=m_mix[col_name], name=col_name, marker_color=color_hex))
        fig_mix.update_layout(barmode="stack")
        fig_mix.add_hline(y=82, line_dash="dash", line_color=FINTECH_COLORS["amber"], annotation_text="82% Spend Ceiling (18% Target SR)", annotation_position="top left")
        apply_fintech_layout(fig_mix, height=360, y_title="% of Monthly Net Income")
        st.plotly_chart(
            fig_mix,
            width="stretch",
            alt="Stacked monthly share of net income showing discretionary expansion pushing Q4 total spend above the 82% threshold.",
        )

with c4:
    with st.container(border=True):
        st.markdown("**Income volatility vs. savings rate by employment type**")
        cms_emp = cms.merge(custs[["customer_id", "employment_type"]], on="customer_id", how="inner")
        c_vol = (
            cms_emp.groupby(["customer_id", "employment_type"], as_index=False)
            .agg(months=("summary_month", "count"), mean_inc=("total_net_income", "mean"), sd_inc=("total_net_income", "std"), mean_sr=("savings_rate_pct", "mean"))
        )
        c_vol = c_vol[c_vol["months"] >= 3].copy()
        c_vol["income_cv_pct"] = np.where(c_vol["mean_inc"] > 0, c_vol["sd_inc"] / c_vol["mean_inc"] * 100.0, 0.0)
        emp_agg = (
            c_vol.groupby("employment_type", as_index=False)
            .agg(
                customers=("customer_id", "count"),
                avg_monthly_income=("mean_inc", "mean"),
                avg_income_cv_pct=("income_cv_pct", "mean"),
                avg_savings_rate_pct=("mean_sr", "mean"),
            )
            .sort_values("avg_income_cv_pct", ascending=False)
        )
        fig_emp = px.scatter(
            emp_agg,
            x="avg_income_cv_pct",
            y="avg_savings_rate_pct",
            size="customers",
            color="employment_type",
            text="employment_type",
            size_max=42,
            hover_data={"avg_monthly_income": ":$,.0f", "customers": ":,"},
        )
        fig_emp.update_traces(textposition="top center")
        apply_fintech_layout(fig_emp, height=360, x_title="Mean Monthly Income Volatility (CV %)", y_title="Average Savings Rate (%)", legend_horizontal=False, hovermode="closest")
        st.plotly_chart(
            fig_emp,
            width="stretch",
            alt="Bubble plot comparing employment-type income volatility against average savings rate.",
        )

# Downloadable Monthly Cash-Flow Ledger
with st.container(border=True):
    hl, hr = st.columns([3, 1], vertical_alignment="center")
    hl.markdown("**Monthly income & expenditure ledger**")
    export_m = monthly[["month_label", "active_customers", "txn_count", "gross_income", "total_income", "total_expenditure", "essential_spend", "discretionary_spend", "net_savings", "savings_rate_pct"]].copy()
    with hr:
        render_csv_download(export_m.round(2), "Download monthly CSV", "finsight_monthly_income_expense.csv", key="ie_dl_monthly", width="stretch")
    st.dataframe(
        export_m,
        hide_index=True,
        width="stretch",
        alt="Monthly income, expenditure, essential vs discretionary split, and net savings ledger.",
        column_config={
            "month_label": st.column_config.TextColumn("Month"),
            "active_customers": st.column_config.NumberColumn("Active custs", format="%d"),
            "txn_count": st.column_config.NumberColumn("Txns", format="%d"),
            "gross_income": st.column_config.NumberColumn("Gross income", format="$%,.0f"),
            "total_income": st.column_config.NumberColumn("Net income", format="$%,.0f"),
            "total_expenditure": st.column_config.NumberColumn("Expenditure", format="$%,.0f"),
            "essential_spend": st.column_config.NumberColumn("Essential", format="$%,.0f"),
            "discretionary_spend": st.column_config.NumberColumn("Discretionary", format="$%,.0f"),
            "net_savings": st.column_config.NumberColumn("Net savings", format="$%,.0f"),
            "savings_rate_pct": st.column_config.NumberColumn("Savings rate", format="%.2f%%"),
        },
    )
