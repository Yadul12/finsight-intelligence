# FinSight — Testing, Cross-Reconciliation & Quality Assurance Report

> **Audit Scope:** Full end-to-end verification covering synthetic data generation, ETL cleaning & referential integrity, PostgreSQL DDL & 32 analytical SQL queries, Python analytics engine, executed Jupyter notebook, Microsoft Excel COM formula recalculation, Power BI star-schema exports, and live 8-page Streamlit application verification.

---

## 1. Automated Verification Summary

| QA Gate | Verification Method | Result | Evidence / Notes |
|---|---|---|---|
| **Synthetic Data & Labeling** | `pytest` (`test_raw_and_processed_datasets_exist_and_synthetic_labeled`) | **PASS** | 10,000 customers, 180,881 raw -> 178,204 clean txns; `is_synthetic=True` on 100% of rows |
| **ETL Cleaning & Referential Integrity** | `pytest` + `data_quality_report.json` | **PASS** | 10/10 PK/FK/uniqueness checks passed; 0 nulls remaining; 2,677 true defects quarantined; 3,335 genuine high-value outliers preserved |
| **PostgreSQL DDL & 32 SQL Queries** | `sqlglot(read="postgres")` + DuckDB PG-compatible execution | **PASS (32/32)** | All 32 queries + `01_schema.sql` + `03_kpi_validation.sql` valid PostgreSQL syntax; all 32 executed cleanly returning non-empty results |
| **SQL vs. Python vs. Power BI CSV Reconciliation** | `pytest` (`test_kpi_reconciliation_sql_vs_python_vs_powerbi_csv`) | **PASS (0.00 diff)** | All 11 KPI metrics reconcile to `0.0000` discrepancy |
| **Microsoft Excel Workbook Verification** | Real Microsoft Excel COM (`CalculateFullRebuild()` + full-cell error scan) + `pytest` | **PASS (0 errors)** | All 8 sheets, 2,500+ live formulas (`XLOOKUP`, `INDEX/MATCH`, `SUMIFS`, `COUNTIFS`, `AVERAGEIFS`, `IFS`, `IFERROR`, `SUMPRODUCT`, `TEXTJOIN`, `_xlfn.RANK.EQ`, `SORT/UNIQUE`), Data Validation, Conditional Formatting & 4 charts verified with **0 formula errors** |
| **Jupyter Notebook Execution** | `jupyter nbconvert --execute --inplace` + `pytest` | **PASS** | All 25 cells executed cleanly with 0 cell errors; 6 publication figures saved to `screenshots/` |
| **Streamlit Multipage UI & Filters** | `st.testing.v1.AppTest` (all 8 pages + filter/reset tests) + Live Streamlit Agent API (`/_stcore/agent/interact`) | **PASS (8/8 pages)** | 0 exceptions across all 8 pages; 0 server console warnings/deprecations; working downloads verified |
| **Accessibility & Code Quality Audit** | AST static scan across all 13 Streamlit files | **PASS (0 issues)** | 23/23 Plotly charts and 8/8 dataframes have takeaway `alt=` text; 0 `use_container_width`; 0 `unsafe_allow_html`; 0 empty widget labels |
| **Live Browser Visual QA** | Real desktop browser render (1440×900) | **PASS** | Verified layout, equal-height KPI cards, high-contrast charts, unclipped labels/toggles, and clean navigation; saved `screenshots/app_01_executive_overview.png` |

---

## 2. Four-Way KPI Reconciliation Matrix (FY 2025 Full Portfolio)

