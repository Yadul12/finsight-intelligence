"""Execute and Validate All 32 Analytical SQL Queries + KPI Reconciliation Script."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import POWERBI_DATA_DIR, PROCESSED_DATA_DIR, SQL_DIR
from src.database.db_manager import FinSightDB, parse_named_sql_queries, validate_postgres_dialect


def run_all_queries(prefer_postgres: bool = True) -> dict:
    """Validate PostgreSQL grammar & execute all 32 analytical queries plus KPI reconciliation."""
    queries_file = SQL_DIR / "02_analytical_queries.sql"
    kpi_file = SQL_DIR / "03_kpi_validation.sql"

    queries = parse_named_sql_queries(queries_file)
    print(f"[FinSight SQL] Parsed {len(queries)} analytical queries from {queries_file.name}")

    results_summary = []
    passed = 0
    failed = 0

    with FinSightDB(prefer_postgres=prefer_postgres) as db:
        print(f"[FinSight SQL] Executing against backend: {db.engine_type}")

        # 1. Execute canonical KPI reconciliation query
        kpi_sql = kpi_file.read_text(encoding="utf-8")
        pg_ok_kpi, pg_err_kpi = validate_postgres_dialect(kpi_sql)
        if not pg_ok_kpi:
            raise ValueError(f"KPI SQL PostgreSQL syntax error: {pg_err_kpi}")
        kpi_df = db.query_df(kpi_sql)

        # Export ground-truth SQL KPIs for Power BI DAX validation
        kpi_long = kpi_df.T.reset_index()
        kpi_long.columns = ["kpi_name", "sql_value"]
        kpi_long.to_csv(POWERBI_DATA_DIR / "sql_kpi_validation.csv", index=False)
        print("[FinSight SQL] Exported ground-truth KPIs to data/powerbi/sql_kpi_validation.csv")

        # 2. Execute all 32 analytical queries
        for q in queries:
            t0 = time.perf_counter()
            pg_ok, pg_msg = validate_postgres_dialect(q["sql"])
            status = "PASS"
            error_msg = ""
            row_count = 0
            col_count = 0
            sample_preview = {}
            try:
                if not pg_ok:
                    raise ValueError(f"Postgres syntax error: {pg_msg}")
                df = db.query_df(q["sql"])
                row_count = int(len(df))
                col_count = int(len(df.columns))
                if row_count == 0:
                    status = "WARN_EMPTY"
                else:
                    sample_preview = {k: str(v) for k, v in df.iloc[0].to_dict().items()}
                passed += 1
            except Exception as exc:
                status = "FAIL"
                error_msg = str(exc)
                failed += 1
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

            results_summary.append(
                {
                    "query_id": q["query_id"],
                    "topic": q["topic"],
                    "title": q["title"],
                    "sql_concepts": q["sql_concepts"],
                    "postgres_syntax_valid": pg_ok,
                    "status": status,
                    "rows_returned": row_count,
                    "columns_returned": col_count,
                    "elapsed_ms": elapsed_ms,
                    "error": error_msg,
                    "first_row_preview": sample_preview,
                }
            )
            icon = "OK" if status == "PASS" else status
            print(f"  [{icon}] {q['query_id']} ({q['topic']}): {q['title']} -> {row_count} rows ({elapsed_ms} ms)")
            if error_msg:
                print(f"       ERROR: {error_msg}")

        report = {
            "engine_type": db.engine_type,
            "total_queries": len(queries),
            "passed": passed,
            "failed": failed,
            "kpi_validation": kpi_df.iloc[0].to_dict(),
            "queries": results_summary,
        }

    with open(PROCESSED_DATA_DIR / "sql_execution_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)

    if failed > 0:
        raise RuntimeError(f"{failed} SQL queries failed execution!")
    print(f"[FinSight SQL] ALL {passed}/{len(queries)} queries passed PostgreSQL syntax + execution checks!")
    return report


if __name__ == "__main__":
    run_all_queries()
