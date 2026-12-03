"""Load Cleaned FinSight Relational Tables into PostgreSQL or Local DuckDB & Validate Integrity."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import LOCAL_DUCKDB_PATH, PROCESSED_DATA_DIR, SQL_DIR
from src.database.db_manager import FinSightDB, validate_postgres_dialect

TABLE_LOAD_ORDER = [
    ("customer_segments", "customer_segments.csv"),
    ("expense_categories", "expense_categories.csv"),
    ("customers", "customers.csv"),
    ("income_records", "income_records.csv"),
    ("monthly_budgets", "monthly_budgets.csv"),
    ("transactions", "transactions.csv"),
]


def load_database(prefer_postgres: bool = True) -> dict:
    """Create schema from sql/01_schema.sql, load all 6 tables, and verify row counts & FK constraints."""
    schema_sql = (SQL_DIR / "01_schema.sql").read_text(encoding="utf-8")

    # Validate DDL parses under PostgreSQL dialect
    ok, err = validate_postgres_dialect(schema_sql)
    if not ok:
        raise ValueError(f"PostgreSQL DDL syntax check failed: {err}")

    # Rebuild local DuckDB cleanly if using DuckDB
    with FinSightDB(prefer_postgres=prefer_postgres) as db:
        print(f"[FinSight DB] Connected using backend: {db.engine_type}")
        db.execute_script(schema_sql)

        loaded_counts: dict[str, int] = {}
        for table_name, csv_name in TABLE_LOAD_ORDER:
            csv_path = PROCESSED_DATA_DIR / csv_name
            if db.engine_type == "postgresql":
                df = pd.read_csv(csv_path)
                df.to_sql(table_name, db._pg_engine, if_exists="append", index=False, chunksize=5000, method="multi")
            else:
                assert db._duck_conn is not None
                # Load CSV via DuckDB preserving column order matching table schema
                csv_posix = csv_path.as_posix()
                db._duck_conn.execute(
                    f"INSERT INTO {table_name} BY NAME SELECT * FROM read_csv_auto('{csv_posix}', header=true)"
                )

            cnt = int(db.query_df(f"SELECT COUNT(*) AS n FROM {table_name}").iloc[0]["n"])
            loaded_counts[table_name] = cnt
            print(f"  - Loaded {table_name}: {cnt:,} rows")

        # Validate relational integrity via SQL queries
        integrity = {
            "orphan_customer_segments": int(
                db.query_df(
                    "SELECT COUNT(*) AS n FROM customers c LEFT JOIN customer_segments s ON c.segment_id = s.segment_id WHERE s.segment_id IS NULL"
                ).iloc[0]["n"]
            ),
            "orphan_income_customers": int(
                db.query_df(
                    "SELECT COUNT(*) AS n FROM income_records i LEFT JOIN customers c ON i.customer_id = c.customer_id WHERE c.customer_id IS NULL"
                ).iloc[0]["n"]
            ),
            "orphan_budget_customers": int(
                db.query_df(
                    "SELECT COUNT(*) AS n FROM monthly_budgets b LEFT JOIN customers c ON b.customer_id = c.customer_id WHERE c.customer_id IS NULL"
                ).iloc[0]["n"]
            ),
            "orphan_txn_customers": int(
                db.query_df(
                    "SELECT COUNT(*) AS n FROM transactions t LEFT JOIN customers c ON t.customer_id = c.customer_id WHERE c.customer_id IS NULL"
                ).iloc[0]["n"]
            ),
            "orphan_txn_categories": int(
                db.query_df(
                    "SELECT COUNT(*) AS n FROM transactions t LEFT JOIN expense_categories e ON t.category_id = e.category_id WHERE e.category_id IS NULL"
                ).iloc[0]["n"]
            ),
            "negative_or_zero_txns": int(
                db.query_df("SELECT COUNT(*) AS n FROM transactions WHERE amount <= 0").iloc[0]["n"]
            ),
            "view_enriched_txn_rows": int(
                db.query_df("SELECT COUNT(*) AS n FROM vw_enriched_transactions").iloc[0]["n"]
            ),
            "view_monthly_summary_rows": int(
                db.query_df("SELECT COUNT(*) AS n FROM vw_customer_monthly_summary").iloc[0]["n"]
            ),
        }

        summary = {
            "engine_type": db.engine_type,
            "postgres_ddl_syntax_valid": ok,
            "loaded_counts": loaded_counts,
            "integrity_checks": integrity,
            "all_fk_checks_zero_orphans": (
                integrity["orphan_customer_segments"] == 0
                and integrity["orphan_income_customers"] == 0
                and integrity["orphan_budget_customers"] == 0
                and integrity["orphan_txn_customers"] == 0
                and integrity["orphan_txn_categories"] == 0
                and integrity["negative_or_zero_txns"] == 0
            ),
        }

    with open(PROCESSED_DATA_DIR / "db_load_report.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"[FinSight DB] Integrity passed: {summary['all_fk_checks_zero_orphans']}")
    return summary


if __name__ == "__main__":
    load_database()
