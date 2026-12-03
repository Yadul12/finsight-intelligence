"""Core Financial KPI Engine for FinSight (Reconciled 1:1 with SQL & Power BI DAX)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import PROCESSED_DATA_DIR


def load_processed_tables() -> dict[str, pd.DataFrame]:
    """Load all 6 cleaned relational tables with proper dtypes."""
    segments = pd.read_csv(PROCESSED_DATA_DIR / "customer_segments.csv")
    categories = pd.read_csv(PROCESSED_DATA_DIR / "expense_categories.csv")
    customers = pd.read_csv(PROCESSED_DATA_DIR / "customers.csv", parse_dates=["signup_date"])
    income = pd.read_csv(PROCESSED_DATA_DIR / "income_records.csv", parse_dates=["income_date", "income_month"])
    budgets = pd.read_csv(PROCESSED_DATA_DIR / "monthly_budgets.csv", parse_dates=["budget_month"])
    txns = pd.read_csv(
        PROCESSED_DATA_DIR / "transactions.csv",
        parse_dates=["transaction_date", "transaction_timestamp"],
    )
    txns["transaction_month"] = txns["transaction_date"].dt.to_period("M").dt.to_timestamp()
    return {
        "customer_segments": segments,
        "expense_categories": categories,
        "customers": customers,
        "income_records": income,
        "monthly_budgets": budgets,
        "transactions": txns,
    }


def apply_filters(
    tables: dict[str, pd.DataFrame],
    start_date: pd.Timestamp | None = None,
    end_date: pd.Timestamp | None = None,
    segment_names: list[str] | None = None,
    category_names: list[str] | None = None,
    regions: list[str] | None = None,
) -> dict[str, pd.DataFrame]:
    """Apply consistent date, segment, region, and category filters across all relational tables."""
    segments = tables["customer_segments"]
    categories = tables["expense_categories"]
    customers = tables["customers"].merge(
        segments[["segment_id", "segment_name", "income_tier", "target_savings_rate_pct", "risk_profile"]],
        on="segment_id",
        how="left",
    )

    if segment_names:
        customers = customers[customers["segment_name"].isin(segment_names)]
    if regions:
        customers = customers[customers["region"].isin(regions)]

    valid_cust_ids = set(customers["customer_id"])

    income = tables["income_records"]
    income = income[income["customer_id"].isin(valid_cust_ids)]
    if start_date is not None:
        income = income[income["income_date"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        income = income[income["income_date"] <= pd.Timestamp(end_date)]

    budgets = tables["monthly_budgets"]
    budgets = budgets[budgets["customer_id"].isin(valid_cust_ids)]
    if start_date is not None:
        start_month = pd.Timestamp(start_date).to_period("M").to_timestamp()
        budgets = budgets[budgets["budget_month"] >= start_month]
    if end_date is not None:
        end_month = pd.Timestamp(end_date).to_period("M").to_timestamp()
        budgets = budgets[budgets["budget_month"] <= end_month]

    txns = tables["transactions"].merge(
        categories[["category_id", "category_name", "category_group", "is_essential"]],
        on="category_id",
        how="left",
    )
    txns = txns[txns["customer_id"].isin(valid_cust_ids)]
    if start_date is not None:
        txns = txns[txns["transaction_date"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        txns = txns[txns["transaction_date"] <= pd.Timestamp(end_date)]
    if category_names:
        txns = txns[txns["category_name"].isin(category_names)]

    txns = txns.merge(
        customers[["customer_id", "segment_id", "segment_name", "region", "city", "age_band", "has_budget_alerts_enabled", "has_auto_savings_rule"]],
        on="customer_id",
        how="left",
    )

    return {
        "customer_segments": segments,
        "expense_categories": categories,
        "customers": customers,
        "income_records": income,
        "monthly_budgets": budgets,
        "transactions": txns,
    }


def build_customer_monthly_summary(filtered: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Replicate sql vw_customer_monthly_summary exactly in Pandas."""
    inc = (
        filtered["income_records"]
        .groupby(["customer_id", "income_month"], as_index=False)
        .agg(total_gross_income=("gross_amount", "sum"), total_net_income=("net_amount", "sum"))
        .rename(columns={"income_month": "summary_month"})
    )
    txns = filtered["transactions"]
    if txns.empty:
        exp = pd.DataFrame(
            columns=["customer_id", "summary_month", "txn_count", "total_spend", "essential_spend", "discretionary_spend"]
        )
    else:
        exp = (
            txns.assign(
                essential_amt=np.where(txns["is_essential"], txns["amount"], 0.0),
                discretionary_amt=np.where(~txns["is_essential"], txns["amount"], 0.0),
            )
            .groupby(["customer_id", "transaction_month"], as_index=False)
            .agg(
                txn_count=("transaction_id", "count"),
                total_spend=("amount", "sum"),
                essential_spend=("essential_amt", "sum"),
                discretionary_spend=("discretionary_amt", "sum"),
            )
            .rename(columns={"transaction_month": "summary_month"})
        )

    merged = pd.merge(inc, exp, on=["customer_id", "summary_month"], how="outer")
    for col in ["total_gross_income", "total_net_income", "txn_count", "total_spend", "essential_spend", "discretionary_spend"]:
        merged[col] = merged[col].fillna(0.0)
    merged["txn_count"] = merged["txn_count"].astype(int)
    merged["net_savings"] = merged["total_net_income"] - merged["total_spend"]
    merged["savings_rate_pct"] = np.where(
        merged["total_net_income"] > 0,
        (merged["net_savings"] / merged["total_net_income"]) * 100.0,
        np.nan,
    )

    merged = merged.merge(
        filtered["customers"][["customer_id", "segment_id", "segment_name", "region", "has_budget_alerts_enabled", "has_auto_savings_rule"]],
        on="customer_id",
        how="inner",
    )
    merged = merged.merge(
        filtered["monthly_budgets"].rename(columns={"budget_month": "summary_month"}),
        on=["customer_id", "summary_month"],
        how="left",
    )
    merged["budget_utilisation_pct"] = np.where(
        merged["total_budget_limit"].notna() & (merged["total_budget_limit"] > 0),
        (merged["total_spend"] / merged["total_budget_limit"]) * 100.0,
        np.nan,
    )
    return merged


