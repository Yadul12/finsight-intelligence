# FinSight — Enterprise Data Dictionary

> **Dataset Provenance:** All tables below contain **synthetic financial data** generated deterministically (`seed=42`, `is_synthetic=TRUE`) spanning **FY 2025 (2025-01-01 to 2025-12-31)** with 2024 tenure onboarding dates.

---

## 1. `customer_segments` (5 rows)
| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `segment_id` | `VARCHAR(16)` | PK | Unique segment identifier (`SEG-01` .. `SEG-05`) |
| `segment_name` | `VARCHAR(80)` | UNIQUE, NOT NULL | Business segment label (e.g., `Affluent Wealth Builders`, `Cash-Flow Stretched`) |
| `description` | `TEXT` | NOT NULL | Behavioral and financial profile summary |
| `income_tier` | `VARCHAR(32)` | CHECK | Ordinal tier (`Low`, `Lower-Middle`, `Middle`, `Upper-Middle`, `High`) |
| `target_savings_rate_pct` | `NUMERIC(5,2)` | CHECK 0–100 | Segment benchmark savings rate percentage |
| `risk_profile` | `VARCHAR(20)` | CHECK | Cash-flow distress risk classification (`Low`, `Moderate`, `Elevated`, `High`) |
| `is_synthetic` | `BOOLEAN` | DEFAULT TRUE | Explicit synthetic dataset lineage flag |

## 2. `expense_categories` (10 rows)
| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `category_id` | `VARCHAR(16)` | PK | Unique category code (`CAT-01` .. `CAT-10`) |
| `category_name` | `VARCHAR(80)` | UNIQUE, NOT NULL | Standardized spending category name |
| `category_group` | `VARCHAR(32)` | CHECK | `Essential`, `Discretionary`, or `Financial Investment` |
| `is_essential` | `BOOLEAN` | NOT NULL | `TRUE` for essential household obligations (Housing, Groceries, Utilities, Transport, Healthcare) |
| `typical_monthly_budget_pct` | `NUMERIC(5,2)` | CHECK 0–100 | Indicative share of typical monthly household budget |
| `outlier_legit_threshold` | `NUMERIC(10,2)` | CHECK > 0 | Domain threshold flagging validated high-value legitimate transactions |
| `error_ceiling_amount` | `NUMERIC(12,2)` | CHECK > threshold | Hard implausibility ceiling above which raw amounts are quarantined as data errors |
| `is_synthetic` | `BOOLEAN` | DEFAULT TRUE | Explicit synthetic dataset lineage flag |

## 3. `customers` (10,000 rows)
| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `customer_id` | `VARCHAR(20)` | PK | Unique customer identifier (`CUST-00001` .. `CUST-10000`) |
| `full_name` | `VARCHAR(120)` | NOT NULL | Synthetic customer name |
| `age` | `INTEGER` | CHECK 18–90 | Customer age in years (raw missing values imputed by segment median) |
| `age_band` | `VARCHAR(16)` | CHECK | Demographic cohort (`18-24`, `25-34`, `35-44`, `45-54`, `55+`) |
| `gender` | `VARCHAR(20)` | NOT NULL | Self-reported gender category |
| `city` | `VARCHAR(64)` | NOT NULL | Standardized US metro city (typos & casing canonicalized during ETL) |
| `region` | `VARCHAR(32)` | CHECK | US Census region (`Northeast`, `Midwest`, `South`, `West`) |
| `employment_type` | `VARCHAR(32)` | NOT NULL | `Salaried`, `Self-Employed`, `Freelance`, `Executive`, `Part-Time` |
| `segment_id` | `VARCHAR(16)` | FK -> `customer_segments` | Assigned onboarding financial segment |
| `signup_date` | `DATE` | NOT NULL | Account creation date (`2024-01-01` to `2025-12-28`) |
| `signup_cohort` | `VARCHAR(7)` | NOT NULL | `YYYY-MM` acquisition cohort key |
| `credit_score` | `INTEGER` | CHECK 300–850 | Credit bureau score (raw nulls imputed by segment median) |
| `annual_income_declared` | `NUMERIC(12,2)` | CHECK > 0 | Self-declared gross annual income at onboarding (USD) |
| `has_budget_alerts_enabled` | `BOOLEAN` | NOT NULL | Whether customer enabled automated budget threshold alerts |
| `has_auto_savings_rule` | `BOOLEAN` | NOT NULL | Whether customer enabled automated payday savings transfers |
| `account_status` | `VARCHAR(20)` | CHECK | End-of-year activity state (`Active`, `At-Risk`, `Dormant`) |
| `is_synthetic` | `BOOLEAN` | DEFAULT TRUE | Explicit synthetic dataset lineage flag |

