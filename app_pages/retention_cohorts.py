"""Page 6: Retention & Cohort Analysis — 2025 Cohort Heatmap, Survival Curves & MAU Flows."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.components.charts import FINTECH_COLORS, SEGMENT_COLOR_MAP, apply_fintech_layout
from app.components.data_loader import get_active_bundle, render_filter_summary_caption
from app.components.downloads import render_csv_download
from src.analytics.cohorts import (
    compute_cohort_retention_matrix,
    compute_mau_growth_accounting,
    compute_retention_curves_by_group,
)

render_filter_summary_caption()

bundle = get_active_bundle()
custs = bundle["filtered"]["customers"]
txns = bundle["filtered"]["transactions"]
kpis = bundle["kpis"]

if txns.empty:
    st.warning("No transactions match the current filters.", title="Empty filter slice")
    st.stop()

ret_pct, ret_counts, cohort_sizes = compute_cohort_retention_matrix(custs, txns, cohort_year=2025)
mau_flow = compute_mau_growth_accounting(custs, txns)

# Headline retention KPIs
m1_avg = float(ret_pct[1].dropna().mean()) if (not ret_pct.empty and 1 in ret_pct.columns) else 0.0
m3_avg = float(ret_pct[3].dropna().mean()) if (not ret_pct.empty and 3 in ret_pct.columns) else 0.0
m6_avg = float(ret_pct[6].dropna().mean()) if (not ret_pct.empty and 6 in ret_pct.columns) else 0.0
avg_repeat = float(mau_flow["repeat_retention_pct"].dropna().mean()) if not mau_flow.empty else 0.0

kcols = st.columns(4)
kcols[0].metric("Month-1 cohort retention", f"{kpis['m1_customer_retention_pct']:.2f}%", "Weighted Jan-Nov 2025 cohorts", delta_color="off", border=True)
kcols[1].metric("Avg Month-3 retention", f"{m3_avg:.1f}%", "Post-onboarding stabilization", delta_color="off", border=True)
kcols[2].metric("Avg Month-6 retention", f"{m6_avg:.1f}%", "Mid-year habit durability", delta_color="off", border=True)
kcols[3].metric("MoM repeat active rate", f"{avg_repeat:.1f}%", "Next-month active continuity", delta_color="off", border=True)

# Row 1: Full 2025 Cohort Retention Matrix Heatmap
with st.container(border=True):
    hl, hr = st.columns([3, 1], vertical_alignment="center")
    hl.markdown("**2025 monthly acquisition cohort retention matrix (% active in lifecycle Month 0–11)**")
    if not ret_pct.empty:
        export_ret = ret_pct.copy()
        export_ret.insert(0, "cohort_size", cohort_sizes["cohort_size"])
        with hr:
            render_csv_download(
                export_ret.reset_index().rename(columns={"cohort_month": "signup_cohort"}),
                "Download cohort CSV",
                "finsight_2025_cohort_retention.csv",
                key="rc_dl_cohort",
                width="stretch",
            )
        hm_df = ret_pct.copy()
        hm_df.columns = [f"M{c}" for c in hm_df.columns]
        fig_hm = px.imshow(
            hm_df,
            text_auto=".0f",
            color_continuous_scale="YlGnBu",
            zmin=30,
            zmax=100,
            aspect="auto",
        )
        apply_fintech_layout(fig_hm, height=420, x_title="Months Since Signup", y_title="Signup Cohort (2025)", legend_horizontal=False, hovermode="closest")
        fig_hm.update_coloraxes(colorbar_title="Retention %")
        st.plotly_chart(
            fig_hm,
            width="stretch",
            alt="Cohort retention heatmap showing 100% Month 0 onboarding, ~80% Month 1 retention, and gradual decay through Month 11.",
        )
    else:
        st.info("No 2025 acquisition cohorts present under the current filter selection.")

# Row 2: Retention Curves (Segment vs Feature Adoption toggle) | MAU Growth Accounting Flow
c1, c2 = st.columns(2)

with c1:
    with st.container(border=True):
        cl, cr = st.columns([1.4, 1.0], vertical_alignment="center")
        cl.markdown("**Lifecycle survival curves (Month 0–9)**")
        grp_choice = cr.segmented_control(
            "Group retention curves by",
            options=["Segment", "Alerts"],
            default="Segment",
            key="rc_curve_grp",
            label_visibility="collapsed",
        )
        if grp_choice == "Alerts":
            c_alt = custs.copy()
            c_alt["alert_label"] = c_alt["has_budget_alerts_enabled"].map({True: "Budget Alerts Enabled", False: "No Budget Alerts"})
            curve_df = compute_retention_curves_by_group(c_alt, txns, group_col="alert_label")
            gcol = "alert_label"
            cmap = {"Budget Alerts Enabled": FINTECH_COLORS["emerald"], "No Budget Alerts": FINTECH_COLORS["rose"]}
        else:
            curve_df = compute_retention_curves_by_group(custs, txns, group_col="segment_name")
            gcol = "segment_name"
            cmap = SEGMENT_COLOR_MAP

        if not curve_df.empty:
            fig_crv = px.line(
                curve_df,
                x="month_offset",
                y="retention_pct",
                color=gcol,
                color_discrete_map=cmap,
                markers=True,
                hover_data={"eligible_users": ":,", "active_users": ":,"},
            )
            fig_crv.update_traces(line=dict(width=2.5))
            apply_fintech_layout(fig_crv, height=370, x_title="Lifecycle Month Offset", y_title="Active Retention (%)")
            fig_crv.update_yaxes(range=[20, 105], ticksuffix="%")
            st.plotly_chart(
                fig_crv,
                width="stretch",
                alt="Retention curves demonstrating stronger long-term survival among Affluent, Professionals, and Budget-Alert enabled users.",
            )
        else:
            st.info("Insufficient cohort data to plot lifecycle curves under current filters.")

with c2:
    with st.container(border=True):
        st.markdown("**Monthly Active User (MAU) growth accounting flow**")
        if not mau_flow.empty:
            fig_mau = go.Figure()
            fig_mau.add_trace(go.Bar(x=mau_flow["month_label"], y=mau_flow["retained_users"], name="Retained from Prior Month", marker_color=FINTECH_COLORS["primary"]))
            fig_mau.add_trace(go.Bar(x=mau_flow["month_label"], y=mau_flow["reactivated_users"], name="Reactivated / Returning", marker_color=FINTECH_COLORS["teal"]))
            fig_mau.add_trace(go.Bar(x=mau_flow["month_label"], y=mau_flow["new_users"], name="New Acquisition Cohort", marker_color=FINTECH_COLORS["emerald"]))
            fig_mau.add_trace(go.Bar(x=mau_flow["month_label"], y=-mau_flow["churned_next_month"], name="Churned Next Month", marker_color=FINTECH_COLORS["rose"], opacity=0.75))
            fig_mau.update_layout(barmode="relative")
            apply_fintech_layout(fig_mau, height=370, y_title="Active / Churned Customers")
            st.plotly_chart(
                fig_mau,
                width="stretch",
                alt="Stacked growth accounting bar chart breaking MAU into retained, reactivated, newly acquired, and next-month churned users.",
            )
        else:
            st.info("No monthly active user records available under current filters.")
