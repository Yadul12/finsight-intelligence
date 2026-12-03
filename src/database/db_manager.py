"""Database Connectivity & Query Execution Manager for FinSight.

Primary target: PostgreSQL 16 (via SQLAlchemy + psycopg, configured via .env / docker-compose.yml).
Zero-config local fallback: DuckDB (PostgreSQL-compatible SQL engine) stored at
data/finsight_local.duckdb and hydrated from the exact same relational schema
(sql/01_schema.sql) and processed CSVs so every SQL query runs reproducibly
even on machines where PostgreSQL server is not currently running.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import sqlglot
from sqlalchemy import create_engine, text

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import DATABASE_URL, LOCAL_DUCKDB_PATH


def check_postgres_available() -> bool:
    """Return True if a live PostgreSQL instance responds at DATABASE_URL."""
    try:
        engine = create_engine(DATABASE_URL, connect_args={"connect_timeout": 2})
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return True
    except Exception:
        return False


class FinSightDB:
    """Unified database interface for PostgreSQL (primary) and DuckDB (PG-compatible local)."""

    def __init__(self, prefer_postgres: bool = True, duckdb_path: Path = LOCAL_DUCKDB_PATH):
        self.duckdb_path = Path(duckdb_path)
        self.engine_type = "duckdb"
        self._pg_engine = None
        self._duck_conn = None

        if prefer_postgres and check_postgres_available():
            self._pg_engine = create_engine(DATABASE_URL)
            self.engine_type = "postgresql"
        else:
            self.duckdb_path.parent.mkdir(parents=True, exist_ok=True)
            self._duck_conn = duckdb.connect(str(self.duckdb_path))
            self.engine_type = "duckdb"

    def execute_script(self, sql_script: str) -> None:
        """Execute a multi-statement DDL/DML SQL script."""
        if self.engine_type == "postgresql":
            assert self._pg_engine is not None
            with self._pg_engine.begin() as conn:
                conn.exec_driver_sql(sql_script)
        else:
            assert self._duck_conn is not None
            self._duck_conn.execute(sql_script)

    def query_df(self, sql: str, params: dict[str, Any] | None = None) -> pd.DataFrame:
        """Execute a SELECT query and return a Pandas DataFrame."""
        if self.engine_type == "postgresql":
            assert self._pg_engine is not None
            with self._pg_engine.connect() as conn:
                return pd.read_sql_query(text(sql), conn, params=params)
        else:
            assert self._duck_conn is not None
            if params:
                return self._duck_conn.execute(sql, params).fetchdf()
            return self._duck_conn.execute(sql).fetchdf()

    def close(self) -> None:
        if self._pg_engine is not None:
            self._pg_engine.dispose()
        if self._duck_conn is not None:
            self._duck_conn.close()

    def __enter__(self) -> "FinSightDB":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


def parse_named_sql_queries(sql_file: Path) -> list[dict[str, str]]:
    """Parse structured analytical SQL files delimited by `-- QUERY <ID>: <Title>` headers."""
    raw = sql_file.read_text(encoding="utf-8")
    pattern = re.compile(r"^--\s*QUERY\s+(Q\d+)\s*:\s*(.+)$", re.MULTILINE)
    matches = list(pattern.finditer(raw))
    queries: list[dict[str, str]] = []

    for i, m in enumerate(matches):
        qid = m.group(1).strip()
        title = m.group(2).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        block = raw[start:end].strip()

        # Extract Topic, Business Question, Concepts metadata comments
        topic = _extract_meta(block, "Topic")
        question = _extract_meta(block, "Business Question")
        concepts = _extract_meta(block, "SQL Concepts")
        explanation = _extract_meta(block, "Explanation")

        # Strip leading comment lines to isolate clean SQL statement
        sql_lines = []
        in_sql = False
        for line in block.splitlines():
            stripped = line.strip()
            if not in_sql and (stripped.startswith("--") or stripped == ""):
                continue
            in_sql = True
            sql_lines.append(line)
        sql_body = "\n".join(sql_lines).strip()
        if sql_body.endswith(";"):
            sql_body = sql_body[:-1].strip()

        queries.append(
            {
                "query_id": qid,
                "title": title,
                "topic": topic,
                "business_question": question,
                "sql_concepts": concepts,
                "explanation": explanation,
                "sql": sql_body,
            }
        )
    return queries


def _extract_meta(block: str, label: str) -> str:
    m = re.search(rf"^--\s*{re.escape(label)}\s*:\s*(.+)$", block, re.MULTILINE)
    return m.group(1).strip() if m else ""


def validate_postgres_dialect(sql: str) -> tuple[bool, str]:
    """Verify that SQL parses cleanly under strict PostgreSQL dialect grammar."""
    try:
        parsed = sqlglot.parse(sql, read="postgres")
        if not parsed or all(p is None for p in parsed):
            return False, "Empty SQL AST"
        return True, "OK"
    except Exception as exc:
        return False, str(exc)
