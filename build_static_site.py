"""
FinSight Static GitHub Pages Builder.

Exports pre-computed personal finance KPIs, income/expenditure cubes, K-Means/PCA
behavioral clustering, budget attribution, cohort retention matrices, and executive
insights into `docs/data/` and copies the static HTML/CSS/JS workbench into `docs/`.

IMPORTANT: Preserves existing markdown docs in `docs/`.
"""

from __future__ import annotations

import json
import math
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (  # noqa: E402
    ANALYSIS_END_DATE,
    ANALYSIS_START_DATE,
    DOCS_DIR,
    PROCESSED_DATA_DIR,
    SCREENSHOTS_DIR,
    SYNTHETIC_DATA_NOTICE,
)
from src.analytics.cohorts import (  # noqa: E402
    compute_cohort_retention_matrix,
    compute_mau_growth_accounting,
    compute_retention_curves_by_group,
    detect_declining_savings_customers,
)
from src.analytics.kpis import (  # noqa: E402
    apply_filters,
    build_customer_monthly_summary,
    compute_executive_kpis,
    compute_monthly_series,
    load_processed_tables,
)
from src.analytics.segmentation import (  # noqa: E402
    build_customer_feature_table,
    run_behavioral_kmeans,
)

STATIC_SRC_DIR = PROJECT_ROOT / "static_site"


def _sanitize(obj: Any) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        val = float(obj)
        if math.isnan(val) or math.isinf(val):
            return None
        return round(val, 4)
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if pd.isna(obj):
        return None
    return obj


