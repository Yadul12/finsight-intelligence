# FinSight — Power BI Implementation Guide & Star Schema Blueprint

> **Deliverable Transparency Notice:** This project provides **Power BI-ready star-schema CSV datasets** (`data/powerbi/*.csv`), a complete **copy-paste DAX measure library** (`powerbi/dax_measures.dax`), **SQL ground-truth validation benchmarks** (`data/powerbi/sql_kpi_validation.csv`), and this comprehensive implementation blueprint. **No binary `.pbix` file is claimed or generated** because `.pbix` files require Power BI Desktop on Windows to author valid proprietary VertiPaq/DataMashup archives. All data is **synthetic (`seed=42`)**.

---

## 1. Star Schema Data Model & Relationship Diagram

Import all 8 CSV files from `data/powerbi/` into Power BI Desktop (`Get Data -> Text/CSV`). Configure single-direction (`1:*`) relationships from Dimensions to Facts as shown below:

```mermaid
erDiagram
    dim_date ||--o{ fact_transactions : "date_key (1:N Active)"
    dim_date ||--o{ fact_income : "date_key (1:N Active)"
    dim_date ||--o{ fact_budgets : "date_key (1:N Active)"
    dim_customer ||--o{ fact_transactions : "customer_id (1:N)"
    dim_customer ||--o{ fact_income : "customer_id (1:N)"
    dim_customer ||--o{ fact_budgets : "customer_id (1:N)"
    dim_segment ||--o{ dim_customer : "segment_id (1:N)"
    dim_category ||--o{ fact_transactions : "category_id (1:N)"
    dim_payment_method ||--o{ fact_transactions : "payment_method_id (1:N)"

    dim_date {
        int date_key PK
        date full_date
        int year
        string quarter_label
        int month_num
        string month_short
        string year_month
        int year_month_sort
        date month_start_date
        bool is_weekend
        bool is_analysis_period
    }
    dim_segment {
        string segment_id PK
        string segment_name
        string income_tier
        decimal target_savings_rate_pct
        string risk_profile
    }
    dim_customer {
        string customer_id PK
        string segment_id FK
        string region
        string city
        string age_band
        string employment_type
        date signup_date
        string signup_cohort
        int credit_score
        bool has_budget_alerts_enabled
        bool has_auto_savings_rule
    }
    dim_category {
        string category_id PK
        string category_name
        string category_group
        bool is_essential
        decimal outlier_legit_threshold
    }
    dim_payment_method {
        string payment_method_id PK
        string payment_method
        string payment_rail_group
    }
    fact_transactions {
        string transaction_id PK
        int date_key FK
        int month_date_key
        string customer_id FK
        string category_id FK
        string payment_method_id FK
        decimal amount
        bool is_recurring
        bool is_weekend
        bool is_high_value_legit
    }
    fact_income {
        string income_id PK
        int date_key FK
        int month_date_key
        string customer_id FK
        string income_source
        decimal gross_amount
        decimal tax_deducted
        decimal net_amount
    }
    fact_budgets {
        string budget_id PK
        int date_key FK
        string customer_id FK
        decimal total_budget_limit
        decimal essential_budget_limit
        decimal discretionary_budget_limit
        decimal savings_target_amount
    }
```

### Critical Modeling Steps in Power BI Desktop
1. **Mark `dim_date` as Date Table:** Select `dim_date` -> Table Tools -> **Mark as date table** -> choose `full_date`.
2. **Sort-By Columns:** Set `dim_date[year_month]` sorted by `dim_date[year_month_sort]`, and `dim_date[month_short]` sorted by `dim_date[month_num]`.
3. **Avoid Bidirectional Cross-Filtering:** Keep all Dimension -> Fact relationships **Single-direction (`1:*`)** to prevent ambiguous paths across `fact_transactions`, `fact_income`, and `fact_budgets`. Note that `dim_segment` links to `dim_customer[segment_id]`, which propagates cleanly to all three fact tables without redundant active links!
4. **Filter Page/Report Scope:** Add a report-level filter `dim_date[is_analysis_period] = TRUE` when viewing FY 2025 KPIs (while retaining 2024 dates in `dim_date` for tenure analysis).
5. **Create Dedicated Measures Table:** Home -> Enter Data -> name table `_Measures` -> paste all measures from [`powerbi/dax_measures.dax`](./dax_measures.dax).

