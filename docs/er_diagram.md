# FinSight — Entity-Relationship (ER) Diagram & Relational Schema

## Normalized 3NF PostgreSQL Schema (`sql/01_schema.sql`)

```mermaid
erDiagram
    customer_segments ||--o{ customers : "segment_id (1:N)"
    customers ||--o{ income_records : "customer_id (1:N)"
    customers ||--o{ monthly_budgets : "customer_id (1:N)"
    customers ||--o{ transactions : "customer_id (1:N)"
    expense_categories ||--o{ transactions : "category_id (1:N)"

    customer_segments {
        varchar segment_id PK
        varchar segment_name UK
        text description
        varchar income_tier
        numeric target_savings_rate_pct
        varchar risk_profile
        boolean is_synthetic
    }

    expense_categories {
        varchar category_id PK
        varchar category_name UK
        varchar category_group
        boolean is_essential
        numeric typical_monthly_budget_pct
        numeric outlier_legit_threshold
        numeric error_ceiling_amount
        boolean is_synthetic
    }

    customers {
        varchar customer_id PK
        varchar full_name
        integer age
        varchar age_band
        varchar gender
        varchar city
        varchar region
        varchar employment_type
        varchar segment_id FK
        date signup_date
        varchar signup_cohort
        integer credit_score
        numeric annual_income_declared
        boolean has_budget_alerts_enabled
        boolean has_auto_savings_rule
        varchar account_status
        boolean is_synthetic
    }

    income_records {
        varchar income_id PK
        varchar customer_id FK
        date income_date
        date income_month
        varchar income_source
        numeric gross_amount
        numeric tax_deducted
        numeric net_amount
        boolean is_recurring
        boolean is_synthetic
    }

    monthly_budgets {
        varchar budget_id PK
        varchar customer_id FK
        date budget_month
        numeric total_budget_limit
        numeric essential_budget_limit
        numeric discretionary_budget_limit
        numeric savings_target_amount
        boolean is_synthetic
    }

    transactions {
        varchar transaction_id PK
        varchar customer_id FK
        varchar category_id FK
        date transaction_date
        timestamp transaction_timestamp
        numeric amount
        varchar payment_method
        varchar merchant_name
        boolean is_recurring
        boolean is_weekend
        boolean is_high_value_legit
        varchar channel
        boolean is_synthetic
    }
```

## Key Integrity Constraints & Analytical Views

1. **Primary Keys:** Surrogate string keys (`SEG-xx`, `CAT-xx`, `CUST-xxxxx`, `INC-xxxxxx`, `BDG-xxxxxx`, `TXN-xxxxxxx`) enforced via `PRIMARY KEY`.
2. **Foreign Keys:** Five strict FK constraints linking `customers -> customer_segments`, `income_records -> customers`, `monthly_budgets -> customers`, `transactions -> customers`, and `transactions -> expense_categories`.
3. **Uniqueness & Domain Checks:**
   - `UNIQUE (customer_id, budget_month)` on `monthly_budgets` eliminates many-to-many join fanout.
   - `CHECK (age BETWEEN 18 AND 90)`, `CHECK (credit_score BETWEEN 300 AND 850)`, `CHECK (amount > 0)`, `CHECK (net_amount > 0 AND net_amount <= gross_amount)`.
4. **Analytical Indexes (11):** B-tree indexes on all foreign keys, `transaction_date`, composite `(customer_id, transaction_date)`, `(customer_id, income_month)`, `(customer_id, budget_month)`, `signup_cohort`, and `payment_method`.
5. **Reporting Views:**
   - `vw_enriched_transactions`: Denormalized transaction grain joined to customer, segment, and category dimensions.
   - `vw_customer_monthly_summary`: Active customer-month cash-flow grain reconciling income, essential/discretionary expenditure, net savings, savings rate %, and budget utilisation %.

> For the Kimball Star Schema exported for Power BI (`dim_date`, `dim_customer`, `dim_segment`, `dim_category`, `dim_payment_method`, `fact_transactions`, `fact_income`, `fact_budgets`), see [`powerbi/PowerBI_Implementation_Guide.md`](../powerbi/PowerBI_Implementation_Guide.md).
