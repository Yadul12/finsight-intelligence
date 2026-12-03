"""Cohort Retention, Growth Accounting & Declining Savings Rate Analytics."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_cohort_retention_matrix(
    customers: pd.DataFrame,
    transactions: pd.DataFrame,
    cohort_year: int = 2025,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (retention_pct_matrix, active_counts_matrix, cohort_sizes_df) for acquisition cohorts."""
    c_sub = customers[customers["signup_date"].dt.year == cohort_year].copy()
    if c_sub.empty or transactions.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    c_sub["cohort_month"] = c_sub["signup_date"].dt.to_period("M").dt.to_timestamp()
    ct = (
        transactions[["customer_id", "transaction_month"]]
        .drop_duplicates()
        .merge(c_sub[["customer_id", "cohort_month"]], on="customer_id", how="inner")
    )
    ct["month_offset"] = (
        (ct["transaction_month"].dt.year - ct["cohort_month"].dt.year) * 12
        + (ct["transaction_month"].dt.month - ct["cohort_month"].dt.month)
    )
    ct = ct[ct["month_offset"] >= 0]

    counts = (
        ct.groupby(["cohort_month", "month_offset"])["customer_id"]
        .nunique()
        .unstack(fill_value=np.nan)
        .sort_index()
    )
    cohort_sizes = counts[0].rename("cohort_size").to_frame()
    retention_pct = counts.div(counts[0], axis=0) * 100.0

    # Mask unobserved future months (beyond Dec 2025) as NaN instead of 0%
    max_month = transactions["transaction_month"].max()
    for c_month in retention_pct.index:
        max_valid_offset = (max_month.year - c_month.year) * 12 + (max_month.month - c_month.month)
        for col in retention_pct.columns:
            if col > max_valid_offset:
                retention_pct.loc[c_month, col] = np.nan
                counts.loc[c_month, col] = np.nan

    retention_pct.index = retention_pct.index.strftime("%Y-%m")
    counts.index = counts.index.strftime("%Y-%m")
    cohort_sizes.index = cohort_sizes.index.strftime("%Y-%m")
    return retention_pct.round(1), counts, cohort_sizes


def compute_retention_curves_by_group(
    customers: pd.DataFrame,
    transactions: pd.DataFrame,
    group_col: str = "segment_name",
) -> pd.DataFrame:
    """Compute eligible-cohort retention curves (Month 0..9) grouped by segment or feature adoption."""
    c_sub = customers[customers["signup_date"].dt.year == 2025].copy()
    if c_sub.empty or transactions.empty:
        return pd.DataFrame()

    c_sub["cohort_month"] = c_sub["signup_date"].dt.to_period("M").dt.to_timestamp()
    max_month = transactions["transaction_month"].max()
    c_sub["max_obs_offset"] = (max_month.year - c_sub["cohort_month"].dt.year) * 12 + (
        max_month.month - c_sub["cohort_month"].dt.month
    )

    ct = (
        transactions[["customer_id", "transaction_month"]]
        .drop_duplicates()
        .merge(c_sub[["customer_id", group_col, "cohort_month"]], on="customer_id", how="inner")
    )
    ct["month_offset"] = (
        (ct["transaction_month"].dt.year - ct["cohort_month"].dt.year) * 12
        + (ct["transaction_month"].dt.month - ct["cohort_month"].dt.month)
    )

    rows = []
    for offset in range(0, 10):
        elig = c_sub[c_sub["max_obs_offset"] >= offset].groupby(group_col)["customer_id"].nunique()
        act = ct[ct["month_offset"] == offset].groupby(group_col)["customer_id"].nunique()
        for grp, elig_n in elig.items():
            act_n = int(act.get(grp, 0))
            rows.append(
                {
                    group_col: grp,
                    "month_offset": offset,
                    "eligible_users": int(elig_n),
                    "active_users": act_n,
                    "retention_pct": round(act_n / elig_n * 100.0, 2) if elig_n > 0 else 0.0,
                }
            )
    return pd.DataFrame(rows)


