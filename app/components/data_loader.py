"""Cached data loading and shared filter state helpers for FinSight Streamlit App."""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import EXCEL_WORKBOOK_PATH, PROCESSED_DATA_DIR, SQL_DIR
from src.analytics.kpis import (
    apply_filters,
    build_customer_monthly_summary,
    compute_executive_kpis,
    compute_monthly_series,
    load_processed_tables,
)
from src.analytics.segmentation import build_customer_feature_table, run_behavioral_kmeans
from src.database.db_manager import parse_named_sql_queries


@st.cache_data(show_spinner=False)
def get_base_tables() -> dict[str, pd.DataFrame]:
    """Load all 6 cleaned relational tables once per process."""
    return load_processed_tables()


@st.cache_data(show_spinner=False)
def get_dq_report() -> dict[str, Any]:
    with open(PROCESSED_DATA_DIR / "data_quality_report.json", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def get_sql_report() -> dict[str, Any]:
    with open(PROCESSED_DATA_DIR / "sql_execution_report.json", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def get_quarantined_sample() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "quarantined_transactions.csv")


@st.cache_data(show_spinner=False)
def get_executive_insights() -> list[dict[str, Any]]:
    with open(PROCESSED_DATA_DIR / "executive_insights.json", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def get_named_sql_queries() -> list[dict[str, str]]:
    return parse_named_sql_queries(SQL_DIR / "02_analytical_queries.sql")


@st.cache_data(show_spinner=False)
def get_excel_bytes() -> bytes:
    return EXCEL_WORKBOOK_PATH.read_bytes()


@st.cache_data(show_spinner=False)
def get_filtered_bundle(
    start_date_iso: str,
    end_date_iso: str,
    segments_tuple: tuple[str, ...],
    categories_tuple: tuple[str, ...],
    regions_tuple: tuple[str, ...],
) -> dict[str, Any]:
    """Return filtered relational tables, KPIs, customer-month summary, and monthly series."""
    base = get_base_tables()
    filtered = apply_filters(
        base,
        start_date=pd.Timestamp(start_date_iso),
        end_date=pd.Timestamp(end_date_iso),
        segment_names=list(segments_tuple) if segments_tuple else None,
        category_names=list(categories_tuple) if categories_tuple else None,
        regions=list(regions_tuple) if regions_tuple else None,
    )
    kpis = compute_executive_kpis(filtered)
    cms = build_customer_monthly_summary(filtered)
    monthly = compute_monthly_series(filtered)
    return {
        "filtered": filtered,
        "kpis": kpis,
        "cms": cms,
        "monthly": monthly,
    }


@st.cache_data(show_spinner=False)
def get_clustering_bundle(
    start_date_iso: str,
    end_date_iso: str,
    segments_tuple: tuple[str, ...],
    categories_tuple: tuple[str, ...],
    regions_tuple: tuple[str, ...],
) -> dict[str, Any]:
    """Cached behavioral feature table and K-Means clustering + PCA projection."""
    bundle = get_filtered_bundle(start_date_iso, end_date_iso, segments_tuple, categories_tuple, regions_tuple)
    feats = build_customer_feature_table(
        bundle["filtered"]["customers"],
        bundle["cms"],
        bundle["filtered"]["transactions"],
    )
    if len(feats) < 50:
        return {"features": feats, "kmeans": None}
    km = run_behavioral_kmeans(feats)
    return {"features": feats, "kmeans": km}


def get_active_filter_args() -> tuple[str, str, tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """Read normalized global filter values from st.session_state."""
    date_val = st.session_state.get("fs_date_range", (dt.date(2025, 1, 1), dt.date(2025, 12, 31)))
    if isinstance(date_val, (tuple, list)) and len(date_val) == 2:
        start_d, end_d = date_val[0], date_val[1]
    elif isinstance(date_val, (tuple, list)) and len(date_val) == 1:
        start_d = end_d = date_val[0]
    else:
        start_d, end_d = dt.date(2025, 1, 1), dt.date(2025, 12, 31)

    segs = tuple(sorted(st.session_state.get("fs_segments", [])))
    cats = tuple(sorted(st.session_state.get("fs_categories", [])))
    regs = tuple(sorted(st.session_state.get("fs_regions", [])))
    return start_d.isoformat(), end_d.isoformat(), segs, cats, regs


def get_active_bundle() -> dict[str, Any]:
    """Convenience helper for pages to fetch current filtered data bundle."""
    return get_filtered_bundle(*get_active_filter_args())


def render_filter_summary_caption() -> None:
    """Display an explicit caption summarizing active filters and synthetic data disclosure."""
    start_s, end_s, segs, cats, regs = get_active_filter_args()
    seg_txt = ", ".join(segs) if segs else "All 5 segments"
    cat_txt = f"{len(cats)} selected" if cats else "All 10 categories"
    reg_txt = ", ".join(regs) if regs else "All 4 regions"
    st.caption(
        f"Scope: **{start_s} to {end_s}** | Segments: **{seg_txt}** | Categories: **{cat_txt}** | "
        f"Regions: **{reg_txt}** · *Synthetic dataset (seed=42) — simulated patterns only.*"
    )
