# FinSight — Personal Finance & Money Management Intelligence Platform

[![Live Static Workbench (GitHub Pages)](https://img.shields.io/badge/Static_Workbench-GitHub_Pages-14B8A6?style=flat-square&logo=github)](https://yadul12.github.io/finsight-intelligence/)

> **Permanent Static Workbench (GitHub Pages):** https://yadul12.github.io/finsight-intelligence/ *(Pre-computed static HTML/Chart.js/JSON snapshot built via `build_static_site.py` & GitHub Actions — zero backend required)*

> **Senior Fintech Analytics Portfolio Project** · End-to-End Personal Finance Intelligence spanning PostgreSQL & 32 Analytical SQL Queries, Python Data Science & Behavioral Clustering, Verified Multi-Tab Excel Financial Modeling, Power BI Star-Schema & DAX Architecture, and an 8-Page Interactive Streamlit Application.

> **SYNTHETIC DATASET DISCLOSURE:** All 10,000 customer profiles, 180,881 raw transactions (178,204 clean), 46,309 income records, and 40,147 monthly budgets in this repository are **100% synthetic** (`seed=42`, `is_synthetic=TRUE`). Simulated outputs demonstrate production fintech analytics methodology and must never be presented as real customer behavior.

---

## Executive Highlights (FY 2025 Portfolio — Reconciled Across SQL, Python, Excel & Streamlit)

| Core Fintech KPI | FY 2025 Verified Value | Key Business Signal |
|---|---:|---|
| **Total Net Income** | **$241,396,942.61** | 46,309 clean records across 5 income streams |
| **Total Expenditure** | **$195,535,783.18** | 178,204 clean transactions (`$1,097.26` avg ticket) |
| **Total Net Savings** | **$45,861,159.43** | **19.00%** portfolio savings rate (>35 pp segment spread) |
| **Average Monthly Active Customers** | **3,345.6** | ~33.5% MAU of 10,000 registered base |
| **Month-1 Cohort Retention (2025)** | **80.12%** | ~20% initial 30-day attrition cliff; stabilizes ~50% by M11 |
| **Average Budget Utilisation** | **107.01%** | Weighted: **105.10%**; 4 of 5 segments exceed 100% |
| **Data Quality Quarantine** | **2,677 rows** | Exact & gateway duplicates, negative/zero/$100k+ glitches, orphan FKs |
| **Retained Genuine High-Value Outliers** | **3,335 txns ($9.13M)** | Preserved via domain thresholds (never blindly trimmed!) |

### Key Analytical Takeaways
1. **Pareto Spend Concentration:** `Housing & Rent` consumes **27.93% of net income** (`34.48%` of total spend); top 6 categories absorb **80.60%**.
2. **Opposite Budget Breach Drivers:** `Young Urban Spenders` breach **discretionary budgets (114.5% util)** while `Cash-Flow Stretched` stay under discretionary limits (`76.9%`) yet severely breach **essential budgets (125.8% util)** — proving one-size-fits-all budget nudges fail.
3. **H2 Savings Erosion & Lifestyle Creep:** `Young Urban Spenders` drop **-10.58 pp** from H1 (`+8.78%`) into H2 deficit (`-1.79%`), coinciding with a `+8.99 pp` discretionary share surge.
4. **Weekend Impulse Uplift:** `Entertainment & Subscriptions` (`54.3%`) and `Dining & Coffee` (`54.1%`) exhibit **~1.9x weekend concentration** vs. the 28.6% calendar baseline.
5. **Correlation vs. Causation Governance:** Budget Alert & Auto-Save adopters exhibit a `+16.98 pp` higher raw portfolio savings rate, yet within-segment stratification confirms substantial **self-selection confounding**. Every intervention in [`docs/executive_business_report.md`](docs/executive_business_report.md) pairs with a randomized A/B test plan.

---

## System Architecture

```mermaid
flowchart LR
    A["Synthetic Generator\n(10k custs, 180k raw txns\n+ controlled defects)"] --> B["ETL & Outlier Triage\n(clean_and_validate.py\n2,677 quarantined | 3,335 HV retained)"]
    B --> C["PostgreSQL 16 Schema\n(6 3NF tables, 11 indexes,\n2 views, 32 SQL queries)"]
    B --> D["Power BI Star Schema\n(8 CSVs + DAX Library\n+ SQL KPI Validation)"]
    C --> E["Python EDA & ML Notebook\n(K-Means + PCA, Cohorts,\nStatistical Tests)"]
    C --> F["Verified Excel Workbook\n(8 sheets, XLOOKUP, SUMIFS,\nRANK.EQ, TEXTJOIN, Charts)"]
    B --> G["8-Page Streamlit App\n(Plotly, Global Filters,\nWorking Exports)"]
    C --> H["Executive Report & Pytest QA\n(12 Insights + 0.00 Reconciliation)"]
```

Detailed diagrams & governance documentation:
- [`docs/architecture.md`](docs/architecture.md) — End-to-end architecture & layer responsibilities
- [`docs/er_diagram.md`](docs/er_diagram.md) — Normalized 3NF PostgreSQL ER diagram
- [`docs/data_dictionary.md`](docs/data_dictionary.md) — Field-level metadata for all tables
- [`docs/methodology.md`](docs/methodology.md) — Cleaning rules, outlier triage, discipline scoring, clustering & causal standards
- [`docs/executive_business_report.md`](docs/executive_business_report.md) — Complete 12-question executive intelligence report & 90-day experimentation roadmap
- [`docs/testing_qa_report.md`](docs/testing_qa_report.md) — Full automated test, Excel COM audit, and KPI reconciliation log

---

## Technology Stack

| Domain | Technologies |
|---|---|
| **Relational Database & SQL** | PostgreSQL 16 (`docker-compose.yml`), `psycopg`, `SQLAlchemy`, DuckDB (zero-config PG-compatible local analytical engine), `sqlglot` (strict PostgreSQL dialect validation) |
| **Data Engineering & Science** | Python 3.14, Pandas, NumPy, SciPy, Scikit-Learn (K-Means, Silhouette optimization, PCA), Jupyter Notebook |
| **Interactive BI Application** | Streamlit 1.68 (`st.navigation`, `st.Page`, native theming), Plotly |
| **Financial Modeling (Excel)** | `openpyxl`, Microsoft Excel COM recalculation & formula audit (`XLOOKUP`, `INDEX/MATCH`, `SUMIFS`, `COUNTIFS`, `AVERAGEIFS`, `IFS`, `IFERROR`, `SUMPRODUCT`, `TEXTJOIN`, `RANK.EQ`, `SORT/UNIQUE` dynamic arrays) |
| **Enterprise BI (Power BI)** | Kimball Star Schema CSVs (`dim_date` + 4 dims + 3 facts), DAX Measure Library (`powerbi/dax_measures.dax`), Implementation Guide |
| **Testing & Quality Assurance** | `pytest`, `streamlit.testing.v1.AppTest`, Streamlit Agent API, Excel COM zero-error formula scanner |

---

## Visual Gallery (`screenshots/`)

Analytical figures generated directly from the executed notebook and live Streamlit app screenshots are stored in [`screenshots/`](screenshots/):
- `nb_01_outlier_triage_and_dq.png` — Transaction log distributions & quarantined raw defects by root cause
- `nb_02_category_and_segment_eda.png` — Category share of net income & segment savings rate dispersion
- `nb_03_monthly_trends_and_erosion.png` — FY 2025 monthly cash flow & Q4 savings rate compression
- `nb_04_kmeans_pca_segmentation.png` — K-Means behavioral clusters vs. business segments in 2D PCA space
- `nb_05_correlation_heatmap.png` — Customer financial behavior Pearson correlation matrix
- `nb_06_cohort_retention_analysis.png` — 2025 acquisition cohort retention heatmap & segment survival curves
- `app_01_executive_overview.png` — Live Streamlit Executive Overview capture (1440×900 desktop viewport)

---

## Repository Structure

```text
finsight-intelligence/
├── README.md
├── requirements.txt
├── docker-compose.yml
├── .env.example
├── streamlit_app.py                         # Multipage Streamlit entrypoint (st.navigation)
├── .streamlit/config.toml                   # Custom executive fintech light/dark theme
├── config/settings.py                       # Centralized paths, DB config, palette
├── app/components/                          # Shared cached data loader, Plotly theme, download helpers
├── app_pages/                               # 8 modular Streamlit analytical pages
│   ├── executive_overview.py
│   ├── income_expense.py
│   ├── spending_behaviour.py
│   ├── customer_segmentation.py
│   ├── savings_budget.py
│   ├── retention_cohorts.py
│   ├── business_recommendations.py
│   └── data_quality_methodology.py
├── src/
│   ├── data_generation/generate_synthetic_data.py
│   ├── etl/clean_and_validate.py
│   ├── etl/export_powerbi.py
│   ├── database/db_manager.py
│   ├── database/load_database.py
│   ├── database/run_sql_queries.py
│   ├── analytics/kpis.py
│   ├── analytics/cohorts.py
│   ├── analytics/segmentation.py
│   ├── analytics/insights_engine.py
│   └── excel/build_excel_workbook.py
├── sql/
│   ├── 01_schema.sql                        # PostgreSQL 16 DDL: 6 tables, PK/FK/CHECK, 11 indexes, 2 views
│   ├── 02_analytical_queries.sql            # 32 business SQL queries across 7 themes
│   └── 03_kpi_validation.sql                # Ground-truth SQL KPI definitions
├── notebooks/
│   ├── build_notebook.py
│   └── 01_finsight_exploratory_and_behavioral_analysis.ipynb
├── excel/
│   └── FinSight_Financial_Intelligence_Workbook.xlsx
├── powerbi/
│   ├── PowerBI_Implementation_Guide.md
│   └── dax_measures.dax
├── data/
│   ├── raw/                                 # Raw synthetic CSVs with intentional defects
│   ├── processed/                           # Cleaned relational CSVs, quarantine ledger & audit JSONs
│   └── powerbi/                             # 8 star-schema CSVs + sql_kpi_validation.csv
├── docs/                                    # Architecture, ER, Data Dictionary, Methodology, Executive Report, QA Report
├── screenshots/                             # Executed charts & live app screenshots
└── tests/
    └── test_finsight_suite.py               # End-to-end pytest + AppTest QA suite
```

---

## Reproducibility & Setup Instructions

### 1. Environment Setup (Windows PowerShell)
```powershell
git clone <repo-url>
cd finsight-intelligence
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. PostgreSQL Database Setup (Optional Live Server — Zero-Config DuckDB Fallback Included)
Start PostgreSQL 16 using Docker Compose (automatically executes `sql/01_schema.sql`):
```powershell
copy .env.example .env
docker compose up -d postgres
```
Or point `.env` (`DATABASE_URL`) to any existing PostgreSQL 16 database. If no local PostgreSQL server is running, `src/database/db_manager.py` seamlessly executes the exact same PostgreSQL-validated schema and SQL queries against the local DuckDB store (`data/finsight_local.duckdb`).

### 3. Run the Complete Pipeline End-to-End
```powershell
.\.venv\Scripts\python.exe src\data_generation\generate_synthetic_data.py
.\.venv\Scripts\python.exe src\etl\clean_and_validate.py
.\.venv\Scripts\python.exe src\etl\export_powerbi.py
.\.venv\Scripts\python.exe src\database\load_database.py
.\.venv\Scripts\python.exe src\database\run_sql_queries.py
.\.venv\Scripts\python.exe src\analytics\insights_engine.py
.\.venv\Scripts\python.exe src\excel\build_excel_workbook.py
.\.venv\Scripts\python.exe docs\render_executive_report.py
```

### 4. Launch the Interactive Streamlit Application
```powershell
.\.venv\Scripts\streamlit.exe run streamlit_app.py
```

### 5. Run the Automated QA & Reconciliation Test Suite
```powershell
.\.venv\Scripts\pytest.exe tests\test_finsight_suite.py -v
```

---

## Deliverables Quick Links
- **Excel Workbook:** [`excel/FinSight_Financial_Intelligence_Workbook.xlsx`](excel/FinSight_Financial_Intelligence_Workbook.xlsx) (8 worksheets, verified 0 formula errors via Microsoft Excel COM)
- **Power BI Guide & DAX:** [`powerbi/PowerBI_Implementation_Guide.md`](powerbi/PowerBI_Implementation_Guide.md) & [`powerbi/dax_measures.dax`](powerbi/dax_measures.dax) *(Note: No `.pbix` binary is claimed; load CSVs from `data/powerbi/` into Power BI Desktop)*
- **Executed Notebook:** [`notebooks/01_finsight_exploratory_and_behavioral_analysis.ipynb`](notebooks/01_finsight_exploratory_and_behavioral_analysis.ipynb)
- **32 Analytical SQL Queries:** [`sql/02_analytical_queries.sql`](sql/02_analytical_queries.sql)
- **Executive Business Report:** [`docs/executive_business_report.md`](docs/executive_business_report.md)