def compute_mau_growth_accounting(customers: pd.DataFrame, transactions: pd.DataFrame) -> pd.DataFrame:
    """Decompose Monthly Active Customers into New, Retained, Reactivated, and Churned Next Month."""
    if transactions.empty:
        return pd.DataFrame()

    cm = transactions[["customer_id", "transaction_month"]].drop_duplicates().sort_values(["customer_id", "transaction_month"])
    c_sign = customers[["customer_id", "signup_date"]].copy()
    c_sign["signup_month"] = c_sign["signup_date"].dt.to_period("M").dt.to_timestamp()
    cm = cm.merge(c_sign[["customer_id", "signup_month"]], on="customer_id", how="inner")

    cm["prev_month"] = cm.groupby("customer_id")["transaction_month"].shift(1)
    cm["next_month"] = cm.groupby("customer_id")["transaction_month"].shift(-1)

    prev_diff = (cm["transaction_month"].dt.year - cm["prev_month"].dt.year) * 12 + (
        cm["transaction_month"].dt.month - cm["prev_month"].dt.month
    )
    next_diff = (cm["next_month"].dt.year - cm["transaction_month"].dt.year) * 12 + (
        cm["next_month"].dt.month - cm["transaction_month"].dt.month
    )
    max_m = cm["transaction_month"].max()

    cm["is_new"] = cm["transaction_month"] == cm["signup_month"]
    cm["is_retained"] = (~cm["is_new"]) & (prev_diff == 1)
    cm["is_reactivated"] = (~cm["is_new"]) & (~cm["is_retained"])
    cm["churned_next"] = (cm["transaction_month"] < max_m) & (next_diff != 1)
    cm["retained_next"] = (cm["transaction_month"] < max_m) & (next_diff == 1)

    out = (
        cm.groupby("transaction_month", as_index=False)
        .agg(
            total_mau=("customer_id", "count"),
            new_users=("is_new", "sum"),
            retained_users=("is_retained", "sum"),
            reactivated_users=("is_reactivated", "sum"),
            churned_next_month=("churned_next", "sum"),
            retained_next_month=("retained_next", "sum"),
        )
        .sort_values("transaction_month")
    )
    out["repeat_retention_pct"] = np.where(
        out["transaction_month"] < max_m,
        (out["retained_next_month"] / out["total_mau"] * 100.0).round(2),
        np.nan,
    )
    out["month_label"] = out["transaction_month"].dt.strftime("%b %Y")
    return out


def detect_declining_savings_customers(cms: pd.DataFrame) -> pd.DataFrame:
    """Identify customers with multi-month declining savings rates and quantify H1 vs H2 erosion."""
    if cms.empty:
        return pd.DataFrame()

    df = cms[cms["savings_rate_pct"].notna()].sort_values(["customer_id", "summary_month"]).copy()
    df["prev1_sr"] = df.groupby("customer_id")["savings_rate_pct"].shift(1)
    df["prev2_sr"] = df.groupby("customer_id")["savings_rate_pct"].shift(2)
    df["rolling_3m_sr"] = df.groupby("customer_id")["savings_rate_pct"].transform(
        lambda s: s.rolling(3, min_periods=1).mean()
    )
    df["is_consec_drop"] = (df["savings_rate_pct"] < df["prev1_sr"]) & (df["prev1_sr"] < df["prev2_sr"])
    df["is_h1"] = df["summary_month"].dt.month <= 6

    cust = (
        df.groupby(["customer_id", "segment_name"], as_index=False)
        .agg(
            active_months=("summary_month", "count"),
            overall_avg_sr=("savings_rate_pct", "mean"),
            latest_sr=("savings_rate_pct", "last"),
            latest_rolling_3m_sr=("rolling_3m_sr", "last"),
            consec_drop_events=("is_consec_drop", "sum"),
            avg_budget_util=("budget_utilisation_pct", "mean"),
            total_income=("total_net_income", "sum"),
            total_spend=("total_spend", "sum"),
        )
    )
    cust = cust[cust["active_months"] >= 4].copy()
    cust["sr_shift_pp"] = cust["latest_rolling_3m_sr"] - cust["overall_avg_sr"]
    cust["is_declining_gt_5pp"] = cust["sr_shift_pp"] <= -5.0
    cust["erosion_severity"] = np.where(
        cust["sr_shift_pp"] <= -10.0,
        "Severe Erosion (<= -10 pp)",
        np.where(
            cust["sr_shift_pp"] <= -5.0,
            "Moderate Erosion (-10 to -5 pp)",
            np.where(cust["sr_shift_pp"] >= 5.0, "Improving (+5 pp)", "Stable"),
        ),
    )
    return cust.sort_values("sr_shift_pp").reset_index(drop=True)
