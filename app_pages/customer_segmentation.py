"""Page 4: Customer Segmentation — Discipline Scoring, K-Means Clustering & Feature Associations."""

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
)
from app.components.data_loader import (
    get_active_bundle,
    get_active_filter_args,
    get_clustering_bundle,
    render_filter_summary_caption,
)
from app.components.downloads import render_csv_download

render_filter_summary_caption()

bundle = get_active_bundle()
cms = bundle["cms"]
custs = bundle["filtered"]["customers"]

if cms.empty:
    st.warning("No active customer records match the selected filters.", title="Empty filter slice")
    st.stop()

clust_bundle = get_clustering_bundle(*get_active_filter_args())
feats = clust_bundle["features"]
km = clust_bundle["kmeans"]

# Top discipline tier distribution cards
tier_counts = feats["discipline_tier"].value_counts()
total_act = max(len(feats), 1)
tcols = st.columns(4)
for idx, (tier_lbl, color_hint) in enumerate([
    ("Tier 1: Exemplary Savers", "normal"),
    ("Tier 2: Steady Planners", "normal"),
    ("Tier 3: Margin-Constrained", "off"),
    ("Tier 4: Financially Vulnerable", "inverse"),
]):
    cnt = int(tier_counts.get(tier_lbl, 0))
    tcols[idx].metric(
        tier_lbl,
        f"{cnt:,}",
        f"{cnt / total_act * 100:.1f}% of active base",
        delta_color="off",
        border=True,
    )

# Row 1: Behavioral Discipline Score Distribution by Segment | Feature Adoption 2x2 Matrix (with Causation Caveat!)
c1, c2 = st.columns(2)

with c1:
    with st.container(border=True):
        st.markdown("**Financial discipline score (0–100) by customer segment**")
        fig_box = px.box(
            feats,
            x="segment_name",
            y="discipline_score",
            color="segment_name",
            color_discrete_map=SEGMENT_COLOR_MAP,
            points=False,
        )
        apply_fintech_layout(fig_box, height=370, x_title=None, y_title="Composite Discipline Score (0-100)", legend_horizontal=False, hovermode="x")
        fig_box.update_layout(showlegend=False)
        fig_box.update_xaxes(tickangle=-18)
        st.plotly_chart(
            fig_box,
            width="stretch",
            alt="Boxplot showing Affluent Wealth Builders and Disciplined Professionals achieving markedly higher composite discipline scores than Cash-Flow Stretched.",
        )

with c2:
    with st.container(border=True):
        st.markdown("**Product feature adoption vs. savings rate (Observational association)**")
        feat_grp = cms.copy()
        feat_grp["adoption_group"] = np.where(
            feat_grp["has_budget_alerts_enabled"] & feat_grp["has_auto_savings_rule"],
            "Both Alerts & Auto-Save",
            np.where(
                feat_grp["has_auto_savings_rule"],
                "Auto-Save Only",
                np.where(feat_grp["has_budget_alerts_enabled"], "Budget Alerts Only", "Neither Feature"),
            ),
        )
        f_agg = (
            feat_grp.groupby("adoption_group", as_index=False)
            .agg(
                customers=("customer_id", "nunique"),
                cust_months=("summary_month", "count"),
                total_inc=("total_net_income", "sum"),
                total_spd=("total_spend", "sum"),
                avg_util=("budget_utilisation_pct", "mean"),
            )
        )
        f_agg["savings_rate_pct"] = np.where(f_agg["total_inc"] > 0, (f_agg["total_inc"] - f_agg["total_spd"]) / f_agg["total_inc"] * 100.0, 0.0)
        f_agg["avg_active_mos"] = f_agg["cust_months"] / f_agg["customers"]
        f_agg = f_agg.sort_values("savings_rate_pct", ascending=True)

        fig_fa = px.bar(
            f_agg,
            x="savings_rate_pct",
            y="adoption_group",
            orientation="h",
            text=f_agg.apply(lambda r: f"{r['savings_rate_pct']:.1f}% ({r['avg_active_mos']:.1f} mos)", axis=1),
            color="savings_rate_pct",
            color_continuous_scale="Teal",
        )
        fig_fa.update_traces(textposition="outside", cliponaxis=False)
        apply_fintech_layout(fig_fa, height=325, x_title="Portfolio Savings Rate (%)", y_title=None, legend_horizontal=False, hovermode="y")
        fig_fa.update_coloraxes(showscale=False)
        st.plotly_chart(
            fig_fa,
            width="stretch",
            alt="Customers with both Budget Alerts and Auto-Save show the highest observational savings rate and active months.",
        )
        st.caption("Methodological note: Observational correlation only — self-selection by disciplined savers confounds causal lift until verified via A/B test.")

