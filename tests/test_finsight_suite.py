"""Automated Quality Assurance, Reconciliation & Streamlit AppTest Suite for FinSight."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import openpyxl
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (
    EXCEL_WORKBOOK_PATH,
    NOTEBOOKS_DIR,
    POWERBI_DATA_DIR,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    SQL_DIR,
)
from src.analytics.kpis import apply_filters, compute_executive_kpis, load_processed_tables
from src.database.db_manager import FinSightDB, parse_named_sql_queries, validate_postgres_dialect


def test_raw_and_processed_datasets_exist_and_synthetic_labeled():
    for fname in [
        "customer_segments.csv",
        "expense_categories.csv",
        "customers.csv",
        "income_records.csv",
        "monthly_budgets.csv",
        "transactions.csv",
    ]:
        assert (RAW_DATA_DIR / f"raw_{fname}").exists()
        df = pd.read_csv(PROCESSED_DATA_DIR / fname)
        assert len(df) > 0
        assert "is_synthetic" in df.columns
        assert bool(df["is_synthetic"].all())

    cust = pd.read_csv(PROCESSED_DATA_DIR / "customers.csv")
    txns = pd.read_csv(PROCESSED_DATA_DIR / "transactions.csv")
    assert len(cust) == 10_000
    assert 100_000 <= len(txns) <= 200_000
    assert txns["amount"].min() > 0
    assert int(txns["is_high_value_legit"].sum()) > 1000  # Genuine high-value outliers preserved!


def test_etl_data_quality_and_referential_integrity():
    report = json.load(open(PROCESSED_DATA_DIR / "data_quality_report.json", encoding="utf-8"))
    assert report["pipeline_status"] == "PASSED"
    assert all(report["referential_integrity_checks"].values())
    assert report["tables"]["transactions"]["total_quarantined_rows"] > 2000
    assert report["tables"]["transactions"]["genuine_high_value_retained_count"] > 1000
    for tbl in ["customers", "income_records", "monthly_budgets", "transactions"]:
        assert report["tables"][tbl]["missing_after"] == {}


def test_postgres_dialect_and_all_32_sql_queries_execute():
    schema_sql = (SQL_DIR / "01_schema.sql").read_text(encoding="utf-8")
    ok_ddl, msg_ddl = validate_postgres_dialect(schema_sql)
    assert ok_ddl, f"DDL PostgreSQL dialect failure: {msg_ddl}"

    queries = parse_named_sql_queries(SQL_DIR / "02_analytical_queries.sql")
    assert len(queries) >= 30

    with FinSightDB(prefer_postgres=False) as db:
        for q in queries:
            ok, msg = validate_postgres_dialect(q["sql"])
            assert ok, f"{q['query_id']} PG dialect error: {msg}"
            df = db.query_df(q["sql"])
            assert len(df) > 0, f"{q['query_id']} returned 0 rows"


def test_kpi_reconciliation_sql_vs_python_vs_powerbi_csv():
    kpi_sql = (SQL_DIR / "03_kpi_validation.sql").read_text(encoding="utf-8")
    with FinSightDB(prefer_postgres=False) as db:
        sql_kpi = db.query_df(kpi_sql).iloc[0].to_dict()

    py_kpi = compute_executive_kpis(apply_filters(load_processed_tables()))
    pbi_df = pd.read_csv(POWERBI_DATA_DIR / "sql_kpi_validation.csv").set_index("kpi_name")["sql_value"].to_dict()

    for key in sql_kpi:
        s_val = float(sql_kpi[key])
        p_val = float(py_kpi[key])
        b_val = float(pbi_df[key])
        assert abs(s_val - p_val) < 0.02, f"SQL vs Python mismatch on {key}: {s_val} vs {p_val}"
        assert abs(s_val - b_val) < 0.02, f"SQL vs PowerBI CSV mismatch on {key}: {s_val} vs {b_val}"


def test_excel_workbook_structure_formulas_and_reconciliation():
    assert EXCEL_WORKBOOK_PATH.exists()
    wb_f = openpyxl.load_workbook(EXCEL_WORKBOOK_PATH, data_only=False)
    wb_v = openpyxl.load_workbook(EXCEL_WORKBOOK_PATH, data_only=True)

    required_sheets = {
        "KPI_Dashboard",
        "Monthly_Summary",
        "Customer_Analysis",
        "Transaction_Analysis",
        "Pivot_Analysis",
        "Cleaned_Data",
        "Raw_Data",
        "Formula_Guide",
    }
    assert required_sheets.issubset(set(wb_f.sheetnames))

    # Verify zero Excel formula errors in cached evaluated values across all sheets
    err_tokens = {"#REF!", "#NAME?", "#VALUE!", "#N/A", "#DIV/0!", "#NUM!", "#NULL!"}
    formula_count = 0
    found_funcs = set()
    for name in wb_f.sheetnames:
        ws_f = wb_f[name]
        ws_v = wb_v[name]
        for row in ws_f.iter_rows(values_only=False):
            for cell in row:
                val = cell.value
                if isinstance(val, str) and val.startswith("=") and cell.data_type == "f":
                    formula_count += 1
                    upper = val.upper()
                    for fn in ["XLOOKUP", "INDEX", "MATCH", "SUMIFS", "COUNTIFS", "AVERAGEIFS", "IFS", "IFERROR", "SUMPRODUCT", "TEXTJOIN", "RANK.EQ", "UNIQUE", "SORT"]:
                        if fn in upper:
                            found_funcs.add(fn)
        for row in ws_v.iter_rows(values_only=True):
            for v in row:
                if isinstance(v, str) and v in err_tokens:
                    pytest.fail(f"Excel cached formula error {v} on sheet {name}")

    assert formula_count >= 2500
    for req_fn in ["XLOOKUP", "INDEX", "MATCH", "SUMIFS", "COUNTIFS", "AVERAGEIFS", "IFS", "IFERROR", "SUMPRODUCT", "TEXTJOIN", "RANK.EQ"]:
        assert req_fn in found_funcs, f"Missing required Excel formula: {req_fn}"

    # Verify KPI_Dashboard evaluated numbers reconcile to SQL
    dash = wb_v["KPI_Dashboard"]
    with FinSightDB(prefer_postgres=False) as db:
        sql_kpi = db.query_df((SQL_DIR / "03_kpi_validation.sql").read_text(encoding="utf-8")).iloc[0]
    assert abs(float(dash["A5"].value) - float(sql_kpi["total_income"])) < 0.5
    assert abs(float(dash["C5"].value) - float(sql_kpi["total_expenditure"])) < 0.5
    assert abs(float(dash["E5"].value) - float(sql_kpi["total_savings"])) < 0.5
    assert abs(float(dash["G5"].value) * 100.0 - float(sql_kpi["savings_rate_pct"])) < 0.05
    assert abs(float(dash["I5"].value) - float(sql_kpi["avg_transaction_value"])) < 0.05
    assert abs(float(dash["G9"].value) * 100.0 - float(sql_kpi["avg_budget_utilisation_pct"])) < 0.05


def test_powerbi_star_schema_files_exist():
    for fname in [
        "dim_date.csv",
        "dim_customer.csv",
        "dim_segment.csv",
        "dim_category.csv",
        "dim_payment_method.csv",
        "fact_transactions.csv",
        "fact_income.csv",
        "fact_budgets.csv",
        "sql_kpi_validation.csv",
    ]:
        p = POWERBI_DATA_DIR / fname
        assert p.exists(), f"Missing Power BI CSV: {fname}"
        assert len(pd.read_csv(p, nrows=5)) > 0


def test_notebook_executed_cleanly():
    nb_path = NOTEBOOKS_DIR / "01_finsight_exploratory_and_behavioral_analysis.ipynb"
    assert nb_path.exists()
    nb = json.load(open(nb_path, encoding="utf-8"))
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(code_cells) >= 7
    for c in code_cells:
        assert c.get("execution_count") is not None, "Notebook contains unexecuted code cell"
        for out in c.get("outputs", []):
            assert out.get("output_type") != "error", f"Notebook cell error: {out.get('evalue')}"


@pytest.mark.parametrize(
    "page_file",
    [
        "app_pages/executive_overview.py",
        "app_pages/income_expense.py",
        "app_pages/spending_behaviour.py",
        "app_pages/customer_segmentation.py",
        "app_pages/savings_budget.py",
        "app_pages/retention_cohorts.py",
        "app_pages/business_recommendations.py",
        "app_pages/data_quality_methodology.py",
    ],
)
def test_streamlit_all_8_pages_render_without_exceptions(page_file: str):
    at = AppTest.from_file(str(PROJECT_ROOT / "streamlit_app.py"), default_timeout=25).run()
    assert not at.exception, f"Entrypoint exception: {at.exception}"
    if page_file != "app_pages/executive_overview.py":
        at.switch_page(page_file).run()
    assert not at.exception, f"Exception on {page_file}: {at.exception}"
    assert len(at.get("plotly_chart")) + len(at.dataframe) + len(at.metric) > 0


def test_streamlit_sidebar_filters_update_kpis():
    at = AppTest.from_file(str(PROJECT_ROOT / "streamlit_app.py"), default_timeout=25).run()
    assert not at.exception
    unfiltered_income = at.metric[0].value

    at.sidebar.multiselect(key="fs_segments").select("Affluent Wealth Builders").run()
    assert not at.exception
    filtered_income = at.metric[0].value
    assert filtered_income != unfiltered_income

    # Test reset button restores full portfolio
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert at.metric[0].value == unfiltered_income