---

## 2. Mandatory KPI Definitions & SQL Reconciliation Benchmarks

After loading `data/powerbi/*.csv` and creating the DAX measures in `_Measures`, drop them into a validation table visual with no slicers applied (FY 2025 scope) and reconcile against `data/powerbi/sql_kpi_validation.csv`:

| # | Mandatory KPI | DAX Measure Name | Exact SQL Benchmark (FY 2025) | Grain / Calculation Rule |
|---|---|---|---|---|
| 1 | **Total Income** | `[Total Income]` | **$241,396,942.61** | `SUM(fact_income[net_amount])` |
| 2 | **Total Expenditure** | `[Total Expenditure]` | **$195,535,783.18** | `SUM(fact_transactions[amount])` |
| 3 | **Total Savings** | `[Total Savings]` | **$45,861,159.43** | `[Total Income] - [Total Expenditure]` |
| 4 | **Savings Rate** | `[Savings Rate %]` | **19.00%** | `DIVIDE([Total Savings], [Total Income])` |
| 5 | **Average Transaction Value** | `[Average Transaction Value]` | **$1,097.26** | `DIVIDE([Total Expenditure], COUNTROWS(fact_transactions))` |
| 6 | **Monthly Spending Growth** | `[Avg Monthly Spending Growth %]` | **+8.55%** | Mean MoM % spend change across Feb–Dec 2025 |
| 7 | **Category-Wise Spending** | `[Category Spending]` | Top: Housing **$67.43M** (34.48%) | `[Total Expenditure]` sliced by `dim_category[category_name]` |
| 8 | **Monthly Active Customers** | `[Avg Monthly Active Customers]` | **3,345.6** | Mean monthly `DISTINCTCOUNT(fact_transactions[customer_id])` |
| 9 | **Customer Retention (M1)** | `[M1 Cohort Retention %]` | **80.12%** | 2025 Jan–Nov cohorts active in Month 1 / Month 0 |
| 10 | **Average Budget Utilisation** | `[Average Budget Utilisation %]` | **107.01%** (Weighted: **105.10%**) | Mean customer-month `Actual Spend / total_budget_limit` |

---

## 3. Recommended 4-Page Power BI Dashboard Architecture

### Page 1: Executive Financial Overview
- **Top KPI Strip (6 Multi-Row/New Cards):** `[Total Income]`, `[Total Expenditure]`, `[Total Savings]`, `[Savings Rate %]`, `[Avg Monthly Active Customers]`, `[Average Budget Utilisation %]`.
- **Center-Left (Combo Clustered Column & Line Chart):** X-Axis `dim_date[month_short]`; Columns `[Total Income]` (Emerald `#059669`) & `[Total Expenditure]` (Blue `#0B5ED7`); Secondary Line `[Savings Rate %]` (Navy `#0F172A`).
- **Center-Right (Clustered Bar Chart):** Y-Axis `dim_category[category_name]`; X-Axis `[Category Spending]`, conditional color by `dim_category[category_group]`, Data Labels showing `$M` and `% of Income`.
- **Bottom Matrix:** Rows `dim_segment[segment_name]`; Values `[Total Income]`, `[Total Expenditure]`, `[Savings Rate %]`, `[Average Budget Utilisation %]`, `[Over-Budget Customer-Months %]` with red/amber/green conditional icons.