## 4. `income_records` (46,309 clean rows | 46,489 raw)
| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `income_id` | `VARCHAR(24)` | PK | Unique income posting identifier (`INC-000001` ..) |
| `customer_id` | `VARCHAR(20)` | FK -> `customers` | Recipient customer |
| `income_date` | `DATE` | NOT NULL | Deposit settlement date (`2025-01-01` to `2025-12-28`) |
| `income_month` | `DATE` | NOT NULL | Month start date (`YYYY-MM-01`) |
| `income_source` | `VARCHAR(48)` | NOT NULL | Canonicalized source (`Primary Salary`, `Bonus`, `Freelance & Consulting`, `Investment Dividends`, `Rental & Side Income`) |
| `gross_amount` | `NUMERIC(12,2)` | CHECK > 0 | Pre-tax deposit amount (USD) |
| `tax_deducted` | `NUMERIC(12,2)` | CHECK >= 0 | Withheld tax amount (USD) |
| `net_amount` | `NUMERIC(12,2)` | CHECK > 0, <= gross | Take-home net deposit used in savings rate denominator (USD) |
| `is_recurring` | `BOOLEAN` | NOT NULL | `TRUE` for recurring monthly primary salary/retainer |
| `is_synthetic` | `BOOLEAN` | DEFAULT TRUE | Explicit synthetic dataset lineage flag |

## 5. `monthly_budgets` (40,147 clean rows | 40,287 raw)
| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `budget_id` | `VARCHAR(24)` | PK | Unique customer-month budget record (`BDG-000001` ..) |
| `customer_id` | `VARCHAR(20)` | FK -> `customers`, UQ | Customer owning the budget |
| `budget_month` | `DATE` | NOT NULL, UQ | Month start date (`YYYY-MM-01`); unique with `customer_id` |
| `total_budget_limit` | `NUMERIC(12,2)` | CHECK > 0 | Planned total monthly spending ceiling (USD) |
| `essential_budget_limit` | `NUMERIC(12,2)` | CHECK >= 0 | Planned allocation for essential categories (USD) |
| `discretionary_budget_limit` | `NUMERIC(12,2)` | CHECK >= 0 | Planned allocation for discretionary & investment categories (USD) |
| `savings_target_amount` | `NUMERIC(12,2)` | CHECK >= 0 | Monthly net savings goal (raw nulls imputed from segment target savings rate) |
| `is_synthetic` | `BOOLEAN` | DEFAULT TRUE | Explicit synthetic dataset lineage flag |

## 6. `transactions` (178,204 clean rows | 180,881 raw | 2,677 quarantined)
| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `transaction_id` | `VARCHAR(24)` | PK | Unique transaction event ID (`TXN-0000001` ..) |
| `customer_id` | `VARCHAR(20)` | FK -> `customers` | Spending customer |
| `category_id` | `VARCHAR(16)` | FK -> `expense_categories` | Assigned expense category |
| `transaction_date` | `DATE` | NOT NULL | Standardized ISO date (`YYYY-MM-DD`; mixed `MM/DD/YYYY` cleaned in ETL) |
| `transaction_timestamp` | `TIMESTAMP` | NOT NULL | Full posting timestamp (`YYYY-MM-DD HH:MM:SS`) |
| `amount` | `NUMERIC(12,2)` | CHECK > 0 | Positive transaction spend amount (USD) |
| `payment_method` | `VARCHAR(32)` | NOT NULL | Canonical rail (`Credit Card`, `Debit Card`, `Bank Transfer`, `Digital Wallet`, `Auto-Debit`, `Cash`) |
| `merchant_name` | `VARCHAR(120)` | NOT NULL | Merchant descriptor (raw nulls tagged `"Unclassified Merchant"`) |
| `is_recurring` | `BOOLEAN` | NOT NULL | `TRUE` for recurring rent, utilities, subscriptions, or insurance |
| `is_weekend` | `BOOLEAN` | NOT NULL | `TRUE` for Saturday/Sunday posting dates |
| `is_high_value_legit` | `BOOLEAN` | NOT NULL | `TRUE` for validated legitimate high-value transactions (`>= outlier_legit_threshold` and `<= error_ceiling_amount`) |
| `channel` | `VARCHAR(32)` | NOT NULL | Origination channel (`Mobile App`, `Web`, `POS Tap`, `ACH / Auto-Pay`) |
| `is_synthetic` | `BOOLEAN` | DEFAULT TRUE | Explicit synthetic dataset lineage flag |

## 7. Governance & BI Export Tables
- `data/processed/quarantined_transactions.csv` (2,677 rows): Every raw transaction rejected during ETL plus `quarantine_reason` (`exact_duplicate_id`, `near_duplicate_gateway_post`, `negative_amount_error`, `zero_amount_error`, `orphan_foreign_key`, `impossible_magnitude_error`, `out_of_range_date`).
- `data/powerbi/*.csv` (8 star-schema files + `sql_kpi_validation.csv`): Pre-keyed with integer `date_key` (`YYYYMMDD`) and `payment_method_id` for direct Power BI import.