| Mandatory KPI | PostgreSQL SQL (`03_kpi_validation.sql`) | Python Engine (`src/analytics/kpis.py`) | Microsoft Excel (`KPI_Dashboard` Evaluated) | Streamlit App (`Executive overview`) | Discrepancy |
|---|---:|---:|---:|---:|---:|
| **Total Net Income** | `$241,396,942.61` | `$241,396,942.61` | `$241,396,942.61` | `$241.40M` | `0.00` |
| **Total Expenditure** | `$195,535,783.18` | `$195,535,783.18` | `$195,535,783.18` | `$195.54M` | `0.00` |
| **Total Net Savings** | `$45,861,159.43` | `$45,861,159.43` | `$45,861,159.43` | `$45.86M` | `0.00` |
| **Savings Rate (%)** | `19.00%` | `19.00%` | `19.00%` | `19.00%` | `0.00` |
| **Total Clean Transactions** | `178,204` | `178,204` | `178,204` | `178,204` | `0` |
| **Average Transaction Value** | `$1,097.26` | `$1,097.26` | `$1,097.26` | `$1,097.26` | `0.00` |
| **Avg Monthly Spend Growth** | `+8.55%` | `+8.55%` | `+8.55%` | `+8.55%` | `0.00` |
| **Avg Monthly Active Customers** | `3,345.6` | `3,345.6` | `3,345.6` | `3,345.6` | `0.0` |
| **M1 Cohort Retention (2025)** | `80.12%` | `80.12%` | `80.12%` | `80.12%` | `0.00` |
| **Avg Budget Utilisation** | `107.01%` | `107.01%` | `107.01%` | `107.01%` | `0.00` |

---

## 3. Defects Caught & Fixed During QA

1. **Pandas 3.1 Deprecation (`DatetimeIndex.dayofweek`)**: Replaced with `.day_of_week` across generator, ETL, and Power BI export scripts for zero deprecation warnings.
2. **CSV Column Ordering on Bulk Load**: Standardized canonical schema column ordering in `transactions.csv` and used `INSERT INTO ... BY NAME` in DuckDB loader.
3. **Excel OOXML Formula Prefixes (`_xlfn.RANK.EQ` & `Formula_Guide` Text Strings)**: Live Microsoft Excel COM verification caught `#NAME?` on unprefixed `RANK.EQ`, `#VALUE!` on array `IF()` inside `TEXTJOIN`, and unescaped `"=..."` documentation strings in `Formula_Guide`. All three were fixed and re-verified to **0 errors across all 8 sheets**.
4. **Live Browser Visual Polish**: Visual inspection caught minor bar-label clipping (`$67.4M`), low-contrast navy trend lines in dark mode, uneven KPI card heights, and clipped segmented control text. All fixed and re-confirmed at 1440×900 desktop resolution.

---

## 4. Transparent Statement of Remaining Limitations

1. **PostgreSQL Server Runtime in Local Environment:** No live PostgreSQL server daemon was running on the build machine (`docker` daemon was inactive and `psql` was not installed locally). Therefore, while `sql/01_schema.sql`, all 32 queries in `sql/02_analytical_queries.sql`, and `sql/03_kpi_validation.sql` were **strictly validated against PostgreSQL 16 grammar via `sqlglot(read="postgres")`** and executed end-to-end against DuckDB's PostgreSQL-compatible engine, live execution against a running PostgreSQL 16 container requires running `docker compose up -d postgres` followed by `python src/database/load_database.py`.
2. **No Binary `.pbix` File:** Power BI Desktop binary `.pbix` archives cannot be authored reliably from Python without Power BI Desktop UI. Complete Power BI star-schema CSVs (`data/powerbi/`), copy-paste DAX measures (`powerbi/dax_measures.dax`), SQL ground-truth benchmarks (`sql_kpi_validation.csv`), and an implementation guide (`powerbi/PowerBI_Implementation_Guide.md`) are provided instead.
3. **Excel Native PivotCache:** Openpyxl does not safely author binary PivotCache XML without risking workbook corruption; accordingly, `Pivot_Analysis` explicitly labels its cross-tabs as **Formula-Driven SUMIFS Cross-Tab Summaries** and provides structured Excel Tables (`tbl_CleanedTransactions`, `tbl_PivotSource`) plus step-by-step Native Excel PivotTable creation instructions.
4. **Workbook Row Sample Size:** To keep the Excel workbook lightweight (~600 KB) and instantly responsive, `Cleaned_Data` (2,000 rows), `Raw_Data` (2,150 rows), and the individual customer panel on `Customer_Analysis` (500 rows) hold stratified extracts, while `KPI_Dashboard`, `Monthly_Summary`, `Transaction_Analysis`, and the segment scorecard on `Customer_Analysis` reconcile 100% to the full 10,000-customer / 178,204-transaction database.
5. **Synthetic Data & Observational Causal Boundaries:** All data is synthetic (`seed=42`). Observational findings (e.g., feature adoption vs. savings rate) are correlations confounded by segment self-selection and require randomized experiments before claiming causal lift.