### Page 2: Spending Behaviour & Category Intelligence
- **Visual 1 (Decomposition Tree):** Analyze `[Total Expenditure]` by `dim_segment[segment_name]` -> `dim_category[category_group]` -> `dim_category[category_name]` -> `dim_payment_method[payment_method]`.
- **Visual 2 (Clustered Bar Chart — Weekend Uplift):** `dim_category[category_name]` vs `[Weekend Spend Share %]` with vertical constant reference line at `28.57%` (calendar weekend baseline).
- **Visual 3 (Scatter Plot — High-Value Outliers vs Frequency):** X-Axis `[Total Transactions]`, Y-Axis `[Average Transaction Value]`, Bubble Size `[Retained High-Value Legit Spend]`, Legend `dim_category[category_name]`.
- **Visual 4 (100% Stacked Bar Chart):** `dim_payment_method[payment_method]` split by `dim_category[category_group]`.

### Page 3: Savings Discipline, Budgets & Erosion Watchlist
- **Visual 1 (Waterfall / Clustered Comparison):** H1 vs H2 Savings Rate by Segment (`dim_segment[segment_name]`).
- **Visual 2 (Bullet / Gauge Visuals):** `[Weighted Budget Utilisation %]` and `[Savings Target Attainment %]` against `100%` threshold.
- **Visual 3 (Stacked Column Chart):** Monthly `[Total Savings]` vs `[Total Savings Target]` highlighting Q4 compression.
- **Visual 4 (Table — Feature Adoption Association):** Rows combining `dim_customer[has_budget_alerts_enabled]` and `dim_customer[has_auto_savings_rule]` with explicit footnote: *"Observational correlation only — not proven causation."*

### Page 4: Retention, Cohorts & Drill-Through Customer Profile
- **Visual 1 (Cohort Matrix Heatmap):** Import SQL query Q26 output or create a calculated Cohort Offset table (`0..11`) with conditional color gradient (`YlGnBu`) from 35% to 100%.
- **Visual 2 (Line Chart):** Monthly Active Customers & `[MoM Repeat Customer Retention %]`.
- **Drill-Through Page (`Customer_360_Detail`):** Add `dim_customer[customer_id]` as a Drill-Through field so executives can right-click any high-stress or declining-savings customer to inspect their monthly income, category spend, budget utilisation history, and retained high-value transactions.

---

## 4. Slicer & Sync Configuration
Place a clean collapsible left or top **Filter Bar** synchronized across Pages 1–3 (`View -> Sync Slicers`):
1. **Date Range / Month Slicer** (`dim_date[year_month]`, dropdown or tile style)
2. **Customer Segment Slicer** (`dim_segment[segment_name]`, horizontal tiles)
3. **Category Group Slicer** (`dim_category[category_group]`, Essential / Discretionary / Financial Investment)
4. **Region Slicer** (`dim_customer[region]`, dropdown)
5. **High-Value Outlier Toggle** (`fact_transactions[is_high_value_legit]`, All / Standard Only / High-Value Legit Only — lets analysts inspect sensitivity without deleting legitimate transactions!)

---

## 5. Step-by-Step Build Checklist
1. Open **Power BI Desktop** -> **Get Data -> Folder** (or Text/CSV) targeting `data/powerbi/`.
2. Load all 8 CSV files (`dim_*` and `fact_*`), verifying data types (`date_key` Whole Number, `full_date` Date, currency fields Fixed Decimal Number).
3. Configure relationships per Section 1 and mark `dim_date[full_date]` as the Date Table.
4. Create `_Measures` table and copy DAX formulas from `powerbi/dax_measures.dax`.
5. Validate every KPI card against `data/powerbi/sql_kpi_validation.csv` (tolerance `< $0.01` / `< 0.01 pp`).
6. Assemble Pages 1–4 using the FinSight fintech theme palette (`#0F172A` Navy, `#0B5ED7` Primary Blue, `#0D9488` Teal, `#059669` Emerald, `#D97706` Amber, `#DC2626` Rose).
