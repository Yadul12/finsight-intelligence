"""Centralized configuration and constants for FinSight Intelligence Platform."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Base directories
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
POWERBI_DATA_DIR = DATA_DIR / "powerbi"
LOCAL_DUCKDB_PATH = DATA_DIR / "finsight_local.duckdb"

SQL_DIR = PROJECT_ROOT / "sql"
EXCEL_DIR = PROJECT_ROOT / "excel"
EXCEL_WORKBOOK_PATH = EXCEL_DIR / "FinSight_Financial_Intelligence_Workbook.xlsx"
POWERBI_DIR = PROJECT_ROOT / "powerbi"
DOCS_DIR = PROJECT_ROOT / "docs"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"

# Ensure output directories exist (gracefully tolerate read-only container layers)
for _d in [RAW_DATA_DIR, PROCESSED_DATA_DIR, POWERBI_DATA_DIR, SQL_DIR, EXCEL_DIR, POWERBI_DIR, DOCS_DIR, NOTEBOOKS_DIR, SCREENSHOTS_DIR]:
    try:
        _d.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass

# Database configuration
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_DB = os.getenv("POSTGRES_DB", "finsight")
POSTGRES_USER = os.getenv("POSTGRES_USER", "finsight_user")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "finsight_pass")
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"postgresql+psycopg://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}",
)

# Synthetic dataset parameters (deterministic seed for reproducibility)
RANDOM_SEED = 42
ANALYSIS_YEAR = 2025
ANALYSIS_START_DATE = "2025-01-01"
ANALYSIS_END_DATE = "2025-12-31"
NUM_CUSTOMERS = 10_000
SYNTHETIC_DATA_NOTICE = (
    "SYNTHETIC DATASET NOTICE: All customer profiles, transactions, income records, "
    "and budgets in FinSight are algorithmically generated (seed=42) for analytical "
    "demonstration. Simulated outputs must not be interpreted as real customer behaviour."
)

# Design palette (executive fintech light theme)
PALETTE = {
    "navy": "#0F172A",
    "slate": "#334155",
    "muted": "#64748B",
    "primary": "#0B5ED7",
    "teal": "#0D9488",
    "emerald": "#059669",
    "amber": "#D97706",
    "rose": "#DC2626",
    "indigo": "#4F46E5",
    "sky": "#0284C7",
    "bg_canvas": "#F8FAFC",
    "bg_card": "#FFFFFF",
    "border": "#E2E8F0",
}

SEGMENT_COLORS = {
    "Affluent Wealth Builders": "#0F172A",
    "Disciplined Professionals": "#0B5ED7",
    "Budget-Conscious Families": "#0D9488",
    "Young Urban Spenders": "#D97706",
    "Cash-Flow Stretched": "#DC2626",
}

CATEGORY_GROUP_COLORS = {
    "Essential": "#0B5ED7",
    "Discretionary": "#D97706",
    "Financial Investment": "#059669",
}
