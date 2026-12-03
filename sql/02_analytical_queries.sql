-- =============================================================================
-- FinSight - Personal Finance & Money Management Intelligence Platform
-- File: sql/02_analytical_queries.sql
-- Dialect: PostgreSQL 16 (validated with sqlglot postgres dialect & executed)
-- Description: 32 production analytical SQL queries organized across 7 fintech
--              intelligence domains, demonstrating every mandatory SQL concept.
-- Notice: All underlying data is synthetic (is_synthetic = TRUE).
-- =============================================================================

-- =============================================================================
-- SECTION A: EXECUTIVE OVERVIEW & PORTFOLIO TRENDS (Q01 - Q05)
-- =============================================================================

-- QUERY Q01: Portfolio Monthly Income, Spend, Net Savings & Running Totals
-- Topic: Executive Overview
-- Business Question: How do portfolio net income, total expenditure, net savings, and cumulative annual cash flows evolve across the 12 months of 2025?
-- SQL Concepts: Recursive CTE, LEFT JOIN, DATE_TRUNC, Window Running Totals (SUM OVER)
-- Explanation: Uses a recursive CTE to generate an unbroken 12-month calendar spine so zero-activity gaps can never distort time-series totals, then joins monthly income and transaction aggregates and computes YTD cumulative running totals.
WITH RECURSIVE month_spine AS (
    SELECT DATE '2025-01-01' AS month_start
    UNION ALL
    SELECT CAST(month_start + INTERVAL '1 month' AS DATE)
    FROM month_spine
    WHERE month_start < DATE '2025-12-01'
),
monthly_inc AS (
    SELECT
        income_month AS month_start,
        SUM(net_amount) AS total_income,
        COUNT(DISTINCT customer_id) AS income_customers
    FROM income_records
    GROUP BY income_month
),
monthly_exp AS (
    SELECT
        CAST(DATE_TRUNC('month', transaction_date) AS DATE) AS month_start,
        SUM(amount) AS total_expenditure,
        COUNT(*) AS txn_count,
        COUNT(DISTINCT customer_id) AS active_customers,
        AVG(amount) AS avg_txn_value
    FROM transactions
    GROUP BY CAST(DATE_TRUNC('month', transaction_date) AS DATE)
)
SELECT
    ms.month_start,
    COALESCE(me.active_customers, 0) AS active_customers,
    COALESCE(me.txn_count, 0) AS txn_count,
    ROUND(COALESCE(mi.total_income, 0), 2) AS total_income,
    ROUND(COALESCE(me.total_expenditure, 0), 2) AS total_expenditure,
    ROUND(COALESCE(mi.total_income, 0) - COALESCE(me.total_expenditure, 0), 2) AS net_savings,
    ROUND(((COALESCE(mi.total_income, 0) - COALESCE(me.total_expenditure, 0)) / NULLIF(mi.total_income, 0)) * 100.0, 2) AS savings_rate_pct,
    ROUND(COALESCE(me.avg_txn_value, 0), 2) AS avg_txn_value,
    ROUND(SUM(COALESCE(mi.total_income, 0)) OVER (ORDER BY ms.month_start ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS ytd_cumulative_income,
    ROUND(SUM(COALESCE(me.total_expenditure, 0)) OVER (ORDER BY ms.month_start ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS ytd_cumulative_spend,
    ROUND(SUM(COALESCE(mi.total_income, 0) - COALESCE(me.total_expenditure, 0)) OVER (ORDER BY ms.month_start ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS ytd_cumulative_savings
FROM month_spine ms
LEFT JOIN monthly_inc mi ON ms.month_start = mi.month_start
LEFT JOIN monthly_exp me ON ms.month_start = me.month_start
ORDER BY ms.month_start;

-- QUERY Q02: Month-over-Month Growth & Forward Lookahead in Spending, Income, and Active Users
-- Topic: Executive Overview
-- Business Question: What is the month-over-month growth rate in expenditure, income, and active customers, and which months show seasonal inflections?
-- SQL Concepts: CTE, DATE_TRUNC, LAG, LEAD, Window Functions, CASE WHEN
-- Explanation: Applies LAG() for trailing MoM growth and LEAD() to flag inflection peaks where spending exceeds both the prior and following month.
WITH monthly_base AS (
    SELECT
        CAST(DATE_TRUNC('month', t.transaction_date) AS DATE) AS month_start,
        COUNT(DISTINCT t.customer_id) AS active_customers,
        SUM(t.amount) AS total_spend
    FROM transactions t
    GROUP BY CAST(DATE_TRUNC('month', t.transaction_date) AS DATE)
),
monthly_inc AS (
    SELECT income_month AS month_start, SUM(net_amount) AS total_income
    FROM income_records
    GROUP BY income_month
),
combined AS (
    SELECT
        b.month_start,
        b.active_customers,
        b.total_spend,
        i.total_income,
        LAG(b.total_spend) OVER (ORDER BY b.month_start) AS prev_spend,
        LEAD(b.total_spend) OVER (ORDER BY b.month_start) AS next_spend,
        LAG(i.total_income) OVER (ORDER BY b.month_start) AS prev_income,
        LAG(b.active_customers) OVER (ORDER BY b.month_start) AS prev_active
    FROM monthly_base b
    INNER JOIN monthly_inc i ON b.month_start = i.month_start
)
SELECT
    month_start,
    active_customers,
    ROUND(((active_customers - prev_active) * 100.0) / NULLIF(prev_active, 0), 2) AS active_mom_growth_pct,
    ROUND(total_income, 2) AS total_income,
    ROUND(((total_income - prev_income) * 100.0) / NULLIF(prev_income, 0), 2) AS income_mom_growth_pct,
    ROUND(total_spend, 2) AS total_spend,
    ROUND(((total_spend - prev_spend) * 100.0) / NULLIF(prev_spend, 0), 2) AS spend_mom_growth_pct,
    CASE
        WHEN prev_spend IS NOT NULL AND next_spend IS NOT NULL AND total_spend > prev_spend AND total_spend > next_spend THEN 'Local Peak'
        WHEN prev_spend IS NOT NULL AND next_spend IS NOT NULL AND total_spend < prev_spend AND total_spend < next_spend THEN 'Local Trough'
        WHEN next_spend IS NULL THEN 'Year-End Period'
        ELSE 'Directional Trend'
    END AS trajectory_signal
FROM combined
ORDER BY month_start;

-- QUERY Q03: Monthly Essential vs Discretionary vs Financial Investment Mix as Share of Income
-- Topic: Executive Overview
-- Business Question: How much of monthly net income is absorbed by essential obligations versus discretionary spending and personal investment?
-- SQL Concepts: INNER JOIN, Conditional Aggregation (CASE WHEN), DATE_TRUNC
-- Explanation: Aggregates spend by category_group per month using conditional SUMs and compares each bucket against total monthly net income.
WITH monthly_inc AS (
    SELECT income_month AS month_start, SUM(net_amount) AS total_income
    FROM income_records
    GROUP BY income_month
),
monthly_mix AS (
    SELECT
        CAST(DATE_TRUNC('month', t.transaction_date) AS DATE) AS month_start,
        SUM(CASE WHEN ec.category_group = 'Essential' THEN t.amount ELSE 0 END) AS essential_spend,
        SUM(CASE WHEN ec.category_group = 'Discretionary' THEN t.amount ELSE 0 END) AS discretionary_spend,
        SUM(CASE WHEN ec.category_group = 'Financial Investment' THEN t.amount ELSE 0 END) AS investment_spend,
        SUM(t.amount) AS total_spend
    FROM transactions t
    INNER JOIN expense_categories ec ON t.category_id = ec.category_id
    GROUP BY CAST(DATE_TRUNC('month', t.transaction_date) AS DATE)
)
SELECT
    m.month_start,
    ROUND(m.essential_spend, 2) AS essential_spend,
    ROUND(m.discretionary_spend, 2) AS discretionary_spend,
    ROUND(m.investment_spend, 2) AS investment_spend,
    ROUND((m.essential_spend / NULLIF(i.total_income, 0)) * 100.0, 2) AS essential_pct_of_income,
    ROUND((m.discretionary_spend / NULLIF(i.total_income, 0)) * 100.0, 2) AS discretionary_pct_of_income,
    ROUND((m.discretionary_spend / NULLIF(m.total_spend, 0)) * 100.0, 2) AS discretionary_share_of_spend_pct
FROM monthly_mix m
INNER JOIN monthly_inc i ON m.month_start = i.month_start
ORDER BY m.month_start;

-- QUERY Q04: Quarterly Financial Health Summary with QoQ Savings Trajectory
-- Topic: Executive Overview
-- Business Question: How did quarterly portfolio savings rate, spend per active customer, and budget adherence shift from Q1 through Q4 2025?
-- SQL Concepts: DATE_TRUNC('quarter'), CTE, LAG, Conditional Aggregation
-- Explanation: Rolls customer-month metrics up to quarterly periods and calculates quarter-over-quarter percentage-point shifts in savings rate.
WITH q_summary AS (
    SELECT
        CAST(DATE_TRUNC('quarter', summary_month) AS DATE) AS quarter_start,
        COUNT(DISTINCT customer_id) AS quarterly_active_customers,
        SUM(total_net_income) AS q_income,
        SUM(total_spend) AS q_spend,
        SUM(net_savings) AS q_savings,
        AVG(budget_utilisation_pct) AS avg_budget_util_pct,
        AVG(CASE WHEN budget_utilisation_pct > 100 THEN 1.0 ELSE 0.0 END) * 100.0 AS over_budget_month_rate_pct
    FROM vw_customer_monthly_summary
    GROUP BY CAST(DATE_TRUNC('quarter', summary_month) AS DATE)
)
SELECT
    quarter_start,
    quarterly_active_customers,
    ROUND(q_income, 2) AS total_income,
    ROUND(q_spend, 2) AS total_spend,
    ROUND(q_savings, 2) AS total_savings,
    ROUND((q_savings / NULLIF(q_income, 0)) * 100.0, 2) AS savings_rate_pct,
    ROUND(((q_savings / NULLIF(q_income, 0)) * 100.0) - LAG((q_savings / NULLIF(q_income, 0)) * 100.0) OVER (ORDER BY quarter_start), 2) AS qoq_savings_rate_pp_change,
    ROUND(avg_budget_util_pct, 2) AS avg_budget_util_pct,
    ROUND(over_budget_month_rate_pct, 2) AS over_budget_month_rate_pct
FROM q_summary
ORDER BY quarter_start;

-- QUERY Q05: Regional & City Financial Performance Leaderboard
-- Topic: Executive Overview
-- Business Question: Which cities and regions exhibit the strongest net savings rates and highest average customer cash flows?
-- SQL Concepts: Multi-Table INNER JOIN, RANK, DENSE_RANK, Window Partitioning
-- Explanation: Joins customer geography with aggregated income and spend, ranking cities overall and within each region.
WITH city_inc AS (
    SELECT c.region, c.city, SUM(i.net_amount) AS total_income, COUNT(DISTINCT i.customer_id) AS active_custs
    FROM income_records i
    INNER JOIN customers c ON i.customer_id = c.customer_id
    GROUP BY c.region, c.city
),
city_exp AS (
    SELECT c.region, c.city, SUM(t.amount) AS total_spend, COUNT(*) AS txn_count
    FROM transactions t
    INNER JOIN customers c ON t.customer_id = c.customer_id
    GROUP BY c.region, c.city
)
SELECT
    ci.region,
    ci.city,
    ci.active_custs,
    ce.txn_count,
    ROUND(ci.total_income, 2) AS total_income,
    ROUND(ce.total_spend, 2) AS total_spend,
    ROUND(((ci.total_income - ce.total_spend) / NULLIF(ci.total_income, 0)) * 100.0, 2) AS savings_rate_pct,
    ROUND(ce.total_spend / NULLIF(ci.active_custs, 0), 2) AS annual_spend_per_active_customer,
    RANK() OVER (ORDER BY ((ci.total_income - ce.total_spend) / NULLIF(ci.total_income, 0)) DESC) AS national_savings_rank,
    DENSE_RANK() OVER (PARTITION BY ci.region ORDER BY ((ci.total_income - ce.total_spend) / NULLIF(ci.total_income, 0)) DESC) AS regional_savings_rank
FROM city_inc ci
INNER JOIN city_exp ce ON ci.region = ce.region AND ci.city = ce.city
ORDER BY national_savings_rank;

-- =============================================================================
-- SECTION B: CATEGORY & SPENDING BEHAVIOUR ANALYTICS (Q06 - Q11)
-- =============================================================================

-- QUERY Q06: Category Share of Total Spend and Net Income with Pareto Cumulative Curve
-- Topic: Spending Behaviour
-- Business Question: Which spending categories consume the largest share of customer income and total expenditure?
-- SQL Concepts: INNER JOIN, Scalar Subquery, Window Running Sum, RANK
-- Explanation: Computes each category's share of total expenditure, share of portfolio net income, and cumulative Pareto contribution.
WITH cat_totals AS (
    SELECT
        ec.category_id,
        ec.category_name,
        ec.category_group,
        COUNT(*) AS txn_count,
        COUNT(DISTINCT t.customer_id) AS unique_customers,
        SUM(t.amount) AS total_spend,
        AVG(t.amount) AS avg_ticket,
        MIN(t.amount) AS min_ticket,
        MAX(t.amount) AS max_ticket
    FROM transactions t
    INNER JOIN expense_categories ec ON t.category_id = ec.category_id
    GROUP BY ec.category_id, ec.category_name, ec.category_group
)
SELECT
    RANK() OVER (ORDER BY total_spend DESC) AS spend_rank,
    category_name,
    category_group,
    txn_count,
    unique_customers,
    ROUND(total_spend, 2) AS total_spend,
    ROUND(avg_ticket, 2) AS avg_ticket,
    ROUND((total_spend / SUM(total_spend) OVER ()) * 100.0, 2) AS pct_of_total_spend,
    ROUND((total_spend / (SELECT SUM(net_amount) FROM income_records)) * 100.0, 2) AS pct_of_net_income,
    ROUND((SUM(total_spend) OVER (ORDER BY total_spend DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) / SUM(total_spend) OVER ()) * 100.0, 2) AS cumulative_spend_share_pct
FROM cat_totals
ORDER BY spend_rank;

-- QUERY Q07: Top 3 Spending Categories Within Every Customer Segment
-- Topic: Spending Behaviour
-- Business Question: How do the top 3 spending categories differ across customer segments?
-- SQL Concepts: Multi-Table INNER JOIN, CTE, ROW_NUMBER() OVER (PARTITION BY)
-- Explanation: Partitions category spend by customer segment and isolates the top 3 budget-absorbing categories per segment.
WITH seg_cat AS (
    SELECT
        cs.segment_id,
        cs.segment_name,
        ec.category_name,
        ec.category_group,
        SUM(t.amount) AS cat_spend,
        COUNT(*) AS txn_count
    FROM transactions t
    INNER JOIN customers c ON t.customer_id = c.customer_id
    INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
    INNER JOIN expense_categories ec ON t.category_id = ec.category_id
    GROUP BY cs.segment_id, cs.segment_name, ec.category_name, ec.category_group
),
ranked AS (
    SELECT
        segment_id,
        segment_name,
        category_name,
        category_group,
        cat_spend,
        txn_count,
        ROUND((cat_spend / SUM(cat_spend) OVER (PARTITION BY segment_id)) * 100.0, 2) AS segment_spend_share_pct,
        ROW_NUMBER() OVER (PARTITION BY segment_id ORDER BY cat_spend DESC) AS cat_rank
    FROM seg_cat
)
SELECT
    segment_name,
    cat_rank,
    category_name,
    category_group,
    ROUND(cat_spend, 2) AS cat_spend,
    txn_count,
    segment_spend_share_pct
FROM ranked
WHERE cat_rank <= 3
ORDER BY segment_id, cat_rank;

-- QUERY Q08: Weekend vs Weekday Spending Uplift & Frequency Bias by Category
-- Topic: Spending Behaviour
-- Business Question: Which spending categories exhibit disproportionate weekend spending concentration compared to the 28.6% calendar baseline?
-- SQL Concepts: INNER JOIN, Conditional Aggregation (CASE WHEN), Ratio Indexing
-- Explanation: Compares weekend transaction share and average ticket against weekday activity to isolate impulse and lifestyle categories.
SELECT
    ec.category_name,
    ec.category_group,
    COUNT(*) AS total_txns,
    SUM(CASE WHEN t.is_weekend THEN 1 ELSE 0 END) AS weekend_txns,
    ROUND((SUM(CASE WHEN t.is_weekend THEN 1 ELSE 0 END) * 100.0) / COUNT(*), 2) AS weekend_txn_share_pct,
    ROUND((SUM(CASE WHEN t.is_weekend THEN t.amount ELSE 0 END) * 100.0) / SUM(t.amount), 2) AS weekend_spend_share_pct,
    ROUND(AVG(CASE WHEN t.is_weekend THEN t.amount END), 2) AS weekend_avg_ticket,
    ROUND(AVG(CASE WHEN NOT t.is_weekend THEN t.amount END), 2) AS weekday_avg_ticket,
    ROUND(((SUM(CASE WHEN t.is_weekend THEN 1 ELSE 0 END) * 100.0) / COUNT(*)) / 28.57, 2) AS weekend_concentration_index
FROM transactions t
INNER JOIN expense_categories ec ON t.category_id = ec.category_id
GROUP BY ec.category_name, ec.category_group
ORDER BY weekend_txn_share_pct DESC;

-- QUERY Q09: Payment Method Mix, Ticket Size, and Discretionary Spend Share
-- Topic: Spending Behaviour
-- Business Question: How does spending volume, average transaction value, and discretionary concentration vary across payment methods?
-- SQL Concepts: INNER JOIN, Conditional Aggregation, Window Percentage Share
-- Explanation: Profiles each payment rail to quantify credit card affinity for discretionary spend versus bank transfer/auto-debit for essentials.
SELECT
    t.payment_method,
    COUNT(*) AS txn_count,
    COUNT(DISTINCT t.customer_id) AS unique_customers,
    ROUND(SUM(t.amount), 2) AS total_spend,
    ROUND((SUM(t.amount) / SUM(SUM(t.amount)) OVER ()) * 100.0, 2) AS share_of_total_spend_pct,
    ROUND(AVG(t.amount), 2) AS avg_ticket,
    ROUND((SUM(CASE WHEN ec.category_group = 'Discretionary' THEN t.amount ELSE 0 END) / NULLIF(SUM(t.amount), 0)) * 100.0, 2) AS discretionary_spend_pct,
    ROUND((SUM(CASE WHEN t.is_high_value_legit THEN 1 ELSE 0 END) * 100.0) / COUNT(*), 2) AS high_value_txn_pct
FROM transactions t
INNER JOIN expense_categories ec ON t.category_id = ec.category_id
GROUP BY t.payment_method
ORDER BY total_spend DESC;

-- QUERY Q10: Recurring vs Ad-Hoc Expenditure Composition by Segment
-- Topic: Spending Behaviour
-- Business Question: What proportion of each segment's monthly spending is locked into recurring fixed commitments versus variable ad-hoc purchases?
-- SQL Concepts: Multi-Table INNER JOIN, Conditional Aggregation, CASE WHEN
-- Explanation: Measures fixed-commitment burden across segments to highlight financial flexibility differences.
SELECT
    cs.segment_name,
    ROUND(SUM(CASE WHEN t.is_recurring THEN t.amount ELSE 0 END), 2) AS recurring_spend,
    ROUND(SUM(CASE WHEN NOT t.is_recurring THEN t.amount ELSE 0 END), 2) AS adhoc_spend,
    ROUND(SUM(t.amount), 2) AS total_spend,
    ROUND((SUM(CASE WHEN t.is_recurring THEN t.amount ELSE 0 END) / NULLIF(SUM(t.amount), 0)) * 100.0, 2) AS recurring_share_pct,
    ROUND((SUM(CASE WHEN NOT t.is_recurring THEN t.amount ELSE 0 END) / NULLIF(SUM(t.amount), 0)) * 100.0, 2) AS adhoc_share_pct
FROM transactions t
INNER JOIN customers c ON t.customer_id = c.customer_id
INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
GROUP BY cs.segment_name
ORDER BY recurring_share_pct DESC;

-- QUERY Q11: Seasonal Category Spend Index vs Annual Monthly Average
-- Topic: Spending Behaviour
-- Business Question: Which category-months exhibit the sharpest seasonal surges relative to each category's own annual monthly baseline?
-- SQL Concepts: CTE, DATE_TRUNC, Window AVG OVER (PARTITION BY), RANK
-- Explanation: Normalizes each category's monthly spend against its 12-month mean to surface holiday retail, summer travel, and back-to-school spikes.
WITH cat_monthly AS (
    SELECT
        ec.category_name,
        CAST(DATE_TRUNC('month', t.transaction_date) AS DATE) AS month_start,
        SUM(t.amount) AS monthly_spend,
        COUNT(*) AS txn_count
    FROM transactions t
    INNER JOIN expense_categories ec ON t.category_id = ec.category_id
    GROUP BY ec.category_name, CAST(DATE_TRUNC('month', t.transaction_date) AS DATE)
),
indexed AS (
    SELECT
        category_name,
        month_start,
        monthly_spend,
        txn_count,
        AVG(monthly_spend) OVER (PARTITION BY category_name) AS cat_avg_monthly_spend,
        (monthly_spend / NULLIF(AVG(monthly_spend) OVER (PARTITION BY category_name), 0)) * 100.0 AS seasonality_index
    FROM cat_monthly
)
SELECT
    category_name,
    month_start,
    ROUND(monthly_spend, 2) AS monthly_spend,
    ROUND(cat_avg_monthly_spend, 2) AS cat_avg_monthly_spend,
    ROUND(seasonality_index, 1) AS seasonality_index,
    RANK() OVER (PARTITION BY category_name ORDER BY seasonality_index DESC) AS peak_rank_in_category
FROM indexed
WHERE seasonality_index >= 115.0
ORDER BY seasonality_index DESC
LIMIT 20;

-- =============================================================================
-- SECTION C: CUSTOMER SEGMENTATION & FINANCIAL DISCIPLINE (Q12 - Q16)
-- =============================================================================

-- QUERY Q12: Segment-Level Financial Discipline Scorecard
-- Topic: Customer Segmentation
-- Business Question: Which customer segments demonstrate the strongest overall financial discipline across savings rate, budget adherence, and credit health?
-- SQL Concepts: Multi-Table INNER JOIN, LEFT JOIN, Conditional Aggregation, RANK
-- Explanation: Combines demographic, income, spend, and budget facts into a unified executive scorecard per customer segment.
WITH seg_cust AS (
    SELECT
        cs.segment_id,
        cs.segment_name,
        cs.income_tier,
        cs.target_savings_rate_pct,
        COUNT(*) AS total_customers,
        AVG(c.credit_score) AS avg_credit_score,
        AVG(CASE WHEN c.has_budget_alerts_enabled THEN 1.0 ELSE 0.0 END) * 100.0 AS alert_adoption_pct,
        AVG(CASE WHEN c.has_auto_savings_rule THEN 1.0 ELSE 0.0 END) * 100.0 AS autosave_adoption_pct
    FROM customers c
    INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
    GROUP BY cs.segment_id, cs.segment_name, cs.income_tier, cs.target_savings_rate_pct
),
seg_fin AS (
    SELECT
        segment_id,
        COUNT(*) AS active_customer_months,
        SUM(total_net_income) AS total_income,
        SUM(total_spend) AS total_spend,
        SUM(net_savings) AS total_savings,
        AVG(budget_utilisation_pct) AS avg_budget_util_pct,
        AVG(CASE WHEN budget_utilisation_pct <= 100 THEN 1.0 ELSE 0.0 END) * 100.0 AS within_budget_rate_pct,
        AVG(CASE WHEN net_savings >= savings_target_amount THEN 1.0 ELSE 0.0 END) * 100.0 AS savings_target_hit_pct
    FROM vw_customer_monthly_summary
    GROUP BY segment_id
)
SELECT
    sc.segment_name,
    sc.income_tier,
    sc.total_customers,
    sf.active_customer_months,
    ROUND(sc.avg_credit_score, 1) AS avg_credit_score,
    ROUND(sc.target_savings_rate_pct, 1) AS target_savings_rate_pct,
    ROUND((sf.total_savings / NULLIF(sf.total_income, 0)) * 100.0, 2) AS actual_savings_rate_pct,
    ROUND(sf.avg_budget_util_pct, 2) AS avg_budget_util_pct,
    ROUND(sf.within_budget_rate_pct, 2) AS within_budget_rate_pct,
    ROUND(sf.savings_target_hit_pct, 2) AS savings_target_hit_pct,
    ROUND(sc.alert_adoption_pct, 1) AS alert_adoption_pct,
    ROUND(sc.autosave_adoption_pct, 1) AS autosave_adoption_pct,
    RANK() OVER (ORDER BY (sf.total_savings / NULLIF(sf.total_income, 0)) DESC) AS discipline_rank
FROM seg_cust sc
LEFT JOIN seg_fin sf ON sc.segment_id = sf.segment_id
ORDER BY discipline_rank;

-- QUERY Q13: Behavioral Financial Discipline Tiering (Quartile Scoring)
-- Topic: Customer Segmentation
-- Business Question: How do customers distribute across behavioral discipline tiers based on their annual savings rate, active months, and budget utilisation?
-- SQL Concepts: CTE, NTILE(4), CASE WHEN, Conditional Aggregation
-- Explanation: Computes per-customer financial health profiles and assigns each active customer to a 4-tier behavioral discipline classification.
WITH cust_annual AS (
    SELECT
        customer_id,
        segment_name,
        COUNT(*) AS active_months,
        SUM(total_net_income) AS annual_income,
        SUM(total_spend) AS annual_spend,
        SUM(net_savings) AS annual_savings,
        ((SUM(total_net_income) - SUM(total_spend)) / NULLIF(SUM(total_net_income), 0)) * 100.0 AS annual_savings_rate_pct,
        AVG(budget_utilisation_pct) AS avg_budget_util_pct
    FROM vw_customer_monthly_summary
    GROUP BY customer_id, segment_name
),
scored AS (
    SELECT
        *,
        NTILE(4) OVER (ORDER BY annual_savings_rate_pct DESC) AS savings_quartile,
        CASE
            WHEN annual_savings_rate_pct >= 25.0 AND avg_budget_util_pct <= 95.0 THEN 'Tier 1: Exemplary Savers'
            WHEN annual_savings_rate_pct >= 15.0 AND avg_budget_util_pct <= 102.0 THEN 'Tier 2: Steady Planners'
            WHEN annual_savings_rate_pct >= 5.0  THEN 'Tier 3: Margin-Constrained'
            ELSE 'Tier 4: Financially Vulnerable'
        END AS discipline_tier
    FROM cust_annual
)
SELECT
    discipline_tier,
    COUNT(*) AS customer_count,
    ROUND((COUNT(*) * 100.0) / SUM(COUNT(*)) OVER (), 2) AS customer_share_pct,
    ROUND(AVG(active_months), 2) AS avg_active_months,
    ROUND(AVG(annual_income), 2) AS avg_annual_income,
    ROUND(AVG(annual_spend), 2) AS avg_annual_spend,
    ROUND(AVG(annual_savings_rate_pct), 2) AS avg_savings_rate_pct,
    ROUND(AVG(avg_budget_util_pct), 2) AS avg_budget_util_pct
FROM scored
GROUP BY discipline_tier
ORDER BY avg_savings_rate_pct DESC;

-- QUERY Q14: Top 5 Highest-Spending Customers Per Segment
-- Topic: Customer Segmentation
-- Business Question: Who are the highest-spending customers inside each segment, and how does their savings discipline compare to peers?
-- SQL Concepts: Multi-Table INNER JOIN, CTE, ROW_NUMBER, DENSE_RANK, Window Share
-- Explanation: Ranks customers within each segment by annual expenditure and surfaces the top 5 per segment alongside their savings rate.
WITH cust_spend AS (
    SELECT
        c.customer_id,
        c.full_name,
        cs.segment_id,
        cs.segment_name,
        c.city,
        COUNT(*) AS active_months,
        SUM(s.total_net_income) AS annual_income,
        SUM(s.total_spend) AS annual_spend,
        SUM(s.net_savings) AS annual_savings
    FROM vw_customer_monthly_summary s
    INNER JOIN customers c ON s.customer_id = c.customer_id
    INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
    GROUP BY c.customer_id, c.full_name, cs.segment_id, cs.segment_name, c.city
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY segment_id ORDER BY annual_spend DESC) AS rn,
        DENSE_RANK() OVER (PARTITION BY segment_id ORDER BY annual_spend DESC) AS spend_dense_rank,
        (annual_spend / SUM(annual_spend) OVER (PARTITION BY segment_id)) * 100.0 AS pct_of_segment_spend
    FROM cust_spend
)
SELECT
    segment_name,
    spend_dense_rank,
    customer_id,
    full_name,
    city,
    active_months,
    ROUND(annual_income, 2) AS annual_income,
    ROUND(annual_spend, 2) AS annual_spend,
    ROUND((annual_savings / NULLIF(annual_income, 0)) * 100.0, 2) AS savings_rate_pct,
    ROUND(pct_of_segment_spend, 3) AS pct_of_segment_spend
FROM ranked
WHERE rn <= 5
ORDER BY segment_id, rn;

-- QUERY Q15: Above-Segment-Average Spenders (Correlated Subquery Benchmark)
-- Topic: Customer Segmentation
-- Business Question: How many customers in each segment spend more per active month than their own segment's mean, and what is their savings rate penalty?
-- SQL Concepts: Correlated Subquery, CTE, Conditional Aggregation
-- Explanation: Uses a correlated subquery comparing each customer's average monthly spend against the mean of their exact segment_id.
WITH cust_avg AS (
    SELECT
        customer_id,
        segment_id,
        segment_name,
        AVG(total_spend) AS avg_monthly_spend,
        AVG(total_net_income) AS avg_monthly_income,
        AVG(savings_rate_pct) AS avg_savings_rate_pct
    FROM vw_customer_monthly_summary
    GROUP BY customer_id, segment_id, segment_name
)
SELECT
    ca.segment_name,
    COUNT(*) AS total_active_customers,
    SUM(
        CASE
            WHEN ca.avg_monthly_spend > (
                SELECT AVG(ca2.avg_monthly_spend)
                FROM cust_avg ca2
                WHERE ca2.segment_id = ca.segment_id
            ) THEN 1 ELSE 0
        END
    ) AS above_seg_mean_customers,
    ROUND(
        AVG(
            CASE
                WHEN ca.avg_monthly_spend > (
                    SELECT AVG(ca2.avg_monthly_spend)
                    FROM cust_avg ca2
                    WHERE ca2.segment_id = ca.segment_id
                ) THEN ca.avg_savings_rate_pct
            END
        ), 2
    ) AS above_mean_avg_savings_rate_pct,
    ROUND(
        AVG(
            CASE
                WHEN ca.avg_monthly_spend <= (
                    SELECT AVG(ca2.avg_monthly_spend)
                    FROM cust_avg ca2
                    WHERE ca2.segment_id = ca.segment_id
                ) THEN ca.avg_savings_rate_pct
            END
        ), 2
    ) AS at_or_below_mean_avg_savings_rate_pct
FROM cust_avg ca
GROUP BY ca.segment_name
ORDER BY ca.segment_name;

-- QUERY Q16: Product Feature Adoption vs Financial Outcomes (Observational Association)
-- Topic: Customer Segmentation
-- Business Question: How are Budget Alert and Auto-Savings feature adoption associated with savings rates, budget adherence, and active months?
-- SQL Concepts: INNER JOIN, CASE WHEN 2x2 Matrix, Conditional Aggregation
-- Explanation: Evaluates observational differences across the 4 feature-adoption combinations; note this measures correlation, not causal lift.
SELECT
    CASE
        WHEN c.has_budget_alerts_enabled AND c.has_auto_savings_rule THEN 'Both Alerts & Auto-Save'
        WHEN c.has_budget_alerts_enabled AND NOT c.has_auto_savings_rule THEN 'Budget Alerts Only'
        WHEN NOT c.has_budget_alerts_enabled AND c.has_auto_savings_rule THEN 'Auto-Save Only'
        ELSE 'Neither Feature'
    END AS feature_adoption_group,
    COUNT(DISTINCT c.customer_id) AS active_customers,
    COUNT(*) AS active_customer_months,
    ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT c.customer_id), 2) AS avg_active_months_per_customer,
    ROUND((SUM(s.net_savings) / NULLIF(SUM(s.total_net_income), 0)) * 100.0, 2) AS portfolio_savings_rate_pct,
    ROUND(AVG(s.budget_utilisation_pct), 2) AS avg_budget_util_pct,
    ROUND(AVG(CASE WHEN s.budget_utilisation_pct <= 100 THEN 1.0 ELSE 0.0 END) * 100.0, 2) AS within_budget_pct
FROM vw_customer_monthly_summary s
INNER JOIN customers c ON s.customer_id = c.customer_id
GROUP BY 1
ORDER BY portfolio_savings_rate_pct DESC;

-- =============================================================================
-- SECTION D: SAVINGS VELOCITY & DECLINING SAVINGS RATE DETECTION (Q17 - Q21)
-- =============================================================================

-- QUERY Q17: Declining Savings Rate Detection (Rolling 3-Month & Consecutive Drops)
-- Topic: Savings & Erosion
-- Business Question: Which customers have experienced consecutive declines in savings rate or >8 percentage-point deterioration over their active history?
-- SQL Concepts: Window LAG (1 & 2 periods), Rolling 3-Month AVG Frame, CASE WHEN
-- Explanation: Tracks each customer's month-by-month savings rate velocity using LAG() and rolling 3-month averages to isolate deteriorating savers.
WITH ordered_sr AS (
    SELECT
        customer_id,
        segment_name,
        summary_month,
        total_net_income,
        total_spend,
        savings_rate_pct,
        LAG(savings_rate_pct, 1) OVER (PARTITION BY customer_id ORDER BY summary_month) AS prev1_sr,
        LAG(savings_rate_pct, 2) OVER (PARTITION BY customer_id ORDER BY summary_month) AS prev2_sr,
        AVG(savings_rate_pct) OVER (
            PARTITION BY customer_id
            ORDER BY summary_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS rolling_3m_sr,
        ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY summary_month DESC) AS recency_rn
    FROM vw_customer_monthly_summary
    WHERE savings_rate_pct IS NOT NULL
),
cust_erosion AS (
    SELECT
        customer_id,
        segment_name,
        COUNT(*) AS tracked_months,
        SUM(CASE WHEN prev1_sr IS NOT NULL AND prev2_sr IS NOT NULL AND savings_rate_pct < prev1_sr AND prev1_sr < prev2_sr THEN 1 ELSE 0 END) AS two_step_decline_events,
        MAX(CASE WHEN recency_rn = 1 THEN savings_rate_pct END) AS latest_sr,
        MAX(CASE WHEN recency_rn = 1 THEN rolling_3m_sr END) AS latest_rolling_3m_sr,
        AVG(savings_rate_pct) AS overall_avg_sr
    FROM ordered_sr
    GROUP BY customer_id, segment_name
    HAVING COUNT(*) >= 4
)
SELECT
    segment_name,
    COUNT(*) AS multi_month_customers,
    SUM(CASE WHEN two_step_decline_events >= 1 THEN 1 ELSE 0 END) AS customers_with_consecutive_drops,
    SUM(CASE WHEN (latest_rolling_3m_sr - overall_avg_sr) <= -5.0 THEN 1 ELSE 0 END) AS customers_declining_gt_5pp,
    ROUND((SUM(CASE WHEN (latest_rolling_3m_sr - overall_avg_sr) <= -5.0 THEN 1 ELSE 0 END) * 100.0) / COUNT(*), 2) AS declining_cohort_share_pct,
    ROUND(AVG(latest_rolling_3m_sr - overall_avg_sr), 2) AS avg_recent_vs_baseline_pp
FROM cust_erosion
GROUP BY segment_name
ORDER BY declining_cohort_share_pct DESC;

-- QUERY Q18: H1 vs H2 2025 Savings Rate Deterioration & Discretionary Creep by Segment
-- Topic: Savings & Erosion
-- Business Question: Which segments saw the sharpest decline in savings rate from H1 (Jan-Jun) to H2 (Jul-Dec), and was it driven by discretionary spending creep?
-- SQL Concepts: Conditional Aggregation, DATE_TRUNC / EXTRACT, CTE
-- Explanation: Splits each customer's 2025 performance into H1 and H2 to pinpoint half-over-half savings rate erosion and discretionary share expansion.
WITH half_year AS (
    SELECT
        segment_name,
        SUM(CASE WHEN EXTRACT(MONTH FROM summary_month) <= 6 THEN total_net_income ELSE 0 END) AS h1_income,
        SUM(CASE WHEN EXTRACT(MONTH FROM summary_month) <= 6 THEN total_spend ELSE 0 END) AS h1_spend,
        SUM(CASE WHEN EXTRACT(MONTH FROM summary_month) <= 6 THEN discretionary_spend ELSE 0 END) AS h1_disc,
        SUM(CASE WHEN EXTRACT(MONTH FROM summary_month) >= 7 THEN total_net_income ELSE 0 END) AS h2_income,
        SUM(CASE WHEN EXTRACT(MONTH FROM summary_month) >= 7 THEN total_spend ELSE 0 END) AS h2_spend,
        SUM(CASE WHEN EXTRACT(MONTH FROM summary_month) >= 7 THEN discretionary_spend ELSE 0 END) AS h2_disc
    FROM vw_customer_monthly_summary
    GROUP BY segment_name
)
SELECT
    segment_name,
    ROUND(((h1_income - h1_spend) / NULLIF(h1_income, 0)) * 100.0, 2) AS h1_savings_rate_pct,
    ROUND(((h2_income - h2_spend) / NULLIF(h2_income, 0)) * 100.0, 2) AS h2_savings_rate_pct,
    ROUND((((h2_income - h2_spend) / NULLIF(h2_income, 0)) - ((h1_income - h1_spend) / NULLIF(h1_income, 0))) * 100.0, 2) AS h2_vs_h1_savings_pp,
    ROUND((h1_disc / NULLIF(h1_income, 0)) * 100.0, 2) AS h1_disc_pct_of_income,
    ROUND((h2_disc / NULLIF(h2_income, 0)) * 100.0, 2) AS h2_disc_pct_of_income,
    ROUND(((h2_disc / NULLIF(h2_income, 0)) - (h1_disc / NULLIF(h1_income, 0))) * 100.0, 2) AS disc_creep_pp
FROM half_year
ORDER BY h2_vs_h1_savings_pp ASC;

-- QUERY Q19: Income Volatility vs Savings Rate Stability Across Employment Types
-- Topic: Savings & Erosion
-- Business Question: Do freelance and part-time customers experience higher monthly income volatility and lower savings consistency than salaried or executive customers?
-- SQL Concepts: INNER JOIN, STDDEV_SAMP, Coefficient of Variation, CTE
-- Explanation: Computes per-customer income standard deviation and coefficient of variation across active months, then aggregates by employment_type.
WITH cust_vol AS (
    SELECT
        c.customer_id,
        c.employment_type,
        COUNT(*) AS months_active,
        AVG(s.total_net_income) AS mean_income,
        STDDEV_SAMP(s.total_net_income) AS sd_income,
        AVG(s.savings_rate_pct) AS mean_sr,
        STDDEV_SAMP(s.savings_rate_pct) AS sd_sr
    FROM vw_customer_monthly_summary s
    INNER JOIN customers c ON s.customer_id = c.customer_id
    GROUP BY c.customer_id, c.employment_type
    HAVING COUNT(*) >= 3
)
SELECT
    employment_type,
    COUNT(*) AS tracked_customers,
    ROUND(AVG(mean_income), 2) AS avg_monthly_net_income,
    ROUND(AVG((sd_income / NULLIF(mean_income, 0)) * 100.0), 2) AS avg_income_cv_pct,
    ROUND(AVG(mean_sr), 2) AS avg_savings_rate_pct,
    ROUND(AVG(sd_sr), 2) AS avg_savings_rate_sd_pp
FROM cust_vol
GROUP BY employment_type
ORDER BY avg_income_cv_pct DESC;

-- QUERY Q20: Chronic Deficit Spenders (Negative Savings in 3+ Active Months)
-- Topic: Savings & Erosion
-- Business Question: How concentrated is chronic deficit spending (spending exceeding monthly net income in 3 or more months) across customer segments?
-- SQL Concepts: CTE, HAVING, Conditional Aggregation, LEFT JOIN
-- Explanation: Isolates customers with repeated cash-flow deficits and quantifies total annual deficit dollars per segment.
WITH deficit_cust AS (
    SELECT
        customer_id,
        segment_name,
        COUNT(*) AS active_months,
        SUM(CASE WHEN net_savings < 0 THEN 1 ELSE 0 END) AS deficit_months,
        SUM(CASE WHEN net_savings < 0 THEN net_savings ELSE 0 END) AS cumulative_deficit_usd,
        AVG(savings_rate_pct) AS avg_sr_pct
    FROM vw_customer_monthly_summary
    GROUP BY customer_id, segment_name
)
SELECT
    segment_name,
    COUNT(*) AS total_active_customers,
    SUM(CASE WHEN deficit_months >= 3 THEN 1 ELSE 0 END) AS chronic_deficit_customers,
    ROUND((SUM(CASE WHEN deficit_months >= 3 THEN 1 ELSE 0 END) * 100.0) / COUNT(*), 2) AS chronic_deficit_rate_pct,
    ROUND(SUM(CASE WHEN deficit_months >= 3 THEN cumulative_deficit_usd ELSE 0 END), 2) AS chronic_total_deficit_usd,
    ROUND(AVG(CASE WHEN deficit_months >= 3 THEN avg_sr_pct END), 2) AS chronic_avg_savings_rate_pct
FROM deficit_cust
GROUP BY segment_name
ORDER BY chronic_deficit_rate_pct DESC;

-- QUERY Q21: Single-Stream vs Multi-Stream Income Customers & Savings Cushion
-- Topic: Savings & Erosion
-- Business Question: How much higher is the savings rate among customers with diversified income streams (bonuses, dividends, freelance) compared to single-source earners?
-- SQL Concepts: CTE, INNER JOIN, CASE WHEN, Conditional Aggregation
-- Explanation: Counts distinct income_source values per customer across 2025 and benchmarks single-stream versus multi-stream savers.
WITH cust_streams AS (
    SELECT
        customer_id,
        COUNT(DISTINCT income_source) AS distinct_income_sources,
        SUM(net_amount) AS annual_net_income
    FROM income_records
    GROUP BY customer_id
),
cust_spend AS (
    SELECT customer_id, SUM(amount) AS annual_spend
    FROM transactions
    GROUP BY customer_id
)
SELECT
    CASE
        WHEN cs.distinct_income_sources = 1 THEN '1 Income Stream'
        WHEN cs.distinct_income_sources = 2 THEN '2 Income Streams'
        ELSE '3+ Income Streams'
    END AS income_diversification_tier,
    COUNT(*) AS customer_count,
    ROUND(AVG(cs.annual_net_income), 2) AS avg_annual_net_income,
    ROUND(AVG(COALESCE(ce.annual_spend, 0)), 2) AS avg_annual_spend,
    ROUND(((SUM(cs.annual_net_income) - SUM(COALESCE(ce.annual_spend, 0))) / NULLIF(SUM(cs.annual_net_income), 0)) * 100.0, 2) AS portfolio_savings_rate_pct
FROM cust_streams cs
LEFT JOIN cust_spend ce ON cs.customer_id = ce.customer_id
GROUP BY 1
ORDER BY portfolio_savings_rate_pct DESC;

-- =============================================================================
-- SECTION E: BUDGET ADHERENCE & VARIANCE DIAGNOSTICS (Q22 - Q25)
-- =============================================================================

-- QUERY Q22: Monthly Budget Utilisation & Over-Budget Incidence by Segment
-- Topic: Budget & Variance
-- Business Question: What is the average budget utilisation and over-budget breach rate for each segment?
-- SQL Concepts: CTE, Conditional Aggregation, CASE WHEN, Percentile/Mean Comparison
-- Explanation: Summarizes budget performance across active customer-months including severe overruns (>115% utilisation).
SELECT
    segment_name,
    COUNT(*) AS budgeted_customer_months,
    ROUND(AVG(total_budget_limit), 2) AS avg_monthly_budget,
    ROUND(AVG(total_spend), 2) AS avg_monthly_spend,
    ROUND(AVG(budget_utilisation_pct), 2) AS avg_budget_util_pct,
    ROUND((SUM(total_spend) / NULLIF(SUM(total_budget_limit), 0)) * 100.0, 2) AS weighted_budget_util_pct,
    ROUND(AVG(CASE WHEN budget_utilisation_pct > 100.0 THEN 1.0 ELSE 0.0 END) * 100.0, 2) AS over_budget_rate_pct,
    ROUND(AVG(CASE WHEN budget_utilisation_pct > 115.0 THEN 1.0 ELSE 0.0 END) * 100.0, 2) AS severe_overrun_gt115_pct
FROM vw_customer_monthly_summary
WHERE total_budget_limit IS NOT NULL
GROUP BY segment_name
ORDER BY avg_budget_util_pct DESC;

-- QUERY Q23: Essential vs Discretionary Budget Overrun Attribution
-- Topic: Budget & Variance
-- Business Question: When customers exceed their monthly budget, is the overrun primarily driven by essential costs or discretionary spending?
-- SQL Concepts: Multi-Table INNER JOIN, CTE, Conditional Aggregation, CASE WHEN
-- Explanation: Compares actual essential and discretionary spend directly against essential_budget_limit and discretionary_budget_limit.
WITH detailed_budget AS (
    SELECT
        s.segment_name,
        s.customer_id,
        s.summary_month,
        s.essential_spend,
        mb.essential_budget_limit,
        s.discretionary_spend,
        mb.discretionary_budget_limit,
        s.total_spend,
        mb.total_budget_limit
    FROM vw_customer_monthly_summary s
    INNER JOIN monthly_budgets mb
        ON s.customer_id = mb.customer_id
       AND s.summary_month = mb.budget_month
)
SELECT
    segment_name,
    COUNT(*) AS budgeted_months,
    ROUND((SUM(essential_spend) / NULLIF(SUM(essential_budget_limit), 0)) * 100.0, 2) AS essential_util_pct,
    ROUND((SUM(discretionary_spend) / NULLIF(SUM(discretionary_budget_limit), 0)) * 100.0, 2) AS discretionary_util_pct,
    ROUND(AVG(CASE WHEN essential_spend > essential_budget_limit THEN 1.0 ELSE 0.0 END) * 100.0, 2) AS essential_breach_rate_pct,
    ROUND(AVG(CASE WHEN discretionary_spend > discretionary_budget_limit THEN 1.0 ELSE 0.0 END) * 100.0, 2) AS discretionary_breach_rate_pct,
    ROUND(SUM(GREATEST(discretionary_spend - discretionary_budget_limit, 0)), 2) AS total_discretionary_overrun_usd,
    ROUND(SUM(GREATEST(essential_spend - essential_budget_limit, 0)), 2) AS total_essential_overrun_usd
FROM detailed_budget
GROUP BY segment_name
ORDER BY discretionary_util_pct DESC;

-- QUERY Q24: Savings Target Achievement & Monthly Target Gap Analysis
-- Topic: Budget & Variance
-- Business Question: How closely do customers meet their monthly savings targets throughout the year, and which months show the widest shortfall?
-- SQL Concepts: DATE_TRUNC, Conditional Aggregation, RANK, CASE WHEN
-- Explanation: Tracks portfolio savings against monthly savings_target_amount to quantify seasonal target shortfalls (notably Q4).
SELECT
    summary_month,
    COUNT(*) AS budgeted_customers,
    ROUND(SUM(savings_target_amount), 2) AS total_savings_target,
    ROUND(SUM(net_savings), 2) AS total_actual_savings,
    ROUND(SUM(net_savings) - SUM(savings_target_amount), 2) AS net_target_variance_usd,
    ROUND((SUM(net_savings) / NULLIF(SUM(savings_target_amount), 0)) * 100.0, 2) AS target_attainment_pct,
    ROUND(AVG(CASE WHEN net_savings >= savings_target_amount THEN 1.0 ELSE 0.0 END) * 100.0, 2) AS customer_target_hit_rate_pct,
    RANK() OVER (ORDER BY (SUM(net_savings) / NULLIF(SUM(savings_target_amount), 0)) DESC) AS attainment_rank
FROM vw_customer_monthly_summary
WHERE savings_target_amount IS NOT NULL
GROUP BY summary_month
ORDER BY summary_month;

-- QUERY Q25: Persistent Budget Breachers (Consecutive Over-Budget Streak Detection)
-- Topic: Budget & Variance
-- Business Question: How many customers breach their monthly budget for 3 or more consecutive active months (gaps-and-islands streak detection)?
-- SQL Concepts: Window ROW_NUMBER (Gaps-and-Islands), CTE, GROUP BY HAVING
-- Explanation: Uses the classic SQL gaps-and-islands technique (overall active sequence minus over-budget sequence) to measure consecutive budget overrun streaks.
WITH sequenced AS (
    SELECT
        customer_id,
        segment_name,
        summary_month,
        CASE WHEN budget_utilisation_pct > 100.0 THEN 1 ELSE 0 END AS is_over,
        ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY summary_month) AS seq_all
    FROM vw_customer_monthly_summary
    WHERE budget_utilisation_pct IS NOT NULL
),
over_only AS (
    SELECT
        customer_id,
        segment_name,
        summary_month,
        seq_all - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY summary_month) AS island_grp
    FROM sequenced
    WHERE is_over = 1
),
streaks AS (
    SELECT
        customer_id,
        segment_name,
        island_grp,
        COUNT(*) AS consecutive_over_months
    FROM over_only
    GROUP BY customer_id, segment_name, island_grp
),
cust_max_streak AS (
    SELECT customer_id, segment_name, MAX(consecutive_over_months) AS max_over_streak
    FROM streaks
    GROUP BY customer_id, segment_name
)
SELECT
    segment_name,
    COUNT(*) AS customers_with_any_breach,
    SUM(CASE WHEN max_over_streak >= 3 THEN 1 ELSE 0 END) AS persistent_3plus_streak_customers,
    ROUND((SUM(CASE WHEN max_over_streak >= 3 THEN 1 ELSE 0 END) * 100.0) / COUNT(*), 2) AS persistent_breach_share_pct,
    MAX(max_over_streak) AS longest_streak_months
FROM cust_max_streak
GROUP BY segment_name
ORDER BY persistent_breach_share_pct DESC;

-- =============================================================================
-- SECTION F: COHORT ANALYSIS, RETENTION & ENGAGEMENT LIFECYCLE (Q26 - Q29)
-- =============================================================================

-- QUERY Q26: 2025 Acquisition Cohort Monthly Retention Matrix (Month 0 to Month 11)
-- Topic: Retention & Cohorts
-- Business Question: How does monthly active retention decay across each 2025 signup cohort from onboarding Month 0 through Month 11?
-- SQL Concepts: CTE, INNER JOIN, DATE_TRUNC, EXTRACT, Conditional Cohort Retention
-- Explanation: Tracks distinct active customers for every 2025 monthly signup cohort at each lifecycle month offset and computes retention % relative to Month 0 size.
WITH cohort_activity AS (
    SELECT
        c.customer_id,
        CAST(DATE_TRUNC('month', c.signup_date) AS DATE) AS cohort_month,
        CAST(DATE_TRUNC('month', t.transaction_date) AS DATE) AS active_month,
        (EXTRACT(YEAR FROM t.transaction_date) - EXTRACT(YEAR FROM c.signup_date)) * 12
        + (EXTRACT(MONTH FROM t.transaction_date) - EXTRACT(MONTH FROM c.signup_date)) AS month_offset
    FROM customers c
    INNER JOIN transactions t ON c.customer_id = t.customer_id
    WHERE c.signup_date >= DATE '2025-01-01'
),
cohort_counts AS (
    SELECT
        cohort_month,
        month_offset,
        COUNT(DISTINCT customer_id) AS active_users
    FROM cohort_activity
    WHERE month_offset >= 0
    GROUP BY cohort_month, month_offset
),
cohort_sizes AS (
    SELECT cohort_month, active_users AS cohort_size
    FROM cohort_counts
    WHERE month_offset = 0
)
SELECT
    cc.cohort_month,
    cs.cohort_size,
    cc.month_offset,
    cc.active_users,
    ROUND((cc.active_users * 100.0) / NULLIF(cs.cohort_size, 0), 2) AS retention_pct
FROM cohort_counts cc
INNER JOIN cohort_sizes cs ON cc.cohort_month = cs.cohort_month
ORDER BY cc.cohort_month, cc.month_offset;

-- QUERY Q27: Lifecycle Retention Benchmarks (Month 1, Month 3, Month 6) by Segment & Budget Alerts
-- Topic: Retention & Cohorts
-- Business Question: How do Month 1, Month 3, and Month 6 retention rates differ across customer segments and budget-alert adoption?
-- SQL Concepts: Multi-Table INNER JOIN, CTE, Conditional Aggregation, Cohort Filtering
-- Explanation: Evaluates comparable 2025 cohorts with sufficient observation runway (e.g., Jan-Jun 2025 signups for M6 retention) to avoid right-censoring bias.
WITH cohort_base AS (
    SELECT
        c.customer_id,
        cs.segment_name,
        c.has_budget_alerts_enabled,
        CAST(DATE_TRUNC('month', c.signup_date) AS DATE) AS cohort_month,
        (EXTRACT(YEAR FROM t.transaction_date) - EXTRACT(YEAR FROM c.signup_date)) * 12
        + (EXTRACT(MONTH FROM t.transaction_date) - EXTRACT(MONTH FROM c.signup_date)) AS month_offset
    FROM customers c
    INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
    INNER JOIN transactions t ON c.customer_id = t.customer_id
    WHERE c.signup_date >= DATE '2025-01-01'
      AND c.signup_date <= DATE '2025-06-30'
)
SELECT
    segment_name,
    CASE WHEN has_budget_alerts_enabled THEN 'Alerts Enabled' ELSE 'No Alerts' END AS alert_status,
    COUNT(DISTINCT CASE WHEN month_offset = 0 THEN customer_id END) AS m0_cohort_users,
    ROUND((COUNT(DISTINCT CASE WHEN month_offset = 1 THEN customer_id END) * 100.0) / NULLIF(COUNT(DISTINCT CASE WHEN month_offset = 0 THEN customer_id END), 0), 2) AS m1_retention_pct,
    ROUND((COUNT(DISTINCT CASE WHEN month_offset = 3 THEN customer_id END) * 100.0) / NULLIF(COUNT(DISTINCT CASE WHEN month_offset = 0 THEN customer_id END), 0), 2) AS m3_retention_pct,
    ROUND((COUNT(DISTINCT CASE WHEN month_offset = 6 THEN customer_id END) * 100.0) / NULLIF(COUNT(DISTINCT CASE WHEN month_offset = 0 THEN customer_id END), 0), 2) AS m6_retention_pct
FROM cohort_base
GROUP BY segment_name, alert_status
ORDER BY segment_name, alert_status;

-- QUERY Q28: Monthly Active User Retention, New, Reactivated, and Churned Flow Decomposition
-- Topic: Retention & Cohorts
-- Business Question: Each month, how many active customers are retained from the prior month, newly onboarded, reactivated after dormancy, or churned next month?
-- SQL Concepts: CTE, LAG, LEAD, Window Functions, CASE WHEN
-- Explanation: Implements standard fintech growth accounting across active customer-months using LAG/LEAD month comparisons.
WITH cust_months AS (
    SELECT DISTINCT
        customer_id,
        CAST(DATE_TRUNC('month', transaction_date) AS DATE) AS active_month
    FROM transactions
),
flow AS (
    SELECT
        cm.customer_id,
        cm.active_month,
        CAST(DATE_TRUNC('month', c.signup_date) AS DATE) AS signup_month,
        LAG(cm.active_month) OVER (PARTITION BY cm.customer_id ORDER BY cm.active_month) AS prev_active_month,
        LEAD(cm.active_month) OVER (PARTITION BY cm.customer_id ORDER BY cm.active_month) AS next_active_month
    FROM cust_months cm
    INNER JOIN customers c ON cm.customer_id = c.customer_id
)
SELECT
    active_month,
    COUNT(*) AS total_mau,
    SUM(CASE WHEN active_month = signup_month THEN 1 ELSE 0 END) AS new_cohort_users,
    SUM(CASE WHEN prev_active_month = CAST(active_month - INTERVAL '1 month' AS DATE) THEN 1 ELSE 0 END) AS retained_from_prev_month,
    SUM(CASE WHEN active_month <> signup_month AND (prev_active_month IS NULL OR prev_active_month < CAST(active_month - INTERVAL '1 month' AS DATE)) THEN 1 ELSE 0 END) AS reactivated_or_returning,
    SUM(CASE WHEN active_month < DATE '2025-12-01' AND (next_active_month IS NULL OR next_active_month > CAST(active_month + INTERVAL '1 month' AS DATE)) THEN 1 ELSE 0 END) AS churned_next_month,
    ROUND(
        (SUM(CASE WHEN active_month < DATE '2025-12-01' AND next_active_month = CAST(active_month + INTERVAL '1 month' AS DATE) THEN 1 ELSE 0 END) * 100.0)
        / NULLIF(COUNT(*), 0),
        2
    ) AS next_month_repeat_retention_pct
FROM flow
GROUP BY active_month
ORDER BY active_month;

-- QUERY Q29: Recursive Lifecycle Survival & Cumulative Spend Value Ladder (2025 Cohorts)
-- Topic: Retention & Cohorts
-- Business Question: Across lifecycle months 0 to 11, what is the aggregate survival curve and cumulative spend per originally acquired customer?
-- SQL Concepts: Recursive CTE, LEFT JOIN, Running Cumulative Window Sum
-- Explanation: Generates an explicit 0..11 lifecycle offset spine with a recursive CTE and calculates eligible-cohort retention and cumulative average spend per user.
WITH RECURSIVE lifecycle_offsets AS (
    SELECT 0 AS month_offset
    UNION ALL
    SELECT month_offset + 1
    FROM lifecycle_offsets
    WHERE month_offset < 11
),
eligible_cohorts AS (
    SELECT
        lo.month_offset,
        COUNT(DISTINCT c.customer_id) AS eligible_acquired_users
    FROM lifecycle_offsets lo
    INNER JOIN customers c
        ON c.signup_date >= DATE '2025-01-01'
       AND ((2025 - EXTRACT(YEAR FROM c.signup_date)) * 12 + (12 - EXTRACT(MONTH FROM c.signup_date))) >= lo.month_offset
    GROUP BY lo.month_offset
),
offset_activity AS (
    SELECT
        (EXTRACT(YEAR FROM t.transaction_date) - EXTRACT(YEAR FROM c.signup_date)) * 12
        + (EXTRACT(MONTH FROM t.transaction_date) - EXTRACT(MONTH FROM c.signup_date)) AS month_offset,
        COUNT(DISTINCT t.customer_id) AS active_users,
        SUM(t.amount) AS offset_spend
    FROM customers c
    INNER JOIN transactions t ON c.customer_id = t.customer_id
    WHERE c.signup_date >= DATE '2025-01-01'
    GROUP BY 1
)
SELECT
    lo.month_offset,
    ec.eligible_acquired_users,
    COALESCE(oa.active_users, 0) AS active_users,
    ROUND((COALESCE(oa.active_users, 0) * 100.0) / NULLIF(ec.eligible_acquired_users, 0), 2) AS cohort_survival_pct,
    ROUND(COALESCE(oa.offset_spend, 0) / NULLIF(ec.eligible_acquired_users, 0), 2) AS spend_per_acquired_user,
    ROUND(
        SUM(COALESCE(oa.offset_spend, 0) / NULLIF(ec.eligible_acquired_users, 0))
        OVER (ORDER BY lo.month_offset ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW),
        2
    ) AS cumulative_ltv_spend_per_acquired_user
FROM lifecycle_offsets lo
INNER JOIN eligible_cohorts ec ON lo.month_offset = ec.month_offset
LEFT JOIN offset_activity oa ON lo.month_offset = oa.month_offset
ORDER BY lo.month_offset;

-- =============================================================================
-- SECTION G: OUTLIERS, RISK SIGNALS & DATA GOVERNANCE (Q30 - Q32)
-- =============================================================================

-- QUERY Q30: Genuine High-Value Outliers vs Standard Transactions Impact Analysis
-- Topic: Outliers & Risk
-- Business Question: How do retained genuine high-value transactions (e.g., flights, medical procedures, tuition, rent deposits) affect category averages versus regular activity?
-- SQL Concepts: INNER JOIN, Conditional Aggregation, Ratio Analysis
-- Explanation: Quantifies the count, dollar volume, and mean distortion of retained legitimate high-value transactions without removing them from financial totals.
SELECT
    ec.category_name,
    ec.outlier_legit_threshold,
    COUNT(*) AS total_txns,
    SUM(CASE WHEN t.is_high_value_legit THEN 1 ELSE 0 END) AS high_value_txns,
    ROUND((SUM(CASE WHEN t.is_high_value_legit THEN 1 ELSE 0 END) * 100.0) / COUNT(*), 2) AS high_value_txn_pct,
    ROUND(SUM(CASE WHEN t.is_high_value_legit THEN t.amount ELSE 0 END), 2) AS high_value_total_usd,
    ROUND((SUM(CASE WHEN t.is_high_value_legit THEN t.amount ELSE 0 END) * 100.0) / SUM(t.amount), 2) AS high_value_spend_share_pct,
    ROUND(AVG(CASE WHEN NOT t.is_high_value_legit THEN t.amount END), 2) AS regular_avg_ticket,
    ROUND(AVG(t.amount), 2) AS overall_avg_ticket,
    ROUND(AVG(CASE WHEN t.is_high_value_legit THEN t.amount END), 2) AS high_value_avg_ticket
FROM transactions t
INNER JOIN expense_categories ec ON t.category_id = ec.category_id
GROUP BY ec.category_name, ec.outlier_legit_threshold
ORDER BY high_value_spend_share_pct DESC;

-- QUERY Q31: Q4 Dormancy & Churn Early-Warning Cohort (NOT EXISTS Correlated Subquery)
-- Topic: Outliers & Risk
-- Business Question: How many customers who were active in H1 2025 became completely inactive in Q4 2025, and which segments are most affected?
-- SQL Concepts: Correlated Subqueries (EXISTS and NOT EXISTS), Multi-Table INNER JOIN
-- Explanation: Uses correlated EXISTS (active in Jan-Jun 2025) paired with NOT EXISTS (zero transactions in Oct-Dec 2025) to isolate lapsed customers for win-back targeting.
SELECT
    cs.segment_name,
    COUNT(*) AS h1_active_customers,
    SUM(
        CASE
            WHEN NOT EXISTS (
                SELECT 1
                FROM transactions t_q4
                WHERE t_q4.customer_id = c.customer_id
                  AND t_q4.transaction_date >= DATE '2025-10-01'
            ) THEN 1 ELSE 0
        END
    ) AS lapsed_in_q4_customers,
    ROUND(
        (SUM(
            CASE
                WHEN NOT EXISTS (
                    SELECT 1
                    FROM transactions t_q4
                    WHERE t_q4.customer_id = c.customer_id
                      AND t_q4.transaction_date >= DATE '2025-10-01'
                ) THEN 1 ELSE 0
            END
        ) * 100.0) / COUNT(*),
        2
    ) AS q4_lapse_rate_pct
FROM customers c
INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
WHERE EXISTS (
    SELECT 1
    FROM transactions t_h1
    WHERE t_h1.customer_id = c.customer_id
      AND t_h1.transaction_date BETWEEN DATE '2025-01-01' AND DATE '2025-06-30'
)
GROUP BY cs.segment_name
ORDER BY q4_lapse_rate_pct DESC;

-- QUERY Q32: Composite Financial Stress & Product Intervention Targeting Matrix
-- Topic: Outliers & Risk
-- Business Question: Which customers simultaneously exhibit high housing burden (>35% of income), budget overruns (>100%), low savings (<8%), and sub-660 credit scores?
-- SQL Concepts: Multi-CTE Pipeline, Multi-Table INNER JOIN, LEFT JOIN, CASE WHEN Risk Scoring
-- Explanation: Synthesizes 4 independent stress indicators into a 0-4 composite risk score to prioritize proactive cash-flow coaching and budget-guardrail interventions.
WITH housing_burden AS (
    SELECT
        t.customer_id,
        SUM(t.amount) AS annual_housing_spend
    FROM transactions t
    WHERE t.category_id = 'CAT-01'
    GROUP BY t.customer_id
),
cust_metrics AS (
    SELECT
        c.customer_id,
        cs.segment_name,
        c.credit_score,
        c.has_budget_alerts_enabled,
        SUM(s.total_net_income) AS annual_income,
        SUM(s.total_spend) AS annual_spend,
        ((SUM(s.total_net_income) - SUM(s.total_spend)) / NULLIF(SUM(s.total_net_income), 0)) * 100.0 AS annual_savings_rate_pct,
        AVG(s.budget_utilisation_pct) AS avg_budget_util_pct,
        (COALESCE(hb.annual_housing_spend, 0) / NULLIF(SUM(s.total_net_income), 0)) * 100.0 AS housing_to_income_pct
    FROM vw_customer_monthly_summary s
    INNER JOIN customers c ON s.customer_id = c.customer_id
    INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
    LEFT JOIN housing_burden hb ON c.customer_id = hb.customer_id
    GROUP BY c.customer_id, cs.segment_name, c.credit_score, c.has_budget_alerts_enabled, hb.annual_housing_spend
),
risk_scored AS (
    SELECT
        *,
        (CASE WHEN housing_to_income_pct > 35.0 THEN 1 ELSE 0 END)
        + (CASE WHEN avg_budget_util_pct > 100.0 THEN 1 ELSE 0 END)
        + (CASE WHEN annual_savings_rate_pct < 8.0 THEN 1 ELSE 0 END)
        + (CASE WHEN credit_score < 660 THEN 1 ELSE 0 END) AS financial_stress_score
    FROM cust_metrics
)
SELECT
    financial_stress_score,
    CASE
        WHEN financial_stress_score >= 3 THEN 'High Priority Intervention'
        WHEN financial_stress_score = 2 THEN 'Moderate Watchlist'
        WHEN financial_stress_score = 1 THEN 'Mild Signal'
        ELSE 'Financially Resilient'
    END AS intervention_band,
    COUNT(*) AS customer_count,
    ROUND((COUNT(*) * 100.0) / SUM(COUNT(*)) OVER (), 2) AS share_of_active_base_pct,
    ROUND(AVG(annual_savings_rate_pct), 2) AS avg_savings_rate_pct,
    ROUND(AVG(avg_budget_util_pct), 2) AS avg_budget_util_pct,
    ROUND(AVG(housing_to_income_pct), 2) AS avg_housing_to_income_pct,
    ROUND(AVG(CASE WHEN has_budget_alerts_enabled THEN 1.0 ELSE 0.0 END) * 100.0, 1) AS pct_with_alerts_enabled
FROM risk_scored
GROUP BY financial_stress_score, intervention_band
ORDER BY financial_stress_score DESC;
