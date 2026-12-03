-- =============================================================================
-- FinSight - Personal Finance & Money Management Intelligence Platform
-- File: sql/01_schema.sql
-- Dialect: PostgreSQL 16 (also compatible with local DuckDB analytical engine)
-- Description: Normalized 3NF relational schema with primary keys, foreign keys,
--              CHECK/UNIQUE constraints, analytical indexes, and reporting views.
-- Notice: All loaded records are synthetic (is_synthetic = TRUE).
-- =============================================================================

DROP VIEW IF EXISTS vw_customer_monthly_summary;
DROP VIEW IF EXISTS vw_enriched_transactions;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS monthly_budgets;
DROP TABLE IF EXISTS income_records;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS expense_categories;
DROP TABLE IF EXISTS customer_segments;

-- 1. Customer Segments (Dimension)
CREATE TABLE customer_segments (
    segment_id              VARCHAR(16) PRIMARY KEY,
    segment_name            VARCHAR(80) NOT NULL UNIQUE,
    description             TEXT NOT NULL,
    income_tier             VARCHAR(32) NOT NULL CHECK (income_tier IN ('Low', 'Lower-Middle', 'Middle', 'Upper-Middle', 'High')),
    target_savings_rate_pct NUMERIC(5,2) NOT NULL CHECK (target_savings_rate_pct BETWEEN 0 AND 100),
    risk_profile            VARCHAR(20) NOT NULL CHECK (risk_profile IN ('Low', 'Moderate', 'Elevated', 'High')),
    is_synthetic            BOOLEAN NOT NULL DEFAULT TRUE
);

-- 2. Expense Categories (Dimension)
CREATE TABLE expense_categories (
    category_id                 VARCHAR(16) PRIMARY KEY,
    category_name               VARCHAR(80) NOT NULL UNIQUE,
    category_group              VARCHAR(32) NOT NULL CHECK (category_group IN ('Essential', 'Discretionary', 'Financial Investment')),
    is_essential                BOOLEAN NOT NULL,
    typical_monthly_budget_pct  NUMERIC(5,2) NOT NULL CHECK (typical_monthly_budget_pct BETWEEN 0 AND 100),
    outlier_legit_threshold     NUMERIC(10,2) NOT NULL CHECK (outlier_legit_threshold > 0),
    error_ceiling_amount        NUMERIC(12,2) NOT NULL CHECK (error_ceiling_amount > outlier_legit_threshold),
    is_synthetic                BOOLEAN NOT NULL DEFAULT TRUE
);

-- 3. Customers (Core Entity)
CREATE TABLE customers (
    customer_id                 VARCHAR(20) PRIMARY KEY,
    full_name                   VARCHAR(120) NOT NULL,
    age                         INTEGER NOT NULL CHECK (age BETWEEN 18 AND 90),
    age_band                    VARCHAR(16) NOT NULL CHECK (age_band IN ('18-24', '25-34', '35-44', '45-54', '55+')),
    gender                      VARCHAR(20) NOT NULL,
    city                        VARCHAR(64) NOT NULL,
    region                      VARCHAR(32) NOT NULL CHECK (region IN ('Northeast', 'Midwest', 'South', 'West')),
    employment_type             VARCHAR(32) NOT NULL,
    segment_id                  VARCHAR(16) NOT NULL REFERENCES customer_segments(segment_id),
    signup_date                 DATE NOT NULL,
    signup_cohort               VARCHAR(7) NOT NULL,
    credit_score                INTEGER NOT NULL CHECK (credit_score BETWEEN 300 AND 850),
    annual_income_declared      NUMERIC(12,2) NOT NULL CHECK (annual_income_declared > 0),
    has_budget_alerts_enabled   BOOLEAN NOT NULL DEFAULT FALSE,
    has_auto_savings_rule       BOOLEAN NOT NULL DEFAULT FALSE,
    account_status              VARCHAR(20) NOT NULL CHECK (account_status IN ('Active', 'At-Risk', 'Dormant')),
    is_synthetic                BOOLEAN NOT NULL DEFAULT TRUE
);

-- 4. Income Records (Fact)
CREATE TABLE income_records (
    income_id       VARCHAR(24) PRIMARY KEY,
    customer_id     VARCHAR(20) NOT NULL REFERENCES customers(customer_id),
    income_date     DATE NOT NULL,
    income_month    DATE NOT NULL,
    income_source   VARCHAR(48) NOT NULL,
    gross_amount    NUMERIC(12,2) NOT NULL CHECK (gross_amount > 0),
    tax_deducted    NUMERIC(12,2) NOT NULL CHECK (tax_deducted >= 0),
    net_amount      NUMERIC(12,2) NOT NULL CHECK (net_amount > 0 AND net_amount <= gross_amount),
    is_recurring    BOOLEAN NOT NULL DEFAULT TRUE,
    is_synthetic    BOOLEAN NOT NULL DEFAULT TRUE
);

-- 5. Monthly Budgets (Fact - 1 row per active customer-month)
CREATE TABLE monthly_budgets (
    budget_id                   VARCHAR(24) PRIMARY KEY,
    customer_id                 VARCHAR(20) NOT NULL REFERENCES customers(customer_id),
    budget_month                DATE NOT NULL,
    total_budget_limit          NUMERIC(12,2) NOT NULL CHECK (total_budget_limit > 0),
    essential_budget_limit      NUMERIC(12,2) NOT NULL CHECK (essential_budget_limit >= 0),
    discretionary_budget_limit  NUMERIC(12,2) NOT NULL CHECK (discretionary_budget_limit >= 0),
    savings_target_amount       NUMERIC(12,2) NOT NULL CHECK (savings_target_amount >= 0),
    is_synthetic                BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_monthly_budgets_cust_month UNIQUE (customer_id, budget_month)
);