# Row 2: Unsupervised K-Means Clustering & PCA 2D Projection
if km is not None:
    with st.container(border=True):
        hl, hr = st.columns([2.2, 1.0], vertical_alignment="center")
        hl.markdown(f"**Unsupervised behavioral clustering (K-Means optimal k = {km['best_k']} via Silhouette Score + PCA 2D)**")
        color_by = hr.segmented_control(
            "PCA color grouping",
            options=["K-Means Cluster", "Business Segment"],
            default="K-Means Cluster",
            key="seg_pca_hue",
            label_visibility="collapsed",
        )
        c_pca, c_sil = st.columns([1.6, 1.0])
        with c_pca:
            sample_df = km["clustered_df"].sample(n=min(2500, len(km["clustered_df"])), random_state=42)
            hue_col = "cluster_label" if color_by == "K-Means Cluster" else "segment_name"
            cmap = SEGMENT_COLOR_MAP if hue_col == "segment_name" else None
            fig_pca = px.scatter(
                sample_df,
                x="pca_1",
                y="pca_2",
                color=hue_col,
                color_discrete_map=cmap,
                opacity=0.65,
                hover_data={
                    "customer_id": True,
                    "segment_name": True,
                    "monthly_avg_income": ":$,.0f",
                    "savings_rate_pct": ":.1f",
                    "avg_budget_util": ":.1f",
                    "pca_1": False,
                    "pca_2": False,
                },
            )
            ev = km["pca_explained_variance"]
            apply_fintech_layout(
                fig_pca,
                height=390,
                x_title=f"PC1 ({ev[0]:.1f}% var — Financial Capacity & Savings Discipline)",
                y_title=f"PC2 ({ev[1]:.1f}% var — Discretionary & Engagement Mix)",
                hovermode="closest",
            )
            st.plotly_chart(
                fig_pca,
                width="stretch",
                alt="2D PCA projection of customer financial behavior colored by behavioral clusters or predefined segments.",
            )
        with c_sil:
            sil_df = km["silhouette_sweep"]
            fig_sil = px.line(
                sil_df,
                x="k",
                y="silhouette_score",
                markers=True,
                text=sil_df["silhouette_score"].apply(lambda v: f"{v:.3f}"),
            )
            fig_sil.update_traces(textposition="top center", line=dict(color=FINTECH_COLORS["primary"], width=2.5))
            apply_fintech_layout(fig_sil, height=390, x_title="Number of Clusters (k)", y_title="Silhouette Score", legend_horizontal=False)
            st.plotly_chart(
                fig_sil,
                width="stretch",
                alt=f"Silhouette score curve across k=2 to 6 identifying optimal cluster separation at k={km['best_k']}.",
            )

    with st.container(border=True):
        pl, pr = st.columns([3, 1], vertical_alignment="center")
        pl.markdown("**Behavioral cluster persona profiles**")
        with pr:
            render_csv_download(km["profiles"], "Download cluster profiles CSV", "finsight_cluster_profiles.csv", key="seg_dl_prof", width="stretch")
        st.dataframe(
            km["profiles"],
            hide_index=True,
            width="stretch",
            alt="Summary of K-Means behavioral clusters comparing customer counts, income, savings rate, budget utilisation, and credit scores.",
            column_config={
                "cluster_label": st.column_config.TextColumn("Behavioral cluster"),
                "customers": st.column_config.NumberColumn("Customers", format="%d"),
                "avg_monthly_income": st.column_config.NumberColumn("Avg monthly income", format="$%,.0f"),
                "avg_savings_rate_pct": st.column_config.NumberColumn("Avg savings rate", format="%.1f%%"),
                "avg_budget_util_pct": st.column_config.NumberColumn("Avg budget util", format="%.1f%%"),
                "avg_discretionary_share_pct": st.column_config.NumberColumn("Discretionary share", format="%.1f%%"),
                "avg_active_months": st.column_config.NumberColumn("Avg active mos", format="%.1f"),
                "avg_credit_score": st.column_config.NumberColumn("Avg credit score", format="%.0f"),
                "avg_discipline_score": st.column_config.NumberColumn("Discipline score", format="%.1f"),
            },
        )
else:
    st.info("Broaden filters to include at least 50 active customers to compute K-Means behavioral clusters.")