def compute_executive_kpis(filtered: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Compute all 10 mandatory executive KPIs matching sql/03_kpi_validation.sql."""
    txns = filtered["transactions"]
    inc = filtered["income_records"]
    custs = filtered["customers"]

    total_income = float(inc["net_amount"].sum()) if not inc.empty else 0.0
    total_exp = float(txns["amount"].sum()) if not txns.empty else 0.0
    total_savings = total_income - total_exp
    savings_rate_pct = (total_savings / total_income * 100.0) if total_income > 0 else 0.0
    total_txns = int(len(txns))
    avg_txn = float(txns["amount"].mean()) if total_txns > 0 else 0.0

    # Monthly spend & active customers
    if not txns.empty:
        m_agg = (
            txns.groupby("transaction_month", as_index=False)
            .agg(month_spend=("amount", "sum"), mac=("customer_id", "nunique"))
            .sort_values("transaction_month")
        )
        m_agg["mom_growth_pct"] = m_agg["month_spend"].pct_change() * 100.0
        avg_mom = float(m_agg["mom_growth_pct"].dropna().mean()) if m_agg["mom_growth_pct"].notna().any() else 0.0
        avg_mac = float(m_agg["mac"].mean())
        latest_mac = int(m_agg["mac"].iloc[-1])
    else:
        avg_mom = 0.0
        avg_mac = 0.0
        latest_mac = 0

    # Budget utilisation
    cms = build_customer_monthly_summary(filtered)
    budgeted = cms[cms["total_budget_limit"].notna() & (cms["total_budget_limit"] > 0)]
    avg_budget_util = float(budgeted["budget_utilisation_pct"].mean()) if not budgeted.empty else 0.0
    weighted_budget_util = (
        float(budgeted["total_spend"].sum() / budgeted["total_budget_limit"].sum() * 100.0)
        if not budgeted.empty and budgeted["total_budget_limit"].sum() > 0
        else 0.0
    )

    # Month-1 Cohort Retention (2025 Jan-Nov cohorts)
    c25 = custs[(custs["signup_date"] >= "2025-01-01") & (custs["signup_date"] <= "2025-11-30")].copy()
    if not c25.empty and not txns.empty:
        c25["cohort_month"] = c25["signup_date"].dt.to_period("M").dt.to_timestamp()
        ct = txns[["customer_id", "transaction_month"]].drop_duplicates().merge(
            c25[["customer_id", "cohort_month"]], on="customer_id", how="inner"
        )
        ct["offset"] = (
            (ct["transaction_month"].dt.year - ct["cohort_month"].dt.year) * 12
            + (ct["transaction_month"].dt.month - ct["cohort_month"].dt.month)
        )
        m0 = ct[ct["offset"] == 0].groupby("cohort_month")["customer_id"].nunique()
        m1 = ct[ct["offset"] == 1].groupby("cohort_month")["customer_id"].nunique().reindex(m0.index, fill_value=0)
        m1_ret = float(m1.sum() / m0.sum() * 100.0) if m0.sum() > 0 else 0.0
    else:
        m1_ret = 0.0

    return {
        "total_income": round(total_income, 2),
        "total_expenditure": round(total_exp, 2),
        "total_savings": round(total_savings, 2),
        "savings_rate_pct": round(savings_rate_pct, 2),
        "total_transactions": total_txns,
        "avg_transaction_value": round(avg_txn, 2),
        "avg_monthly_spending_growth_pct": round(avg_mom, 2),
        "avg_monthly_active_customers": round(avg_mac, 1),
        "latest_monthly_active_customers": latest_mac,
        "m1_customer_retention_pct": round(m1_ret, 2),
        "avg_budget_utilisation_pct": round(avg_budget_util, 2),
        "weighted_budget_utilisation_pct": round(weighted_budget_util, 2),
        "unique_active_customers": int(txns["customer_id"].nunique()) if not txns.empty else 0,
        "registered_customers": int(len(custs)),
    }


def compute_monthly_series(filtered: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Compute 12-month time series for Executive Overview & Income/Expense pages."""
    inc = (
        filtered["income_records"]
        .groupby("income_month", as_index=False)
        .agg(total_income=("net_amount", "sum"), gross_income=("gross_amount", "sum"))
        .rename(columns={"income_month": "month_start"})
    )
    txns = filtered["transactions"]
    if txns.empty:
        return pd.DataFrame()
    exp = (
        txns.assign(
            essential_spend=np.where(txns["is_essential"], txns["amount"], 0.0),
            discretionary_spend=np.where(txns["category_group"] == "Discretionary", txns["amount"], 0.0),
            investment_spend=np.where(txns["category_group"] == "Financial Investment", txns["amount"], 0.0),
        )
        .groupby("transaction_month", as_index=False)
        .agg(
            total_expenditure=("amount", "sum"),
            essential_spend=("essential_spend", "sum"),
            discretionary_spend=("discretionary_spend", "sum"),
            investment_spend=("investment_spend", "sum"),
            txn_count=("transaction_id", "count"),
            active_customers=("customer_id", "nunique"),
            avg_txn_value=("amount", "mean"),
        )
        .rename(columns={"transaction_month": "month_start"})
    )
    df = pd.merge(inc, exp, on="month_start", how="outer").sort_values("month_start").fillna(0.0)
    df["net_savings"] = df["total_income"] - df["total_expenditure"]
    df["savings_rate_pct"] = np.where(df["total_income"] > 0, df["net_savings"] / df["total_income"] * 100.0, 0.0)
    df["spend_mom_growth_pct"] = df["total_expenditure"].pct_change() * 100.0
    df["income_mom_growth_pct"] = df["total_income"].pct_change() * 100.0
    df["ytd_income"] = df["total_income"].cumsum()
    df["ytd_spend"] = df["total_expenditure"].cumsum()
    df["ytd_savings"] = df["net_savings"].cumsum()
    df["month_label"] = df["month_start"].dt.strftime("%b %Y")
    return df.reset_index(drop=True)
