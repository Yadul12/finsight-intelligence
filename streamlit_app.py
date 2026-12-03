"""FinSight — Personal Finance & Money Management Intelligence Platform.

Main multipage Streamlit entrypoint using st.navigation & st.Page with shared
global filters, certified KPI state, and accessible executive navigation.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.components.data_loader import get_base_tables
from app.components.downloads import render_excel_workbook_download

st.set_page_config(
    layout="wide",
    initial_sidebar_state="expanded",
)

# Pre-load dimension options for shared sidebar filters
base_tables = get_base_tables()
ALL_SEGMENTS = base_tables["customer_segments"]["segment_name"].tolist()
ALL_CATEGORIES = base_tables["expense_categories"]["category_name"].tolist()
ALL_REGIONS = sorted(base_tables["customers"]["region"].unique().tolist())

# Initialize global filter session state cleanly in one place
if "fs_date_range" not in st.session_state:
    st.session_state.fs_date_range = (dt.date(2025, 1, 1), dt.date(2025, 12, 31))
if "fs_segments" not in st.session_state:
    st.session_state.fs_segments = []
if "fs_categories" not in st.session_state:
    st.session_state.fs_categories = []
if "fs_regions" not in st.session_state:
    st.session_state.fs_regions = []


def reset_global_filters() -> None:
    st.session_state.fs_date_range = (dt.date(2025, 1, 1), dt.date(2025, 12, 31))
    st.session_state.fs_segments = []
    st.session_state.fs_categories = []
    st.session_state.fs_regions = []


# Define multipage navigation (8 analytical pages organized into 3 executive groups)
pages = {
    "Core intelligence": [
        st.Page(
            "app_pages/executive_overview.py",
            title="Executive overview",
            url_path="executive-overview",
            icon=":material/dashboard:",
            default=True,
            help="Portfolio-wide income, expenditure, savings rate, active users, and monthly cash-flow trajectory across FY 2025.",
        ),
        st.Page(
            "app_pages/income_expense.py",
            title="Income & expense analysis",
            url_path="income-expense",
            icon=":material/account_balance_wallet:",
            help="Deep dive into income streams, employment-type volatility, essential vs. discretionary allocation, and net surplus waterfall.",
        ),
        st.Page(
            "app_pages/spending_behaviour.py",
            title="Spending behaviour",
            url_path="spending-behaviour",
            icon=":material/shopping_cart:",
            help="Category Pareto concentration, weekend vs. weekday uplift, payment rail affinity, seasonal spikes, and high-value transactions.",
        ),
    ],
    "Customer & lifecycle": [
        st.Page(
            "app_pages/customer_segmentation.py",
            title="Customer segmentation",
            url_path="customer-segmentation",
            icon=":material/groups:",
            help="Segment financial discipline scorecards, K-Means behavioral clustering with PCA projection, and feature adoption associations.",
        ),
        st.Page(
            "app_pages/savings_budget.py",
            title="Savings & budget analysis",
            url_path="savings-budget",
            icon=":material/savings:",
            help="Budget utilisation diagnostics, essential vs. discretionary overrun attribution, and declining savings rate early-warning watchlist.",
        ),
        st.Page(
            "app_pages/retention_cohorts.py",
            title="Retention & cohort analysis",
            url_path="retention-cohorts",
            icon=":material/trending_up:",
            help="2025 monthly acquisition cohort heatmap, lifecycle survival curves by segment and alert adoption, and MAU growth accounting.",
        ),
    ],
    "Strategy & governance": [
        st.Page(
            "app_pages/business_recommendations.py",
            title="Business recommendations",
            url_path="business-recommendations",
            icon=":material/lightbulb:",
            help="12 data-backed fintech findings with supporting metrics, correlation vs. causation caveats, interventions, and A/B test plans.",
        ),
        st.Page(
            "app_pages/data_quality_methodology.py",
            title="Data quality & methodology",
            url_path="data-quality-methodology",
            icon=":material/verified_user:",
            help="Synthetic dataset audit, quarantine ledger, genuine outlier vs. error triage, SQL query explorer, and KPI reconciliation.",
        ),
    ],
}

current_page = st.navigation(pages, position="sidebar")

# Sidebar global filter panel shared across all 8 pages
with st.sidebar:
    st.markdown("### FinSight Intelligence")
    st.caption("Personal Finance & Money Management Analytics · FY 2025")
    st.divider()

    st.markdown("**Global portfolio filters**")
    st.date_input(
        "Transaction date range",
        min_value=dt.date(2025, 1, 1),
        max_value=dt.date(2025, 12, 31),
        key="fs_date_range",
        help="Filters transactions, income records, and monthly budgets across all pages.",
    )
    st.multiselect(
        "Customer segments",
        options=ALL_SEGMENTS,
        key="fs_segments",
        placeholder="All 5 segments",
    )
    st.multiselect(
        "Expense categories",
        options=ALL_CATEGORIES,
        key="fs_categories",
        placeholder="All 10 categories",
    )
    st.multiselect(
        "Regions",
        options=ALL_REGIONS,
        key="fs_regions",
        placeholder="All 4 regions",
    )
    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        on_click=reset_global_filters,
        width="stretch",
    )
    st.divider()
    st.markdown("**Export deliverables**")
    render_excel_workbook_download(key="sidebar_dl_excel", width="stretch")
    st.caption("Data disclosure: 100% synthetic (seed=42). Verified against PostgreSQL SQL.")

# App-level header bar rendered once before active page script
st.title(current_page.title, icon=current_page.icon, anchor=False)
current_page.run()