-- 6. Transactions (Primary Event Fact)
CREATE TABLE transactions (
    transaction_id          VARCHAR(24) PRIMARY KEY,
    customer_id             VARCHAR(20) NOT NULL REFERENCES customers(customer_id),
    category_id             VARCHAR(16) NOT NULL REFERENCES expense_categories(category_id),
    transaction_date        DATE NOT NULL,
    transaction_timestamp   TIMESTAMP NOT NULL,
    amount                  NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    payment_method          VARCHAR(32) NOT NULL,
    merchant_name           VARCHAR(120) NOT NULL,
    is_recurring            BOOLEAN NOT NULL DEFAULT FALSE,
    is_weekend              BOOLEAN NOT NULL DEFAULT FALSE,
    is_high_value_legit     BOOLEAN NOT NULL DEFAULT FALSE,
    channel                 VARCHAR(32) NOT NULL,
    is_synthetic            BOOLEAN NOT NULL DEFAULT TRUE
);

-- Analytical Indexes
CREATE INDEX idx_customers_segment      ON customers(segment_id);
CREATE INDEX idx_customers_cohort       ON customers(signup_cohort);
CREATE INDEX idx_customers_region       ON customers(region);
CREATE INDEX idx_income_cust_month      ON income_records(customer_id, income_month);
CREATE INDEX idx_income_month           ON income_records(income_month);
CREATE INDEX idx_budgets_cust_month     ON monthly_budgets(customer_id, budget_month);
CREATE INDEX idx_budgets_month          ON monthly_budgets(budget_month);
CREATE INDEX idx_txn_cust_date          ON transactions(customer_id, transaction_date);
CREATE INDEX idx_txn_date               ON transactions(transaction_date);
CREATE INDEX idx_txn_category           ON transactions(category_id);
CREATE INDEX idx_txn_payment_method     ON transactions(payment_method);

-- Reporting Views
CREATE VIEW vw_enriched_transactions AS
SELECT
    t.transaction_id,
    t.customer_id,
    c.segment_id,
    cs.segment_name,
    c.region,
    c.city,
    c.age_band,
    c.signup_cohort,
    c.has_budget_alerts_enabled,
    c.has_auto_savings_rule,
    t.category_id,
    ec.category_name,
    ec.category_group,
    ec.is_essential,
    t.transaction_date,
    CAST(DATE_TRUNC('month', t.transaction_date) AS DATE) AS transaction_month,
    t.amount,
    t.payment_method,
    t.merchant_name,
    t.is_recurring,
    t.is_weekend,
    t.is_high_value_legit,
    t.channel
FROM transactions t
INNER JOIN customers c          ON t.customer_id = c.customer_id
INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
INNER JOIN expense_categories ec ON t.category_id = ec.category_id;

CREATE VIEW vw_customer_monthly_summary AS
WITH monthly_inc AS (
    SELECT
        customer_id,
        income_month AS summary_month,
        SUM(gross_amount) AS total_gross_income,
        SUM(net_amount) AS total_net_income
    FROM income_records
    GROUP BY customer_id, income_month
),
monthly_exp AS (
    SELECT
        t.customer_id,
        CAST(DATE_TRUNC('month', t.transaction_date) AS DATE) AS summary_month,
        COUNT(*) AS txn_count,
        SUM(t.amount) AS total_spend,
        SUM(CASE WHEN ec.is_essential THEN t.amount ELSE 0 END) AS essential_spend,
        SUM(CASE WHEN NOT ec.is_essential THEN t.amount ELSE 0 END) AS discretionary_spend
    FROM transactions t
    INNER JOIN expense_categories ec ON t.category_id = ec.category_id
    GROUP BY t.customer_id, CAST(DATE_TRUNC('month', t.transaction_date) AS DATE)
)
SELECT
    COALESCE(mi.customer_id, me.customer_id) AS customer_id,
    COALESCE(mi.summary_month, me.summary_month) AS summary_month,
    c.segment_id,
    cs.segment_name,
    COALESCE(mi.total_gross_income, 0) AS total_gross_income,
    COALESCE(mi.total_net_income, 0) AS total_net_income,
    COALESCE(me.txn_count, 0) AS txn_count,
    COALESCE(me.total_spend, 0) AS total_spend,
    COALESCE(me.essential_spend, 0) AS essential_spend,
    COALESCE(me.discretionary_spend, 0) AS discretionary_spend,
    COALESCE(mi.total_net_income, 0) - COALESCE(me.total_spend, 0) AS net_savings,
    CASE
        WHEN COALESCE(mi.total_net_income, 0) > 0
        THEN ROUND(((COALESCE(mi.total_net_income, 0) - COALESCE(me.total_spend, 0)) / mi.total_net_income) * 100.0, 2)
        ELSE NULL
    END AS savings_rate_pct,
    mb.total_budget_limit,
    mb.savings_target_amount,
    CASE
        WHEN mb.total_budget_limit > 0
        THEN ROUND((COALESCE(me.total_spend, 0) / mb.total_budget_limit) * 100.0, 2)
        ELSE NULL
    END AS budget_utilisation_pct
FROM monthly_inc mi
FULL OUTER JOIN monthly_exp me
    ON mi.customer_id = me.customer_id
   AND mi.summary_month = me.summary_month
INNER JOIN customers c
    ON COALESCE(mi.customer_id, me.customer_id) = c.customer_id
INNER JOIN customer_segments cs
    ON c.segment_id = cs.segment_id
LEFT JOIN monthly_budgets mb
    ON COALESCE(mi.customer_id, me.customer_id) = mb.customer_id
   AND COALESCE(mi.summary_month, me.summary_month) = mb.budget_month;
