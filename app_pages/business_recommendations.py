"""Page 7: Business Recommendations — 12 Evidence-Backed Findings & A/B Test Playbook."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.data_loader import get_executive_insights
from app.components.downloads import render_csv_download

st.info(
    "Every finding below is computed directly from the cleaned FY 2025 synthetic FinSight database and adheres to strict "
    "causal discipline: observational correlations are explicitly distinguished from proven causal effects, and every "
    "recommended product intervention specifies a rigorous experimental measurement plan.",
    icon=":material/science:",
    title="Analytical governance & causal discipline",
)

insights = get_executive_insights()
all_topics = sorted({ins["category"] for ins in insights})

# Interactive filter controls + export
f_left, f_right = st.columns([3.0, 1.0], vertical_alignment="bottom")
selected_topics = f_left.multiselect(
    "Filter business insights by analytical theme",
    options=all_topics,
    placeholder="All 12 analytical themes",
    key="rec_topic_multiselect",
)

filtered_ins = [ins for ins in insights if not selected_topics or ins["category"] in selected_topics]

# Build downloadable Markdown executive summary report
md_lines = [
    "# FinSight — Executive Business Insights & Product Recommendations",
    "",
    "> **Synthetic Data Disclosure:** All metrics are derived from the deterministic FinSight FY 2025 synthetic portfolio (seed=42).",
    "",
]
for ins in filtered_ins:
    md_lines.extend(
        [
            f"## {ins['id']}: {ins['business_question']}",
            f"**Theme:** {ins['category']}",
            f"- **Analytical Observation:** {ins['observation']}",
            f"- **Supporting Metric:** {ins['supporting_metric']}",
            f"- **Business Interpretation:** {ins['interpretation']}",
            f"- **Recommended Product Intervention:** {ins['intervention']}",
            f"- **Measurement Method (Experiment Design):** {ins['measurement_method']}",
            f"- **Correlation vs. Causation Caveat:** {ins['causal_caveat']}",
            "",
        ]
    )
md_report = "\n".join(md_lines)

with f_right:
    st.download_button(
        label="Download brief (.md)",
        data=md_report.encode("utf-8"),
        file_name="FinSight_Executive_Recommendations.md",
        mime="text/markdown",
        icon=":material/description:",
        key="rec_dl_md",
        width="stretch",
    )

st.caption(f"Showing **{len(filtered_ins)} of {len(insights)}** executive findings.")

# Render structured decision cards
for ins in filtered_ins:
    with st.container(border=True):
        top_l, top_r = st.columns([3.2, 1.0], vertical_alignment="center")
        top_l.markdown(f"#### {ins['id']} · {ins['business_question']}")
        top_r.badge(ins["category"], color="blue")

        st.markdown(f"**Supporting metric:** :green-badge[{ins['supporting_metric']}]")

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("**Analytical observation**")
            st.write(ins["observation"])
            st.markdown("**Business interpretation**")
            st.write(ins["interpretation"])
        with col_b:
            st.markdown("**Recommended product intervention**")
            st.write(ins["intervention"])
            st.markdown("**Experimental measurement method**")
            st.write(ins["measurement_method"])

        st.caption(f":material/warning: **Causal boundary:** {ins['causal_caveat']}")

# Consolidated prioritization table + CSV download
with st.container(border=True):
    hl, hr = st.columns([3, 1], vertical_alignment="center")
    hl.markdown("**Consolidated executive intervention matrix**")
    ins_df = pd.DataFrame(filtered_ins)[["id", "category", "business_question", "supporting_metric", "intervention", "measurement_method"]]
    with hr:
        render_csv_download(ins_df, "Download matrix CSV", "finsight_recommendations_matrix.csv", key="rec_dl_csv", width="stretch")
    st.dataframe(
        ins_df,
        hide_index=True,
        width="stretch",
        alt="Summary table of all executive fintech findings, metrics, proposed interventions, and experiment designs.",
        column_config={
            "id": st.column_config.TextColumn("ID", width="small"),
            "category": st.column_config.TextColumn("Theme"),
            "business_question": st.column_config.TextColumn("Business question"),
            "supporting_metric": st.column_config.TextColumn("Supporting metric"),
            "intervention": st.column_config.TextColumn("Product intervention"),
            "measurement_method": st.column_config.TextColumn("Evaluation design"),
        },
    )