def _write_json(path: Path, payload: Any) -> None:
    clean = _sanitize(payload)
    path.write_text(json.dumps(clean, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")


def build_static_site() -> None:
    tables = load_processed_tables()
    filtered = apply_filters(tables)
    kpis = compute_executive_kpis(filtered)
    monthly = compute_monthly_series(filtered)
    cms = build_customer_monthly_summary(filtered)

    txns = filtered["transactions"]
    custs = filtered["customers"]
    inc = filtered["income_records"]

    # Preserve existing docs/*.md; refresh generated web dirs
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    assets_dst = DOCS_DIR / "assets"
    data_dst = DOCS_DIR / "data"
    figures_dst = DOCS_DIR / "figures"
    for d in (assets_dst, data_dst, figures_dst):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    shutil.copy2(STATIC_SRC_DIR / "index.html", DOCS_DIR / "index.html")
    shutil.copytree(STATIC_SRC_DIR / "assets", assets_dst, dirs_exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    copied_figures = []
    if SCREENSHOTS_DIR.exists():
        for p in sorted(SCREENSHOTS_DIR.glob("*.png")):
            shutil.copy2(p, figures_dst / p.name)
            copied_figures.append({"filename": p.name, "label": p.stem.replace("_", " ").title()})

    # 1. Overview Cubes
    cms_w = cms.copy()
    cms_w["m"] = cms_w["summary_month"].dt.strftime("%Y-%m")
    cms_w["has_bud"] = cms_w["total_budget_limit"].notna() & (cms_w["total_budget_limit"] > 0)
    cms_w["bud_val"] = np.where(cms_w["has_bud"], cms_w["total_budget_limit"], 0.0)
    cms_w["bud_sp"] = np.where(cms_w["has_bud"], cms_w["total_spend"], 0.0)
    cms_w["u_val"] = np.where(cms_w["has_bud"], cms_w["budget_utilisation_pct"], 0.0)
    cms_w["is_active"] = cms_w["txn_count"] > 0

    inc_cube = []
    for (m, s, r), g in cms_w.groupby(["m", "segment_name", "region"], sort=True):
        inc_cube.append(
            {
                "m": str(m),
                "s": str(s),
                "r": str(r),
                "inc": round(float(g["total_net_income"].sum()), 2),
                "ginc": round(float(g["total_gross_income"].sum()), 2),
                "bud_sum": round(float(g["bud_val"].sum()), 2),
                "bud_spend": round(float(g["bud_sp"].sum()), 2),
                "util_sum": round(float(g["u_val"].sum()), 2),
                "util_cnt": int(g["has_bud"].sum()),
                "mac": int(g["is_active"].sum()),
            }
        )

    tx_w = txns.copy()
    tx_w["m"] = tx_w["transaction_month"].dt.strftime("%Y-%m")
    spend_cube = []
    for (m, s, r, cg), g in tx_w.groupby(["m", "segment_name", "region", "category_group"], sort=True):
        spend_cube.append(
            {
                "m": str(m),
                "s": str(s),
                "r": str(r),
                "cg": str(cg),
                "txns": int(len(g)),
                "spend": round(float(g["amount"].sum()), 2),
                "wknd_txns": int(g["is_weekend"].sum()),
                "hv_txns": int(g["is_high_value_legit"].sum()),
            }
        )
    _write_json(data_dst / "overview.json", {"baseline_kpis": kpis, "inc_cube": inc_cube, "spend_cube": spend_cube})

    # 2. Trends
    monthly_out = monthly.copy()
    monthly_out["month_start"] = pd.to_datetime(monthly_out["month_start"]).dt.strftime("%Y-%m")
    _write_json(data_dst / "trends.json", {"monthly_series": monthly_out.to_dict(orient="records")})

    # 3. Segments & Categories & Feature Adoption
    inc_src = (
        inc.groupby("income_source", as_index=False)
        .agg(net_income=("net_amount", "sum"), tax_deducted=("tax_deducted", "sum"), gross_income=("gross_amount", "sum"))
        .sort_values("net_income", ascending=False)
    )

    total_spend_all = float(tx_w["amount"].sum())
    cat_df = (
        tx_w.groupby(["category_name", "category_group"], as_index=False)
        .agg(
            txns=("transaction_id", "count"),
            total_spend=("amount", "sum"),
            weekend_txn_share_pct=("is_weekend", lambda s: round(float(s.mean() * 100.0), 2)),
        )
        .sort_values("total_spend", ascending=False)
    )
    cat_df["spend_share_pct"] = (cat_df["total_spend"] / total_spend_all * 100.0).round(2)
    cat_df["cum_share_pct"] = cat_df["spend_share_pct"].cumsum().round(2)
    cat_df["weekend_index"] = (cat_df["weekend_txn_share_pct"] / 28.5714).round(2)

    pm_df = (
        tx_w.assign(disc_amt=np.where(tx_w["category_group"] == "Discretionary", tx_w["amount"], 0.0))
        .groupby("payment_method", as_index=False)
        .agg(txns=("transaction_id", "count"), total_spend=("amount", "sum"), disc_amt=("disc_amt", "sum"))
        .sort_values("total_spend", ascending=False)
    )
    pm_df["discretionary_share_pct"] = (pm_df["disc_amt"] / pm_df["total_spend"] * 100.0).round(2)

    cust_feats = build_customer_feature_table(custs, cms, txns)
    seg_disc = (
        cust_feats.groupby("segment_name", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            total_income=("annual_income", "sum"),
            total_spend=("annual_spend", "sum"),
            avg_budget_util_pct=("avg_budget_util", "mean"),
            avg_discipline_score=("discipline_score", "mean"),
        )
    )
    seg_disc["savings_rate_pct"] = ((seg_disc["total_income"] - seg_disc["total_spend"]) / seg_disc["total_income"] * 100.0).round(2)
    seg_disc = seg_disc.sort_values("savings_rate_pct", ascending=False)

    # Feature adoption 2x2
    cf_fa = cust_feats.copy()
    cf_fa["group"] = np.where(
        cf_fa["has_budget_alerts_enabled"] & cf_fa["has_auto_savings_rule"],
        "Both Alerts & Auto-Save",
        np.where(
            cf_fa["has_budget_alerts_enabled"],
            "Budget Alerts Only",
            np.where(cf_fa["has_auto_savings_rule"], "Auto-Save Only", "Neither Feature"),
        ),
    )
    fa_df = (
        cf_fa.groupby("group", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_savings_rate_pct=("savings_rate_pct", "mean"),
            avg_active_months=("active_months", "mean"),
        )
        .sort_values("avg_savings_rate_pct", ascending=False)
    )

    # Employment volatility
    cms_emp = cms.merge(custs[["customer_id", "employment_type"]], on="customer_id", how="left")
    emp_c = (
        cms_emp.groupby(["customer_id", "employment_type"], as_index=False)
        .agg(
            inc_mean=("total_net_income", "mean"),
            inc_std=("total_net_income", "std"),
            sr_mean=("savings_rate_pct", "mean"),
        )
    )
    emp_c["inc_cv"] = np.where(emp_c["inc_mean"] > 0, emp_c["inc_std"].fillna(0.0) / emp_c["inc_mean"] * 100.0, 0.0)
    emp_df = (
        emp_c.groupby("employment_type", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            income_cv_pct=("inc_cv", "mean"),
            savings_rate_sd_pp=("sr_mean", "std"),
        )
        .sort_values("income_cv_pct", ascending=False)
    )

    _write_json(
        data_dst / "segments.json",
        {
            "income_sources": inc_src.to_dict(orient="records"),
            "categories": cat_df.to_dict(orient="records"),
            "payment_methods": pm_df.to_dict(orient="records"),
            "segment_discipline": seg_disc.to_dict(orient="records"),
            "feature_adoption": fa_df.to_dict(orient="records"),
            "employment_volatility": emp_df.to_dict(orient="records"),
        },
    )

    # 4. Deep Dive: Budget Attribution, H1/H2 Erosion, Stress Scores, K-Means PCA, Cohorts
    budgeted = cms[cms["total_budget_limit"].notna() & (cms["total_budget_limit"] > 0)].copy()
    b_attr = (
        budgeted.groupby("segment_name", as_index=False)
        .agg(
            ess_sp=("essential_spend", "sum"),
            ess_lim=("essential_budget_limit", "sum"),
            disc_sp=("discretionary_spend", "sum"),
            disc_lim=("discretionary_budget_limit", "sum"),
        )
    )
    b_attr["essential_util_pct"] = (b_attr["ess_sp"] / b_attr["ess_lim"] * 100.0).round(2)
    b_attr["discretionary_util_pct"] = (b_attr["disc_sp"] / b_attr["disc_lim"] * 100.0).round(2)

    half = cms.copy()
    half["is_h1"] = half["summary_month"].dt.month <= 6
    h_piv = (
        half.groupby(["segment_name", "is_h1"], as_index=False)
        .agg(inc=("total_net_income", "sum"), spd=("total_spend", "sum"))
    )
    h_piv["sr"] = np.where(h_piv["inc"] > 0, (h_piv["inc"] - h_piv["spd"]) / h_piv["inc"] * 100.0, 0.0)
    h1_map = h_piv[h_piv["is_h1"]].set_index("segment_name")["sr"].to_dict()
    h2_map = h_piv[~h_piv["is_h1"]].set_index("segment_name")["sr"].to_dict()
    erosion_rows = [
        {"segment_name": seg, "h1_sr_pct": round(float(h1_map.get(seg, 0.0)), 2), "h2_sr_pct": round(float(h2_map.get(seg, 0.0)), 2)}
        for seg in sorted(h1_map.keys())
    ]

    declining = detect_declining_savings_customers(cms)
    sev_df = declining.groupby("erosion_severity", as_index=False).agg(customers=("customer_id", "count"))

    # Multi-signal Financial Stress Score (0..4)
    st_w = cust_feats.copy()
    housing_cat = tx_w[tx_w["category_name"] == "Housing & Rent"].groupby("customer_id")["amount"].sum()
    st_w["housing_spend"] = st_w["customer_id"].map(housing_cat).fillna(0.0)
    st_w["housing_ratio"] = np.where(st_w["annual_income"] > 0, st_w["housing_spend"] / st_w["annual_income"], 0.0)
    st_w["stress_score"] = (
        (st_w["housing_ratio"] > 0.35).astype(int)
        + (st_w["avg_budget_util"].fillna(0) > 100.0).astype(int)
        + (st_w["savings_rate_pct"] < 8.0).astype(int)
        + (st_w["credit_score"] < 660).astype(int)
    )
    stress_df = (
        st_w.groupby("stress_score", as_index=False)
        .agg(customers=("customer_id", "count"), avg_budget_util_pct=("avg_budget_util", "mean"))
        .sort_values("stress_score")
    )

    # K-Means & anonymized PCA scatter sample (500 points, zero PII)
    km = run_behavioral_kmeans(cust_feats, k_range=range(2, 7), random_state=42)
    cdf = km["clustered_df"]
    sample_n = min(500, len(cdf))
    pca_sample = (
        cdf.sample(n=sample_n, random_state=42)[["pca_1", "pca_2", "cluster_label", "segment_name"]]
        .round(3)
        .to_dict(orient="records")
    )

    # Cohorts
    ret_pct, _, cohort_sizes = compute_cohort_retention_matrix(custs, txns, cohort_year=2025)
    cohort_matrix_rows = []
    if not ret_pct.empty:
        for cm_idx, row in ret_pct.iterrows():
            entry = {"cohort_month": str(cm_idx), "cohort_size": int(cohort_sizes.loc[cm_idx, "cohort_size"])}
            for col in ret_pct.columns:
                val = row[col]
                entry[f"M{int(col)}"] = None if pd.isna(val) else round(float(val), 1)
            cohort_matrix_rows.append(entry)

    ret_seg = compute_retention_curves_by_group(custs, txns, group_col="segment_name")
    c_alt = custs.copy()
    c_alt["alert_label"] = c_alt["has_budget_alerts_enabled"].map({True: "Budget Alerts Enabled", False: "No Budget Alerts"})
    ret_alerts = compute_retention_curves_by_group(c_alt, txns, group_col="alert_label")
    mau = compute_mau_growth_accounting(custs, txns)
    mau["transaction_month"] = pd.to_datetime(mau["transaction_month"]).dt.strftime("%Y-%m")

    _write_json(
        data_dst / "deep_dive.json",
        {
            "budget_attribution": b_attr.to_dict(orient="records"),
            "h1_h2_erosion": erosion_rows,
            "declining_severity": sev_df.to_dict(orient="records"),
            "stress_scores": stress_df.to_dict(orient="records"),
            "kmeans_pca": {
                "best_k": km["best_k"],
                "pca_explained_variance": km["pca_explained_variance"],
                "profiles": km["profiles"].to_dict(orient="records"),
                "scatter_sample": pca_sample,
            },
            "cohort_matrix": cohort_matrix_rows,
            "retention_by_segment": ret_seg.to_dict(orient="records"),
            "retention_by_alerts": ret_alerts.to_dict(orient="records"),
            "mau_growth": mau.to_dict(orient="records"),
        },
    )

    # 5. Insights & Governance
    insights_list = json.loads((PROCESSED_DATA_DIR / "executive_insights.json").read_text(encoding="utf-8"))
    dq_report = json.loads((PROCESSED_DATA_DIR / "data_quality_report.json").read_text(encoding="utf-8"))
    exec_md = (DOCS_DIR / "executive_business_report.md").read_text(encoding="utf-8")
    meth_md = (DOCS_DIR / "methodology.md").read_text(encoding="utf-8")

    _write_json(
        data_dst / "insights.json",
        {
            "insights": insights_list,
            "data_quality_audit": dq_report,
            "executive_report_md": exec_md,
            "methodology_md": meth_md,
        },
    )

    # 6. Metadata
    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    _write_json(
        data_dst / "metadata.json",
        {
            "project": "FinSight",
            "start_date": ANALYSIS_START_DATE,
            "end_date": ANALYSIS_END_DATE,
            "built_at_utc": built_at,
            "notice": SYNTHETIC_DATA_NOTICE,
            "filters": {
                "months": sorted(cms_w["m"].unique().tolist()),
                "segments": sorted(custs["segment_name"].unique().tolist()) if "segment_name" in custs.columns else sorted(tables["customer_segments"]["segment_name"].unique().tolist()),
                "regions": sorted(custs["region"].unique().tolist()),
                "category_groups": sorted(tables["expense_categories"]["category_group"].unique().tolist()),
            },
            "figures": copied_figures,
            "metric_definitions": {
                "total_income": {"name": "Total Net Income", "formula": "SUM(income_records.net_amount)", "notes": "After-tax household income across 46,309 cleaned income records."},
                "total_expenditure": {"name": "Total Expenditure", "formula": "SUM(transactions.amount)", "notes": "Sum of 178,204 cleaned transactions; preserves 3,335 legitimate high-value purchases."},
                "net_savings": {"name": "Net Savings", "formula": "Total Net Income - Total Expenditure", "notes": "Cumulative surplus or deficit across the selected scope."},
                "savings_rate": {"name": "Portfolio Savings Rate", "formula": "(Net Income - Expenditure) / Net Income * 100", "notes": "Positive indicates net wealth accumulation; negative indicates deficit spending."},
                "avg_mac": {"name": "Average Monthly Active Customers (MAC)", "formula": "MEAN(DISTINCT active customer_id per month)", "notes": "Measures recurring monthly product engagement."},
                "budget_util": {"name": "Average Budget Utilisation", "formula": "MEAN(Monthly Spend / Total Budget Limit) * 100", "notes": "Values >100% indicate customer-months exceeding budgeted expenditure limits."},
                "m1_retention": {"name": "Month-1 Cohort Retention", "formula": "Active in Month 1 / Cohort Size in Month 0", "notes": "Evaluated across Jan–Nov 2025 acquisition cohorts."},
            },
        },
    )

    for p in (
        DOCS_DIR / "index.html",
        DOCS_DIR / ".nojekyll",
        assets_dst / "css" / "workbench.css",
        assets_dst / "js" / "workbench.js",
        data_dst / "metadata.json",
        data_dst / "overview.json",
        data_dst / "trends.json",
        data_dst / "segments.json",
        data_dst / "deep_dive.json",
        data_dst / "insights.json",
    ):
        assert p.exists() and (p.stat().st_size > 0 or p.name == ".nojekyll"), f"Missing output: {p}"
    total_kb = sum(f.stat().st_size for f in data_dst.glob("*.json")) / 1024.0
    print(f"Built FinSight static workbench in {DOCS_DIR} (JSON payload: {total_kb:.1f} KB, figures: {len(copied_figures)})")


if __name__ == "__main__":
    build_static_site()
