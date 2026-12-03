"""ETL Cleaning, Standardization, Outlier Triage, and Validation Pipeline for FinSight.

Reads intentionally messy raw synthetic CSVs from data/raw/, executes a transparent,
reproducible cleaning workflow, separates genuine high-value transactions from data
errors (never blindly removing outliers), validates referential integrity, and writes
production-ready relational tables to data/processed/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (
    ANALYSIS_END_DATE,
    ANALYSIS_START_DATE,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
)

CITY_CANONICAL_MAP = {
    "new york": ("New York", "Northeast"),
    "boston": ("Boston", "Northeast"),
    "philadelphia": ("Philadelphia", "Northeast"),
    "chicago": ("Chicago", "Midwest"),
    "minneapolis": ("Minneapolis", "Midwest"),
    "detroit": ("Detroit", "Midwest"),
    "austin": ("Austin", "South"),
    "atlanta": ("Atlanta", "South"),
    "miami": ("Miami", "South"),
    "san francisco": ("San Francisco", "West"),
    "san fransisco": ("San Francisco", "West"),  # common raw typo
    "seattle": ("Seattle", "West"),
    "denver": ("Denver", "West"),
}

PAYMENT_CANONICAL_MAP = {
    "credit card": "Credit Card",
    "credit_card": "Credit Card",
    "credit-card": "Credit Card",
    "debit card": "Debit Card",
    "debit_card": "Debit Card",
    "debit-card": "Debit Card",
    "bank transfer": "Bank Transfer",
    "bank_transfer": "Bank Transfer",
    "digital wallet": "Digital Wallet",
    "digital_wallet": "Digital Wallet",
    "auto-debit": "Auto-Debit",
    "auto debit": "Auto-Debit",
    "auto_debit": "Auto-Debit",
    "cash": "Cash",
}

INCOME_SOURCE_CANONICAL_MAP = {
    "primary salary": "Primary Salary",
    "salary": "Primary Salary",
    "bonus": "Bonus",
    "freelance & consulting": "Freelance & Consulting",
    "freelance": "Freelance & Consulting",
    "investment dividends": "Investment Dividends",
    "rental & side income": "Rental & Side Income",
}


def clean_customers(raw_cust: pd.DataFrame, valid_segments: set[str]) -> tuple[pd.DataFrame, dict]:
    """Clean and standardize customers table using segment-stratified imputation."""
    df = raw_cust.copy()
    audit: dict = {
        "raw_rows": int(len(df)),
        "exact_duplicates_removed": 0,
        "missing_before": {k: int(v) for k, v in df.isna().sum().items() if v > 0},
    }

    # 1. Deduplicate on primary key
    before = len(df)
    df = df.drop_duplicates(subset=["customer_id"], keep="first").reset_index(drop=True)
    audit["exact_duplicates_removed"] = int(before - len(df))

    # 2. Validate segment foreign key
    df = df[df["segment_id"].isin(valid_segments)].copy()

    # 3. Standardize city casing & typos, impute missing city from region mode
    raw_city_nonnull = df["city"].dropna().astype(str)
    normalized_city_key = raw_city_nonnull.str.strip().str.lower()
    city_changed = 0
    for idx, key in normalized_city_key.items():
        if key in CITY_CANONICAL_MAP:
            canon_city, canon_reg = CITY_CANONICAL_MAP[key]
            if df.at[idx, "city"] != canon_city:
                city_changed += 1
            df.at[idx, "city"] = canon_city
            df.at[idx, "region"] = canon_reg
    audit["city_standardized_count"] = int(city_changed)

    region_mode_city = df.groupby("region")["city"].agg(lambda s: s.mode().iloc[0] if not s.mode().empty else "New York").to_dict()
    miss_city_mask = df["city"].isna()
    df.loc[miss_city_mask, "city"] = df.loc[miss_city_mask, "region"].map(region_mode_city).fillna("New York")

    # 4. Segment-stratified median imputation for age and credit_score (preserves segment distributions)
    seg_age_medians = df.groupby("segment_id")["age"].median().round().to_dict()
    seg_cs_medians = df.groupby("segment_id")["credit_score"].median().round().to_dict()
    seg_emp_modes = df.groupby("segment_id")["employment_type"].agg(lambda s: s.mode().iloc[0]).to_dict()

    df["age"] = df["age"].fillna(df["segment_id"].map(seg_age_medians)).round().astype(int).clip(18, 90)
    df["credit_score"] = df["credit_score"].fillna(df["segment_id"].map(seg_cs_medians)).round().astype(int).clip(300, 850)
    df["employment_type"] = df["employment_type"].fillna(df["segment_id"].map(seg_emp_modes))

    # Recompute age_band cleanly after age imputation
    df["age_band"] = pd.cut(
        df["age"],
        bins=[17, 24, 34, 44, 54, 100],
        labels=["18-24", "25-34", "35-44", "45-54", "55+"],
    ).astype(str)

    # 5. Enforce clean date and numeric types
    df["signup_date"] = pd.to_datetime(df["signup_date"]).dt.strftime("%Y-%m-%d")
    df["signup_cohort"] = pd.to_datetime(df["signup_date"]).dt.strftime("%Y-%m")
    df["annual_income_declared"] = pd.to_numeric(df["annual_income_declared"]).round(2)
    df["has_budget_alerts_enabled"] = df["has_budget_alerts_enabled"].astype(bool)
    df["has_auto_savings_rule"] = df["has_auto_savings_rule"].astype(bool)
    df["is_synthetic"] = True

    audit["clean_rows"] = int(len(df))
    audit["missing_after"] = {k: int(v) for k, v in df.isna().sum().items() if v > 0}
    audit["imputation_methods"] = {
        "age": "Segment-stratified median (preserves demographic profiles across segments)",
        "credit_score": "Segment-stratified median (avoids distorting risk tiers)",
        "employment_type": "Segment-stratified mode",
        "city": "Region-stratified mode after trimming/typo canonicalization",
    }
    return df, audit


def clean_income(raw_inc: pd.DataFrame, valid_customers: set[str]) -> tuple[pd.DataFrame, dict]:
    """Clean and standardize income_records table."""
    df = raw_inc.copy()
    audit: dict = {
        "raw_rows": int(len(df)),
        "missing_before": {k: int(v) for k, v in df.isna().sum().items() if v > 0},
    }

    before = len(df)
    df = df.drop_duplicates(subset=["income_id"], keep="first").reset_index(drop=True)
    audit["exact_duplicates_removed"] = int(before - len(df))

    # Standardize income_source
    orig_src = df["income_source"].astype(str)
    mapped_src = orig_src.str.strip().str.lower().map(INCOME_SOURCE_CANONICAL_MAP).fillna(orig_src.str.strip())
    audit["income_source_standardized_count"] = int((orig_src != mapped_src).sum())
    df["income_source"] = mapped_src

    # Enforce valid customer FK and positive amounts
    df = df[df["customer_id"].isin(valid_customers)].copy()
    df["gross_amount"] = pd.to_numeric(df["gross_amount"], errors="coerce").round(2)
    df["tax_deducted"] = pd.to_numeric(df["tax_deducted"], errors="coerce").round(2)
    df["net_amount"] = pd.to_numeric(df["net_amount"], errors="coerce").round(2)
    df = df[(df["gross_amount"] > 0) & (df["net_amount"] > 0) & (df["tax_deducted"] >= 0)].copy()

    df["income_date"] = pd.to_datetime(df["income_date"]).dt.strftime("%Y-%m-%d")
    df["income_month"] = pd.to_datetime(df["income_date"]).dt.to_period("M").dt.to_timestamp().dt.strftime("%Y-%m-%d")
    df["is_recurring"] = df["is_recurring"].astype(bool)
    df["is_synthetic"] = True

    audit["clean_rows"] = int(len(df))
    audit["missing_after"] = {k: int(v) for k, v in df.isna().sum().items() if v > 0}
    return df, audit


def clean_budgets(
    raw_bdg: pd.DataFrame,
    valid_customers: set[str],
    customers_df: pd.DataFrame,
    segments_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict]:
    """Clean monthly_budgets and impute missing savings_target_amount using segment target savings rules."""
    df = raw_bdg.copy()
    audit: dict = {
        "raw_rows": int(len(df)),
        "missing_before": {k: int(v) for k, v in df.isna().sum().items() if v > 0},
    }

    before = len(df)
    df = df.drop_duplicates(subset=["budget_id"], keep="first")
    df = df.drop_duplicates(subset=["customer_id", "budget_month"], keep="first").reset_index(drop=True)
    audit["duplicates_removed"] = int(before - len(df))

    df = df[df["customer_id"].isin(valid_customers)].copy()
    df["budget_month"] = pd.to_datetime(df["budget_month"]).dt.to_period("M").dt.to_timestamp().dt.strftime("%Y-%m-%d")

    # Impute missing savings_target_amount via segment target savings ratio applied to implied monthly income
    cust_seg = customers_df.set_index("customer_id")["segment_id"]
    seg_rate = segments_df.set_index("segment_id")["target_savings_rate_pct"] / 100.0
    miss_mask = df["savings_target_amount"].isna()
    if miss_mask.any():
        rates = df.loc[miss_mask, "customer_id"].map(cust_seg).map(seg_rate).fillna(0.15)
        # Since total_budget_limit ~ income * (1 - r), implied savings_target ~ total_budget_limit * r / (1 - r)
        imputed = (df.loc[miss_mask, "total_budget_limit"] * (rates / (1.0 - rates))).round(2).clip(lower=100.0)
        df.loc[miss_mask, "savings_target_amount"] = imputed
    audit["savings_target_imputed_count"] = int(miss_mask.sum())

    for col in ["total_budget_limit", "essential_budget_limit", "discretionary_budget_limit", "savings_target_amount"]:
        df[col] = pd.to_numeric(df[col]).round(2)
    df["is_synthetic"] = True

    audit["clean_rows"] = int(len(df))
    audit["missing_after"] = {k: int(v) for k, v in df.isna().sum().items() if v > 0}
    return df, audit


def clean_transactions(
    raw_txn: pd.DataFrame,
    valid_customers: set[str],
    categories_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Clean transactions with strict separation of true data errors vs genuine high-value outliers."""
    df = raw_txn.copy()
    valid_categories = set(categories_df["category_id"])
    cat_legit_thresh = categories_df.set_index("category_id")["outlier_legit_threshold"].to_dict()
    cat_error_ceil = categories_df.set_index("category_id")["error_ceiling_amount"].to_dict()

    audit: dict = {
        "raw_rows": int(len(df)),
        "missing_before": {k: int(v) for k, v in df.isna().sum().items() if v > 0},
    }

    quarantine_frames: list[pd.DataFrame] = []

    def quarantine(mask: pd.Series, reason: str) -> None:
        nonlocal df
        bad = df[mask].copy()
        if not bad.empty:
            bad["quarantine_reason"] = reason
            quarantine_frames.append(bad)
            df = df[~mask].copy()
        audit[f"quarantined_{reason}"] = int(mask.sum())

    # 1. Exact duplicate transaction_id removal
    exact_dup_mask = df.duplicated(subset=["transaction_id"], keep="first")
    quarantine(exact_dup_mask, "exact_duplicate_id")

    # 2. Mixed date format parsing & date-range validation
    raw_date_str = df["transaction_date"].astype(str)
    mixed_fmt_count = int(raw_date_str.str.contains("/", regex=False).sum())
    audit["mixed_date_formats_standardized"] = mixed_fmt_count
    parsed_dates = pd.to_datetime(raw_date_str, format="mixed", errors="coerce")
    df["transaction_date_dt"] = parsed_dates

    bad_date_mask = (
        df["transaction_date_dt"].isna()
        | (df["transaction_date_dt"] < pd.Timestamp(ANALYSIS_START_DATE))
        | (df["transaction_date_dt"] > pd.Timestamp(ANALYSIS_END_DATE))
    )
    quarantine(bad_date_mask, "out_of_range_date")

    df["transaction_date"] = df["transaction_date_dt"].dt.strftime("%Y-%m-%d")
    # Repair timestamp date portion if needed
    ts_parsed = pd.to_datetime(df["transaction_timestamp"], format="mixed", errors="coerce")
    df["transaction_timestamp"] = ts_parsed.fillna(df["transaction_date_dt"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    df["is_weekend"] = (df["transaction_date_dt"].dt.day_of_week >= 5)
    df = df.drop(columns=["transaction_date_dt"])

    # 3. Referential integrity check (orphan customer_id or category_id)
    orphan_mask = (~df["customer_id"].isin(valid_customers)) | (~df["category_id"].isin(valid_categories))
    quarantine(orphan_mask, "orphan_foreign_key")

    # 4. Standardize payment_method & impute missing payment_method by category mode
    raw_pm = df["payment_method"]
    pm_nonnull = raw_pm.notna()
    norm_pm = raw_pm[pm_nonnull].astype(str).str.strip().str.lower().map(PAYMENT_CANONICAL_MAP)
    pm_std_changed = int((raw_pm[pm_nonnull].astype(str) != norm_pm.fillna(raw_pm[pm_nonnull])).sum())
    df.loc[pm_nonnull, "payment_method"] = norm_pm.fillna(raw_pm[pm_nonnull])
    audit["payment_method_standardized_count"] = pm_std_changed

    cat_pm_mode = df.groupby("category_id")["payment_method"].agg(lambda s: s.mode().iloc[0]).to_dict()
    miss_pm_mask = df["payment_method"].isna()
    df.loc[miss_pm_mask, "payment_method"] = df.loc[miss_pm_mask, "category_id"].map(cat_pm_mode).fillna("Debit Card")
    audit["payment_method_imputed_count"] = int(miss_pm_mask.sum())

    # 5. Impute missing merchant_name cleanly (explicit category-scoped label, preserving provenance)
    miss_merch_mask = df["merchant_name"].isna()
    df.loc[miss_merch_mask, "merchant_name"] = "Unclassified Merchant"
    audit["merchant_name_imputed_count"] = int(miss_merch_mask.sum())

    # 6. Numeric amount checks: separate TRUE DATA ERRORS from GENUINE HIGH-VALUE OUTLIERS
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").round(2)
    quarantine(df["amount"].isna() | (df["amount"] < 0), "negative_amount_error")
    quarantine(df["amount"] == 0, "zero_amount_error")

    # Category-specific hard implausibility ceiling (true decimal-shift / system errors)
    ceil_series = df["category_id"].map(cat_error_ceil)
    impossible_mask = df["amount"] > ceil_series
    quarantine(impossible_mask, "impossible_magnitude_error")

    # 7. Near-duplicate detection (payment gateway double-posts: identical customer, category, date, amount, merchant)
    # Keep first chronological occurrence; exclude "Unclassified Merchant" to avoid false positives
    known_merch = df["merchant_name"] != "Unclassified Merchant"
    near_dup_mask = known_merch & df.duplicated(
        subset=["customer_id", "category_id", "transaction_date", "amount", "merchant_name"],
        keep="first",
    )
    quarantine(near_dup_mask, "near_duplicate_gateway_post")

    # 8. Genuine high-value outlier identification (RETAINED, NOT REMOVED!)
    # Flag transactions exceeding category-specific domain legitimacy threshold (and <= hard ceiling)
    legit_thresh_series = df["category_id"].map(cat_legit_thresh)
    df["is_high_value_legit"] = df["amount"] >= legit_thresh_series

    # Re-sort cleanly, enforce canonical schema column order, and ensure booleans
    df["is_recurring"] = df["is_recurring"].astype(bool)
    df["is_weekend"] = df["is_weekend"].astype(bool)
    df["is_high_value_legit"] = df["is_high_value_legit"].astype(bool)
    df["is_synthetic"] = True
    canonical_cols = [
        "transaction_id",
        "customer_id",
        "category_id",
        "transaction_date",
        "transaction_timestamp",
        "amount",
        "payment_method",
        "merchant_name",
        "is_recurring",
        "is_weekend",
        "is_high_value_legit",
        "channel",
        "is_synthetic",
    ]
    df = df[canonical_cols].sort_values(["transaction_date", "transaction_timestamp", "transaction_id"]).reset_index(drop=True)

    quarantined_df = pd.concat(quarantine_frames, ignore_index=True) if quarantine_frames else pd.DataFrame()

    hv_by_cat = (
        df[df["is_high_value_legit"]]
        .merge(categories_df[["category_id", "category_name"]], on="category_id", how="left")
        .groupby("category_name")
        .agg(count=("transaction_id", "count"), mean_amount=("amount", "mean"), max_amount=("amount", "max"))
        .round(2)
        .to_dict(orient="index")
    )

    audit["clean_rows"] = int(len(df))
    audit["total_quarantined_rows"] = int(len(quarantined_df))
    audit["genuine_high_value_retained_count"] = int(df["is_high_value_legit"].sum())
    audit["genuine_high_value_retained_total_usd"] = round(float(df.loc[df["is_high_value_legit"], "amount"].sum()), 2)
    audit["genuine_high_value_by_category"] = hv_by_cat
    audit["missing_after"] = {k: int(v) for k, v in df.isna().sum().items() if v > 0}

    return df, quarantined_df, audit


def main() -> None:
    """Execute full ETL pipeline from data/raw to data/processed."""
    print("[FinSight ETL] Starting raw ingestion, cleaning, outlier triage, and validation...")

    segments_df = pd.read_csv(RAW_DATA_DIR / "raw_customer_segments.csv")
    categories_df = pd.read_csv(RAW_DATA_DIR / "raw_expense_categories.csv")
    raw_cust = pd.read_csv(RAW_DATA_DIR / "raw_customers.csv")
    raw_inc = pd.read_csv(RAW_DATA_DIR / "raw_income_records.csv")
    raw_bdg = pd.read_csv(RAW_DATA_DIR / "raw_monthly_budgets.csv")
    raw_txn = pd.read_csv(RAW_DATA_DIR / "raw_transactions.csv", low_memory=False)

    valid_segments = set(segments_df["segment_id"])
    clean_cust, cust_audit = clean_customers(raw_cust, valid_segments)
    valid_customers = set(clean_cust["customer_id"])

    clean_inc, inc_audit = clean_income(raw_inc, valid_customers)
    clean_bdg, bdg_audit = clean_budgets(raw_bdg, valid_customers, clean_cust, segments_df)
    clean_txn, quarantined_txn, txn_audit = clean_transactions(raw_txn, valid_customers, categories_df)

    # Save cleaned relational tables
    segments_df.to_csv(PROCESSED_DATA_DIR / "customer_segments.csv", index=False)
    categories_df.to_csv(PROCESSED_DATA_DIR / "expense_categories.csv", index=False)
    clean_cust.to_csv(PROCESSED_DATA_DIR / "customers.csv", index=False)
    clean_inc.to_csv(PROCESSED_DATA_DIR / "income_records.csv", index=False)
    clean_bdg.to_csv(PROCESSED_DATA_DIR / "monthly_budgets.csv", index=False)
    clean_txn.to_csv(PROCESSED_DATA_DIR / "transactions.csv", index=False)
    quarantined_txn.to_csv(PROCESSED_DATA_DIR / "quarantined_transactions.csv", index=False)

    # Referential integrity validation
    ri_checks = {
        "customers_to_segments_valid": bool(clean_cust["segment_id"].isin(segments_df["segment_id"]).all()),
        "income_to_customers_valid": bool(clean_inc["customer_id"].isin(clean_cust["customer_id"]).all()),
        "budgets_to_customers_valid": bool(clean_bdg["customer_id"].isin(clean_cust["customer_id"]).all()),
        "transactions_to_customers_valid": bool(clean_txn["customer_id"].isin(clean_cust["customer_id"]).all()),
        "transactions_to_categories_valid": bool(clean_txn["category_id"].isin(categories_df["category_id"]).all()),
        "pk_customers_unique": bool(clean_cust["customer_id"].is_unique),
        "pk_transactions_unique": bool(clean_txn["transaction_id"].is_unique),
        "pk_income_unique": bool(clean_inc["income_id"].is_unique),
        "pk_budgets_unique": bool(clean_bdg["budget_id"].is_unique),
        "uq_budget_customer_month": bool(not clean_bdg.duplicated(subset=["customer_id", "budget_month"]).any()),
    }

    report = {
        "is_synthetic": True,
        "pipeline_status": "PASSED" if all(ri_checks.values()) else "FAILED",
        "referential_integrity_checks": ri_checks,
        "tables": {
            "customer_segments": {"raw_rows": int(len(segments_df)), "clean_rows": int(len(segments_df))},
            "expense_categories": {"raw_rows": int(len(categories_df)), "clean_rows": int(len(categories_df))},
            "customers": cust_audit,
            "income_records": inc_audit,
            "monthly_budgets": bdg_audit,
            "transactions": txn_audit,
        },
    }

    with open(PROCESSED_DATA_DIR / "data_quality_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"[FinSight ETL] Pipeline status: {report['pipeline_status']}")
    print(f"  - customers: {cust_audit['raw_rows']:,} -> {cust_audit['clean_rows']:,}")
    print(f"  - income_records: {inc_audit['raw_rows']:,} -> {inc_audit['clean_rows']:,}")
    print(f"  - monthly_budgets: {bdg_audit['raw_rows']:,} -> {bdg_audit['clean_rows']:,}")
    print(
        f"  - transactions: {txn_audit['raw_rows']:,} -> {txn_audit['clean_rows']:,} "
        f"(quarantined errors/dups: {txn_audit['total_quarantined_rows']:,}; "
        f"retained genuine high-value outliers: {txn_audit['genuine_high_value_retained_count']:,})"
    )


if __name__ == "__main__":
    main()
