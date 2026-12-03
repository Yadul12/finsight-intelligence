"""Power BI Star Schema Exporter for FinSight Intelligence Platform.

Transforms normalized 3NF relational tables from data/processed/ into a clean
Kimball star schema ready for direct import into Power BI Desktop:
- Dimensions: dim_date, dim_customer, dim_segment, dim_category, dim_payment_method
- Facts: fact_transactions, fact_income, fact_budgets
"""

from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import ANALYSIS_END_DATE, ANALYSIS_START_DATE, POWERBI_DATA_DIR, PROCESSED_DATA_DIR


def build_dim_date(start: str = "2024-01-01", end: str = ANALYSIS_END_DATE) -> pd.DataFrame:
    """Create a complete contiguous Calendar Date dimension covering signup and analysis periods."""
    dates = pd.date_range(start=start, end=end, freq="D")
    df = pd.DataFrame({"date": dates})
    df["date_key"] = df["date"].dt.strftime("%Y%m%d").astype(int)
    df["full_date"] = df["date"].dt.strftime("%Y-%m-%d")
    df["year"] = df["date"].dt.year
    df["quarter_num"] = df["date"].dt.quarter
    df["quarter_label"] = "Q" + df["quarter_num"].astype(str) + " " + df["year"].astype(str)
    df["month_num"] = df["date"].dt.month
    df["month_name"] = df["date"].dt.strftime("%B")
    df["month_short"] = df["date"].dt.strftime("%b")
    df["year_month"] = df["date"].dt.strftime("%Y-%m")
    df["year_month_sort"] = df["year"] * 100 + df["month_num"]
    df["month_start_date"] = df["date"].dt.to_period("M").dt.to_timestamp().dt.strftime("%Y-%m-%d")
    df["week_of_year"] = df["date"].dt.isocalendar().week.astype(int)
    df["day_of_month"] = df["date"].dt.day
    df["day_of_week_num"] = df["date"].dt.day_of_week + 1  # 1=Mon .. 7=Sun
    df["day_name"] = df["date"].dt.strftime("%A")
    df["is_weekend"] = df["date"].dt.day_of_week >= 5
    df["is_analysis_period"] = (df["date"] >= pd.Timestamp(ANALYSIS_START_DATE)) & (
        df["date"] <= pd.Timestamp(ANALYSIS_END_DATE)
    )
    return df.drop(columns=["date"])


def main() -> None:
    """Export star-schema Power BI CSVs into data/powerbi/."""
    print("[FinSight Power BI] Exporting star-schema datasets...")

    segments = pd.read_csv(PROCESSED_DATA_DIR / "customer_segments.csv")
    categories = pd.read_csv(PROCESSED_DATA_DIR / "expense_categories.csv")
    customers = pd.read_csv(PROCESSED_DATA_DIR / "customers.csv")
    income = pd.read_csv(PROCESSED_DATA_DIR / "income_records.csv")
    budgets = pd.read_csv(PROCESSED_DATA_DIR / "monthly_budgets.csv")
    txns = pd.read_csv(PROCESSED_DATA_DIR / "transactions.csv")

    # 1. dim_date
    dim_date = build_dim_date()
    dim_date.to_csv(POWERBI_DATA_DIR / "dim_date.csv", index=False)

    # 2. dim_segment
    segments.to_csv(POWERBI_DATA_DIR / "dim_segment.csv", index=False)

    # 3. dim_category
    categories.to_csv(POWERBI_DATA_DIR / "dim_category.csv", index=False)

    # 4. dim_customer (enriched with signup_date_key and cohort label)
    dim_customer = customers.copy()
    dim_customer["signup_date_key"] = pd.to_datetime(dim_customer["signup_date"]).dt.strftime("%Y%m%d").astype(int)
    dim_customer["tenure_group"] = dim_customer["signup_date"].apply(
        lambda d: "Existing (2024)" if str(d).startswith("2024") else "New Acquisition (2025)"
    )
    dim_customer.to_csv(POWERBI_DATA_DIR / "dim_customer.csv", index=False)

    # 5. dim_payment_method
    pms = sorted(txns["payment_method"].unique())
    pm_type = {
        "Credit Card": "Credit Line",
        "Debit Card": "Direct Deposit Account",
        "Bank Transfer": "Direct Deposit Account",
        "Auto-Debit": "Automated Recurring",
        "Digital Wallet": "Digital / Mobile",
        "Cash": "Physical Cash",
    }
    dim_pm = pd.DataFrame(
        {
            "payment_method_id": [f"PM-{i:02d}" for i in range(1, len(pms) + 1)],
            "payment_method": pms,
            "payment_rail_group": [pm_type.get(p, "Other") for p in pms],
        }
    )
    dim_pm.to_csv(POWERBI_DATA_DIR / "dim_payment_method.csv", index=False)
    pm_lookup = dict(zip(dim_pm["payment_method"], dim_pm["payment_method_id"]))

    # 6. fact_transactions
    fact_txns = txns.copy()
    fact_txns["date_key"] = pd.to_datetime(fact_txns["transaction_date"]).dt.strftime("%Y%m%d").astype(int)
    fact_txns["month_date_key"] = (
        pd.to_datetime(fact_txns["transaction_date"]).dt.to_period("M").dt.to_timestamp().dt.strftime("%Y%m%d").astype(int)
    )
    fact_txns["payment_method_id"] = fact_txns["payment_method"].map(pm_lookup)
    fact_txns = fact_txns.merge(customers[["customer_id", "segment_id"]], on="customer_id", how="left")
    fact_txns.to_csv(POWERBI_DATA_DIR / "fact_transactions.csv", index=False)

    # 7. fact_income
    fact_income = income.copy()
    fact_income["date_key"] = pd.to_datetime(fact_income["income_date"]).dt.strftime("%Y%m%d").astype(int)
    fact_income["month_date_key"] = pd.to_datetime(fact_income["income_month"]).dt.strftime("%Y%m%d").astype(int)
    fact_income = fact_income.merge(customers[["customer_id", "segment_id"]], on="customer_id", how="left")
    fact_income.to_csv(POWERBI_DATA_DIR / "fact_income.csv", index=False)

    # 8. fact_budgets
    fact_budgets = budgets.copy()
    fact_budgets["date_key"] = pd.to_datetime(fact_budgets["budget_month"]).dt.strftime("%Y%m%d").astype(int)
    fact_budgets = fact_budgets.merge(customers[["customer_id", "segment_id"]], on="customer_id", how="left")
    fact_budgets.to_csv(POWERBI_DATA_DIR / "fact_budgets.csv", index=False)

    for fname in [
        "dim_date.csv",
        "dim_segment.csv",
        "dim_category.csv",
        "dim_customer.csv",
        "dim_payment_method.csv",
        "fact_transactions.csv",
        "fact_income.csv",
        "fact_budgets.csv",
    ]:
        p = POWERBI_DATA_DIR / fname
        rows = sum(1 for _ in open(p, encoding="utf-8")) - 1
        print(f"  - {fname}: {rows:,} rows")


if __name__ == "__main__":
    main()
