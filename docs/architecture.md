# FinSight — End-to-End Platform Architecture

> **Synthetic Data Notice:** Every data pipeline stage operates on deterministic synthetic personal finance data (`seed=42`, `is_synthetic=True`) generated to mirror real consumer fintech telemetry.

## System Architecture Diagram

```mermaid
flowchart LR
    subgraph GEN["1. Synthetic Data Layer"]
        G1["generate_synthetic_data.py\n(10,000 customers | 180,881 raw txns\ncontrolled defects + genuine outliers)"]
        G2["data/raw/*.csv\n+ generation_manifest.json"]
        G1 --> G2
    end

    subgraph ETL["2. ETL Cleaning & Triage Layer"]
        E1["clean_and_validate.py\n(dedup, stratified imputation,\nerror quarantine vs. HV retention)"]
        E2["data/processed/*.csv\n+ quarantined_transactions.csv\n+ data_quality_report.json"]
        E3["export_powerbi.py\n(Kimball Star Schema + dim_date)"]
        E4["data/powerbi/*.csv\n+ sql_kpi_validation.csv"]
        G2 --> E1 --> E2
        E2 --> E3 --> E4
    end

    subgraph DB["3. Relational Database & SQL Analytics"]
        D1["sql/01_schema.sql\n(6 3NF tables, PK/FK/CHECK,\n11 indexes, 2 reporting views)"]
        D2["PostgreSQL 16 (docker-compose.yml)\n+ DuckDB PG-Compatible Local Store"]
        D3["sql/02_analytical_queries.sql\n(32 queries | sqlglot PG verified)\nsql/03_kpi_validation.sql"]
        E2 --> D1 --> D2 --> D3
    end

    subgraph BI["4. BI, Analytics & Consumption Layer"]
        B1["Python Analytics & Notebook\n(EDA, K-Means + PCA, Cohorts,\nStatistical Tests)"]
        B2["Advanced Excel Workbook\n(8 tabs, XLOOKUP, SUMIFS,\nRANK.EQ, TEXTJOIN, Charts)"]
        B3["Power BI Implementation\n(Star Schema + DAX Measure Library)"]
        B4["Streamlit Intelligence App\n(8 interactive pages, Plotly,\nGlobal filters, Working exports)"]
        B5["Executive Report & QA Suite\n(12 business findings + pytest)"]
        D3 --> B1
        D3 --> B2
        E4 --> B3
        D3 --> B3
        E2 --> B4
        D3 --> B4
        D3 --> B5
    end
```

## Architectural Principles

| Layer | Responsibility | Key Engineering Choices |
|---|---|---|
| **Data Generation** | Create realistic 12-month fintech economics plus controlled raw defects | Vectorized NumPy simulation (`seed=42`); separates latent behavior from raw defects; explicitly tags `is_synthetic=True`. |
| **ETL & Governance** | Clean, standardize, triage outliers, enforce referential integrity | Never drops genuine high-value transactions (`3,335` retained); quarantines `2,677` verifiable errors to an auditable ledger. |
| **Relational SQL Layer** | Single source of truth for analytical KPIs and SQL portfolio queries | Strict PostgreSQL 16 DDL & 32 analytical queries validated with `sqlglot(read="postgres")` and executed locally with DuckDB or live PostgreSQL via `docker-compose.yml`. |
| **Analytics & ML Engine** | Reproducible KPI calculation, cohort math, behavioral clustering | Pure Python modules under `src/analytics/` shared identically by the notebook, Excel builder, Streamlit app, and pytest suite — zero duplicated business logic. |
| **BI Presentation Layer** | Executive-grade Excel, Power BI, and Streamlit deliverables | All 10 mandatory KPIs reconciled to `0.00` discrepancy across SQL, Python, Excel (verified in Microsoft Excel COM), and Streamlit. |
