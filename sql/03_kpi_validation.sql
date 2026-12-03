-- =============================================================================
-- FinSight - Canonical SQL KPI Reconciliation Reference
-- File: sql/03_kpi_validation.sql
-- Purpose: Ground-truth SQL definitions of all 10 mandatory executive KPIs used
--          to cross-validate Power BI DAX measures, Excel formulas, and Streamlit.
-- =============================================================================

-- KPI_SUMMARY: Portfolio-level executive KPIs (Full Year 2025)
WITH inc_agg AS (
    SELECT SUM(net_amount) AS total_income
    FROM income_records
),
exp_agg AS (
    SELECT
        SUM(amount) AS total_expenditure,
        COUNT(*) AS total_transactions,
        AVG(amount) AS avg_transaction_value
    FROM transactions
),
monthly_spend AS (
    SELECT
        CAST(DATE_TRUNC('month', transaction_date) AS DATE) AS month_start,
        SUM(amount) AS month_spend,
        COUNT(DISTINCT customer_id) AS monthly_active_customers
    FROM transactions
    GROUP BY CAST(DATE_TRUNC('month', transaction_date) AS DATE)
),
mom_calc AS (
    SELECT
        month_start,
        month_spend,
        monthly_active_customers,
        LAG(month_spend) OVER (ORDER BY month_start) AS prev_month_spend,
        CASE
            WHEN LAG(month_spend) OVER (ORDER BY month_start) > 0
            THEN ((month_spend - LAG(month_spend) OVER (ORDER BY month_start))
                  / LAG(month_spend) OVER (ORDER BY month_start)) * 100.0
            ELSE NULL
        END AS mom_growth_pct
    FROM monthly_spend
),
budget_util AS (
    SELECT
        AVG(CASE WHEN total_budget_limit > 0 THEN (total_spend / total_budget_limit) * 100.0 END) AS avg_budget_utilisation_pct,
        (SUM(total_spend) / NULLIF(SUM(total_budget_limit), 0)) * 100.0 AS weighted_budget_utilisation_pct
    FROM vw_customer_monthly_summary
    WHERE total_budget_limit IS NOT NULL
),
cohort_2025 AS (
    SELECT
        c.customer_id,
        CAST(DATE_TRUNC('month', c.signup_date) AS DATE) AS cohort_month,
        CAST(DATE_TRUNC('month', t.transaction_date) AS DATE) AS active_month,
        (EXTRACT(YEAR FROM t.transaction_date) - EXTRACT(YEAR FROM c.signup_date)) * 12
        + (EXTRACT(MONTH FROM t.transaction_date) - EXTRACT(MONTH FROM c.signup_date)) AS month_offset
    FROM customers c
    INNER JOIN transactions t ON c.customer_id = t.customer_id
    WHERE c.signup_date >= DATE '2025-01-01'
      AND c.signup_date <= DATE '2025-11-30'
),
cohort_m1 AS (
    SELECT
        cohort_month,
        COUNT(DISTINCT CASE WHEN month_offset = 0 THEN customer_id END) AS m0_users,
        COUNT(DISTINCT CASE WHEN month_offset = 1 THEN customer_id END) AS m1_users
    FROM cohort_2025
    GROUP BY cohort_month
),
retention_agg AS (
    SELECT
        (SUM(m1_users) * 100.0) / NULLIF(SUM(m0_users), 0) AS m1_customer_retention_pct
    FROM cohort_m1
)
SELECT
    ROUND(i.total_income, 2) AS total_income,
    ROUND(e.total_expenditure, 2) AS total_expenditure,
    ROUND(i.total_income - e.total_expenditure, 2) AS total_savings,
    ROUND(((i.total_income - e.total_expenditure) / NULLIF(i.total_income, 0)) * 100.0, 2) AS savings_rate_pct,
    e.total_transactions,
    ROUND(e.avg_transaction_value, 2) AS avg_transaction_value,
    ROUND((SELECT AVG(mom_growth_pct) FROM mom_calc WHERE mom_growth_pct IS NOT NULL), 2) AS avg_monthly_spending_growth_pct,
    ROUND((SELECT AVG(monthly_active_customers) FROM mom_calc), 1) AS avg_monthly_active_customers,
    ROUND(r.m1_customer_retention_pct, 2) AS m1_customer_retention_pct,
    ROUND(b.avg_budget_utilisation_pct, 2) AS avg_budget_utilisation_pct,
    ROUND(b.weighted_budget_utilisation_pct, 2) AS weighted_budget_utilisation_pct
FROM inc_agg i
CROSS JOIN exp_agg e
CROSS JOIN budget_util b
CROSS JOIN retention_agg r;
