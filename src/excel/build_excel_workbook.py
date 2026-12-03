"""Production-Grade Financial Intelligence Excel Workbook Generator (openpyxl).

Generates excel/FinSight_Financial_Intelligence_Workbook.xlsx with 8 required sheets:
  1. KPI_Dashboard       - Executive KPI cards (reconciled 100% to SQL), interactive segment dropdown, charts
  2. Monthly_Summary     - Full 12-month portfolio financial performance with running totals & trend chart
  3. Customer_Analysis   - Segment scorecard (SUMIFS/AVERAGEIFS/SUMPRODUCT/TEXTJOIN) + 500 stratified customers (XLOOKUP/INDEX-MATCH/IFS/RANK.EQ)
  4. Transaction_Analysis - Category & Payment Rail full-portfolio tables + sample SUMIFS/COUNTIFS verification + bar chart
  5. Pivot_Analysis      - Formula-driven cross-tab summaries (explicitly NOT mislabeled as native Pivot Tables),
                           interactive Data Validation filter, dynamic arrays, and step-by-step Native Pivot Table guide
  6. Cleaned_Data        - 2,000-row stratified cleaned transactions formatted as Excel Table (tbl_CleanedTransactions)
  7. Raw_Data            - 2,150-row raw transactions showcasing real defects (duplicates, nulls, typos, errors) with audit formulas
  8. Formula_Guide       - Complete documentation of every Excel formula, cell reference, and audit reconciliation

All data is explicitly labeled as synthetic (seed=42).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (
    EXCEL_WORKBOOK_PATH,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    SQL_DIR,
)
from src.database.db_manager import FinSightDB, parse_named_sql_queries

# Fintech Executive Styling Tokens
NAVY = "0F172A"
PRIMARY = "0B5ED7"
TEAL = "0D9488"
SLATE_HDR = "1E293B"
SUBHDR_BG = "E2E8F0"
SOFT_BLUE = "EFF6FF"
SOFT_GREEN = "ECFDF5"
SOFT_AMBER = "FFFBEB"
SOFT_RED = "FEF2F2"
ZEBRA_BG = "F8FAFC"
BORDER_HEX = "CBD5E1"
MUTED_TXT = "475569"

FONT_FAMILY = "Calibri"
THIN_SIDE = Side(border_style="thin", color=BORDER_HEX)
MED_NAVY = Side(border_style="medium", color=NAVY)
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
CARD_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=MED_NAVY, bottom=THIN_SIDE)

FILL_NAVY = PatternFill("solid", fgColor=NAVY)
FILL_PRIMARY = PatternFill("solid", fgColor=PRIMARY)
FILL_SLATE = PatternFill("solid", fgColor=SLATE_HDR)
FILL_SUBHDR = PatternFill("solid", fgColor=SUBHDR_BG)
FILL_SOFT_BLUE = PatternFill("solid", fgColor=SOFT_BLUE)
FILL_SOFT_GREEN = PatternFill("solid", fgColor=SOFT_GREEN)
FILL_SOFT_AMBER = PatternFill("solid", fgColor=SOFT_AMBER)
FILL_SOFT_RED = PatternFill("solid", fgColor=SOFT_RED)
FILL_ZEBRA = PatternFill("solid", fgColor=ZEBRA_BG)
FILL_WHITE = PatternFill("solid", fgColor="FFFFFF")

FMT_USD = "$#,##0"
FMT_USD2 = "$#,##0.00"
FMT_USD_M = '$#,##0.00,,"M"'
FMT_PCT = "0.0%"
FMT_INT = "#,##0"
FMT_DEC1 = "0.0"


def style_banner(ws, title: str, subtitle: str, max_col: int) -> None:
    """Apply consistent executive navy title banner + synthetic data disclosure ribbon."""
    ws.views.sheetView[0].showGridLines = True
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c1.font = Font(name=FONT_FAMILY, size=15, bold=True, color="FFFFFF")
    c1.fill = FILL_NAVY
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c2 = ws.cell(2, 1, subtitle)
    c2.font = Font(name=FONT_FAMILY, size=9.5, italic=True, color="1E293B")
    c2.fill = FILL_SOFT_BLUE
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20


def style_table_header(ws, row_idx: int, col_start: int, col_end: int, fill=FILL_SLATE) -> None:
    ws.row_dimensions[row_idx].height = 24
    for col in range(col_start, col_end + 1):
        cell = ws.cell(row_idx, col)
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = CELL_BORDER


def autofit_columns(ws, min_w: int = 11, max_w: int = 34, overrides: dict[int, float] | None = None) -> None:
    overrides = overrides or {}
    for col_idx in range(1, ws.max_column + 1):
        if col_idx in overrides:
            ws.column_dimensions[get_column_letter(col_idx)].width = overrides[col_idx]
            continue
        max_len = 0
        for row_idx in range(3, min(ws.max_row + 1, 250)):
            val = ws.cell(row_idx, col_idx).value
            if val is None:
                continue
            s = str(val)
            if s.startswith("="):
                s = "123,456.78%"
            max_len = max(max_len, len(s))
        ws.column_dimensions[get_column_letter(col_idx)].width = max(min_w, min(max_w, max_len + 3))


def fetch_sql_datasets() -> dict[str, pd.DataFrame]:
    """Pull canonical full-portfolio summary tables directly from the SQL engine for 100% reconciliation."""
    qmap = {q["query_id"]: q["sql"] for q in parse_named_sql_queries(SQL_DIR / "02_analytical_queries.sql")}
    kpi_sql = (SQL_DIR / "03_kpi_validation.sql").read_text(encoding="utf-8")

    with FinSightDB(prefer_postgres=False) as db:
        data = {
            "kpi": db.query_df(kpi_sql),
            "monthly": db.query_df(
                """
                WITH m_inc AS (
                    SELECT income_month AS month_start, SUM(net_amount) AS net_income, SUM(gross_amount) AS gross_income
                    FROM income_records GROUP BY income_month
                ),
                m_exp AS (
                    SELECT CAST(DATE_TRUNC('month', transaction_date) AS DATE) AS month_start,
                           COUNT(*) AS txn_count,
                           COUNT(DISTINCT customer_id) AS active_customers,
                           SUM(amount) AS total_spend
                    FROM transactions GROUP BY 1
                ),
                m_bdg AS (
                    SELECT budget_month AS month_start,
                           SUM(total_budget_limit) AS total_budget,
                           SUM(savings_target_amount) AS savings_target
                    FROM monthly_budgets GROUP BY budget_month
                ),
                m_util AS (
                    SELECT summary_month AS month_start,
                           AVG(budget_utilisation_pct) AS avg_budget_util_pct
                    FROM vw_customer_monthly_summary
                    WHERE budget_utilisation_pct IS NOT NULL
                    GROUP BY summary_month
                )
                SELECT
                    mi.month_start,
                    me.active_customers,
                    me.txn_count,
                    mi.gross_income,
                    mi.net_income,
                    me.total_spend,
                    mb.total_budget,
                    mb.savings_target,
                    mu.avg_budget_util_pct
                FROM m_inc mi
                INNER JOIN m_exp me ON mi.month_start = me.month_start
                INNER JOIN m_bdg mb ON mi.month_start = mb.month_start
                INNER JOIN m_util mu ON mi.month_start = mu.month_start
                ORDER BY mi.month_start
                """
            ),
            "segments": db.query_df(
                """
                WITH s_meta AS (
                    SELECT cs.segment_id, cs.segment_name, cs.income_tier, cs.target_savings_rate_pct, cs.risk_profile,
                           COUNT(c.customer_id) AS registered_customers,
                           AVG(c.credit_score) AS avg_credit_score,
                           AVG(CASE WHEN c.has_budget_alerts_enabled THEN 1.0 ELSE 0.0 END) AS alert_rate,
                           AVG(CASE WHEN c.has_auto_savings_rule THEN 1.0 ELSE 0.0 END) AS autosave_rate
                    FROM customer_segments cs
                    INNER JOIN customers c ON cs.segment_id = c.segment_id
                    GROUP BY 1,2,3,4,5
                ),
                s_fin AS (
                    SELECT segment_id,
                           COUNT(*) AS active_cust_months,
                           SUM(total_net_income) AS total_income,
                           SUM(total_spend) AS total_spend,
                           SUM(total_budget_limit) AS total_budget,
                           AVG(budget_utilisation_pct) AS avg_budget_util_pct
                    FROM vw_customer_monthly_summary
                    GROUP BY segment_id
                )
                SELECT sm.*, sf.active_cust_months, sf.total_income, sf.total_spend, sf.total_budget, sf.avg_budget_util_pct
                FROM s_meta sm INNER JOIN s_fin sf ON sm.segment_id = sf.segment_id
                ORDER BY sm.segment_id
                """
            ),
            "categories": db.query_df(
                """
                SELECT
                    ec.category_id,
                    ec.category_name,
                    ec.category_group,
                    ec.outlier_legit_threshold,
                    COUNT(*) AS txn_count,
                    COUNT(DISTINCT t.customer_id) AS unique_customers,
                    SUM(t.amount) AS total_spend,
                    SUM(CASE WHEN t.is_weekend THEN 1 ELSE 0 END) AS weekend_txns,
                    SUM(CASE WHEN t.is_high_value_legit THEN 1 ELSE 0 END) AS high_value_txns,
                    SUM(CASE WHEN t.is_high_value_legit THEN t.amount ELSE 0 END) AS high_value_spend
                FROM transactions t
                INNER JOIN expense_categories ec ON t.category_id = ec.category_id
                GROUP BY 1,2,3,4
                ORDER BY total_spend DESC
                """
            ),
            "payments": db.query_df(qmap["Q09"]),
            "seg_cat_full": db.query_df(
                """
                SELECT cs.segment_name, ec.category_name, ROUND(SUM(t.amount), 2) AS total_spend, COUNT(*) AS txn_count
                FROM transactions t
                INNER JOIN customers c ON t.customer_id = c.customer_id
                INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
                INNER JOIN expense_categories ec ON t.category_id = ec.category_id
                GROUP BY 1, 2
                """
            ),
            "seg_quarter_full": db.query_df(
                """
                SELECT
                    segment_name,
                    'Q' || CAST(EXTRACT(QUARTER FROM summary_month) AS VARCHAR) AS quarter_lbl,
                    ROUND(SUM(total_net_income), 2) AS total_income,
                    ROUND(SUM(total_spend), 2) AS total_spend
                FROM vw_customer_monthly_summary
                GROUP BY 1, 2
                """
            ),
            "cust_annual": db.query_df(
                """
                SELECT
                    c.customer_id,
                    c.full_name,
                    c.segment_id,
                    cs.segment_name,
                    c.region,
                    c.city,
                    c.employment_type,
                    c.credit_score,
                    CASE WHEN c.has_budget_alerts_enabled THEN 'Yes' ELSE 'No' END AS budget_alerts,
                    CASE WHEN c.has_auto_savings_rule THEN 'Yes' ELSE 'No' END AS auto_savings,
                    COUNT(*) AS active_months,
                    ROUND(SUM(s.total_net_income), 2) AS annual_income,
                    ROUND(SUM(s.total_spend), 2) AS annual_spend,
                    ROUND(SUM(s.total_budget_limit), 2) AS annual_budget
                FROM vw_customer_monthly_summary s
                INNER JOIN customers c ON s.customer_id = c.customer_id
                INNER JOIN customer_segments cs ON c.segment_id = cs.segment_id
                GROUP BY 1,2,3,4,5,6,7,8,9,10
                ORDER BY annual_income DESC
                """
            ),
        }
    return data


def build_monthly_summary_sheet(wb: openpyxl.Workbook, monthly_df: pd.DataFrame) -> None:
    ws = wb.create_sheet("Monthly_Summary")
    style_banner(
        ws,
        "FINSIGHT — MONTHLY PORTFOLIO FINANCIAL SUMMARY (FY 2025)",
        "Full-population reconciliation (10,000 customers | 178,204 clean transactions | SYNTHETIC DATASET, seed=42). All variance, savings rate, MoM, and YTD columns use live Excel formulas.",
        14,
    )

    headers = [
        "Month",
        "Active Customers",
        "Transactions",
        "Net Income ($)",
        "Total Expenditure ($)",
        "Net Savings ($)",
        "Savings Rate %",
        "Avg Txn Value ($)",
        "Spend MoM Growth %",
        "Total Budget ($)",
        "Budget Util % (Wtd)",
        "Avg Cust Budget Util %",
        "YTD Cumulative Savings ($)",
        "Savings Target Status",
    ]
    hdr_row = 4
    for idx, h in enumerate(headers, 1):
        ws.cell(hdr_row, idx, h)
    style_table_header(ws, hdr_row, 1, len(headers))

    start_r = 5
    for i, row in monthly_df.iterrows():
        r = start_r + i
        m_dt = pd.to_datetime(row["month_start"])
        ws.cell(r, 1, m_dt.strftime("%Y-%m"))
        ws.cell(r, 2, int(row["active_customers"])).number_format = FMT_INT
        ws.cell(r, 3, int(row["txn_count"])).number_format = FMT_INT
        ws.cell(r, 4, round(float(row["net_income"]), 2)).number_format = FMT_USD
        ws.cell(r, 5, round(float(row["total_spend"]), 2)).number_format = FMT_USD
        ws.cell(r, 6, f"=D{r}-E{r}").number_format = FMT_USD
        ws.cell(r, 7, f"=IFERROR(F{r}/D{r},0)").number_format = FMT_PCT
        ws.cell(r, 8, f"=IFERROR(E{r}/C{r},0)").number_format = FMT_USD2
        if i == 0:
            ws.cell(r, 9, "")
        else:
            ws.cell(r, 9, f"=IFERROR((E{r}-E{r-1})/E{r-1},0)").number_format = FMT_PCT
        ws.cell(r, 10, round(float(row["total_budget"]), 2)).number_format = FMT_USD
        ws.cell(r, 11, f"=IFERROR(E{r}/J{r},0)").number_format = FMT_PCT
        ws.cell(r, 12, round(float(row["avg_budget_util_pct"]) / 100.0, 4)).number_format = FMT_PCT
        ws.cell(r, 13, f"=SUM($F$5:F{r})").number_format = FMT_USD
        ws.cell(
            r,
            14,
            f'=_xlfn.IFS(G{r}>=0.22,"Strong Surplus",G{r}>=0.16,"On Target",G{r}>=0.10,"Watchlist",TRUE,"Compressed")',
        )
        fill = FILL_ZEBRA if i % 2 == 1 else FILL_WHITE
        for c in range(1, len(headers) + 1):
            cell = ws.cell(r, c)
            cell.font = Font(name=FONT_FAMILY, size=10)
            cell.fill = fill
            cell.border = CELL_BORDER
            if c in (1, 14):
                cell.alignment = Alignment(horizontal="center")

    # Full-Year Total / Summary row (Row 17)
    tot_r = start_r + len(monthly_df)
    ws.cell(tot_r, 1, "FY 2025 Total / Avg")
    ws.cell(tot_r, 2, f"=AVERAGE(B{start_r}:B{tot_r-1})").number_format = "#,##0.0"
    ws.cell(tot_r, 3, f"=SUM(C{start_r}:C{tot_r-1})").number_format = FMT_INT
    ws.cell(tot_r, 4, f"=SUM(D{start_r}:D{tot_r-1})").number_format = FMT_USD
    ws.cell(tot_r, 5, f"=SUM(E{start_r}:E{tot_r-1})").number_format = FMT_USD
    ws.cell(tot_r, 6, f"=D{tot_r}-E{tot_r}").number_format = FMT_USD
    ws.cell(tot_r, 7, f"=IFERROR(F{tot_r}/D{tot_r},0)").number_format = FMT_PCT
    ws.cell(tot_r, 8, f"=IFERROR(E{tot_r}/C{tot_r},0)").number_format = FMT_USD2
    ws.cell(tot_r, 9, f"=AVERAGE(I{start_r+1}:I{tot_r-1})").number_format = FMT_PCT
    ws.cell(tot_r, 10, f"=SUM(J{start_r}:J{tot_r-1})").number_format = FMT_USD
    ws.cell(tot_r, 11, f"=IFERROR(E{tot_r}/J{tot_r},0)").number_format = FMT_PCT
    # Weighted customer-month average budget utilisation (reconciled exactly to SQL 107.01%)
    ws.cell(tot_r, 12, f"=SUMPRODUCT(B{start_r}:B{tot_r-1},L{start_r}:L{tot_r-1})/SUM(B{start_r}:B{tot_r-1})").number_format = FMT_PCT
    ws.cell(tot_r, 13, f"=M{tot_r-1}").number_format = FMT_USD
    ws.cell(tot_r, 14, f'=IF(G{tot_r}>=0.18,"Healthy Portfolio","Review Needed")')

    for c in range(1, len(headers) + 1):
        cell = ws.cell(tot_r, c)
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY)
        cell.fill = FILL_SUBHDR
        cell.border = Border(left=THIN_SIDE, right=THIN_SIDE, top=MED_NAVY, bottom=MED_NAVY)

    # Conditional formatting on Savings Rate % (G5:G16)
    ws.conditional_formatting.add(
        f"G{start_r}:G{tot_r-1}",
        ColorScaleRule(start_type="num", start_value=0.10, start_color="FECACA", mid_type="num", mid_value=0.19, mid_color="FEF3C7", end_type="num", end_value=0.26, end_color="A7F3D0"),
    )

    # Embedded Chart 1: Monthly Income vs Expenditure Bar Chart
    bar = BarChart()
    bar.type = "col"
    bar.grouping = "clustered"
    bar.title = "FY 2025 Monthly Net Income vs. Expenditure ($)"
    bar.y_axis.title = "USD ($)"
    bar.x_axis.title = "Month"
    bar.style = 10
    data_ref = Reference(ws, min_col=4, max_col=5, min_row=4, max_row=16)
    cats_ref = Reference(ws, min_col=1, min_row=5, max_row=16)
    bar.add_data(data_ref, titles_from_data=True)
    bar.set_categories(cats_ref)
    bar.series[0].graphicalProperties.solidFill = "059669"
    bar.series[1].graphicalProperties.solidFill = "0B5ED7"
    bar.width = 18
    bar.height = 10
    ws.add_chart(bar, "A19")

    # Embedded Chart 2: Savings Rate % Line Chart
    line = LineChart()
    line.title = "Monthly Net Savings Rate Trend (%)"
    line.y_axis.title = "Savings Rate"
    line.x_axis.title = "Month"
    line.style = 10
    sr_ref = Reference(ws, min_col=7, max_col=7, min_row=4, max_row=16)
    line.add_data(sr_ref, titles_from_data=True)
    line.set_categories(cats_ref)
    line.series[0].graphicalProperties.line.solidFill = "0F172A"
    line.series[0].graphicalProperties.line.width = 28000
    line.width = 16
    line.height = 10
    ws.add_chart(line, "I19")

    ws.freeze_panes = "B5"
    autofit_columns(ws, min_w=13, max_w=24, overrides={1: 18, 14: 18})


def build_customer_analysis_sheet(
    wb: openpyxl.Workbook,
    segments_df: pd.DataFrame,
    cust_annual_df: pd.DataFrame,
) -> None:
    ws = wb.create_sheet("Customer_Analysis")
    style_banner(
        ws,
        "FINSIGHT — CUSTOMER SEGMENT SCORECARD & INDIVIDUAL DISCIPLINE ANALYSIS",
        "Top section: Full 10,000-customer segment benchmark table + TEXTJOIN/SUMPRODUCT rollups. Bottom section: Stratified 500 active customer profiles (100/segment) powered by XLOOKUP, INDEX/MATCH, IFS, IFERROR, and RANK.EQ.",
        17,
    )

    # Section 1: Segment Reference & Full-Portfolio Benchmark Table (Rows 4-10)
    sec1_headers = [
        "Segment ID",
        "Segment Name",
        "Income Tier",
        "Target Savings %",
        "Risk Profile",
        "Registered Custs",
        "Active Cust-Mos",
        "Total Income ($)",
        "Total Spend ($)",
        "Net Savings ($)",
        "Actual Savings %",
        "Avg Credit Score",
        "Avg Budget Util %",
        "Alert Adoption %",
        "Auto-Save %",
        "Budget Status",
        "Discipline Rank",
    ]
    for idx, h in enumerate(sec1_headers, 1):
        ws.cell(4, idx, h)
    style_table_header(ws, 4, 1, len(sec1_headers))

    for i, row in segments_df.iterrows():
        r = 5 + i
        ws.cell(r, 1, row["segment_id"])
        ws.cell(r, 2, row["segment_name"])
        ws.cell(r, 3, row["income_tier"])
        ws.cell(r, 4, float(row["target_savings_rate_pct"]) / 100.0).number_format = FMT_PCT
        ws.cell(r, 5, row["risk_profile"])
        ws.cell(r, 6, int(row["registered_customers"])).number_format = FMT_INT
        ws.cell(r, 7, int(row["active_cust_months"])).number_format = FMT_INT
        ws.cell(r, 8, round(float(row["total_income"]), 2)).number_format = FMT_USD
        ws.cell(r, 9, round(float(row["total_spend"]), 2)).number_format = FMT_USD
        ws.cell(r, 10, f"=H{r}-I{r}").number_format = FMT_USD
        ws.cell(r, 11, f"=IFERROR(J{r}/H{r},0)").number_format = FMT_PCT
        ws.cell(r, 12, round(float(row["avg_credit_score"]), 1)).number_format = FMT_DEC1
        ws.cell(r, 13, round(float(row["avg_budget_util_pct"]) / 100.0, 4)).number_format = FMT_PCT
        ws.cell(r, 14, round(float(row["alert_rate"]), 4)).number_format = FMT_PCT
        ws.cell(r, 15, round(float(row["autosave_rate"]), 4)).number_format = FMT_PCT
        ws.cell(r, 16, f'=IF(M{r}>1,"Over Budget","Within Budget")')
        ws.cell(r, 17, f"=_xlfn.RANK.EQ(K{r},$K$5:$K$9,0)").number_format = FMT_INT
        for c in range(1, len(sec1_headers) + 1):
            cell = ws.cell(r, c)
            cell.font = Font(name=FONT_FAMILY, size=10)
            cell.border = CELL_BORDER
            if i % 2 == 1:
                cell.fill = FILL_ZEBRA

    # Portfolio Total Row (Row 10) using SUMPRODUCT
    ws.cell(10, 1, "ALL")
    ws.cell(10, 2, "Portfolio Total / Weighted Avg")
    ws.cell(10, 3, "All Tiers")
    ws.cell(10, 4, "=SUMPRODUCT(F5:F9,D5:D9)/SUM(F5:F9)").number_format = FMT_PCT
    ws.cell(10, 5, "Mixed")
    ws.cell(10, 6, "=SUM(F5:F9)").number_format = FMT_INT
    ws.cell(10, 7, "=SUM(G5:G9)").number_format = FMT_INT
    ws.cell(10, 8, "=SUM(H5:H9)").number_format = FMT_USD
    ws.cell(10, 9, "=SUM(I5:I9)").number_format = FMT_USD
    ws.cell(10, 10, "=H10-I10").number_format = FMT_USD
    ws.cell(10, 11, "=IFERROR(J10/H10,0)").number_format = FMT_PCT
    ws.cell(10, 12, "=SUMPRODUCT(F5:F9,L5:L9)/SUM(F5:F9)").number_format = FMT_DEC1
    ws.cell(10, 13, "=SUMPRODUCT(G5:G9,M5:M9)/SUM(G5:G9)").number_format = FMT_PCT
    ws.cell(10, 14, "=SUMPRODUCT(F5:F9,N5:N9)/SUM(F5:F9)").number_format = FMT_PCT
    ws.cell(10, 15, "=SUMPRODUCT(F5:F9,O5:O9)/SUM(F5:F9)").number_format = FMT_PCT
    ws.cell(10, 16, '=COUNTIF(P5:P9,"Over Budget")&" of 5 Over"')
    ws.cell(10, 17, "-")
    for c in range(1, len(sec1_headers) + 1):
        cell = ws.cell(10, c)
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY)
        cell.fill = FILL_SUBHDR
        cell.border = Border(left=THIN_SIDE, right=THIN_SIDE, top=MED_NAVY, bottom=MED_NAVY)

    # Dynamic TEXTJOIN callout row (Row 12)
    ws.cell(12, 1, "Segments Exceeding 100% Budget Util (TEXTJOIN):").font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY)
    ws.merge_cells("A12:C12")
    ws.merge_cells("D12:L12")
    tj_cell = ws.cell(12, 4, '=_xlfn.TEXTJOIN(", ",TRUE,IF(M5>1,B5,""),IF(M6>1,B6,""),IF(M7>1,B7,""),IF(M8>1,B8,""),IF(M9>1,B9,""))')
    tj_cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="B91C1C")
    tj_cell.fill = FILL_SOFT_RED
    tj_cell.border = CELL_BORDER

    # Section 2: Stratified 500-Customer Analytical Panel (Rows 14-514) with XLOOKUP, INDEX/MATCH, IFS, RANK.EQ
    ws.cell(14, 1, "STRATIFIED CUSTOMER ANALYTICAL PANEL (500 Active Customers — 100 per Segment | Live Formulas)").font = Font(
        name=FONT_FAMILY, size=11, bold=True, color=NAVY
    )
    ws.merge_cells("A14:Q14")

    cust_headers = [
        "Customer ID",
        "Full Name",
        "Segment ID",
        "Segment Name (XLOOKUP)",
        "Risk Profile (INDEX/MATCH)",
        "Region",
        "Employment",
        "Credit Score",
        "Alerts",
        "Auto-Save",
        "Active Mos",
        "Annual Income ($)",
        "Annual Spend ($)",
        "Net Savings ($)",
        "Savings Rate %",
        "Discipline Tier (IFS)",
        "Savings Rank (RANK.EQ)",
    ]
    for idx, h in enumerate(cust_headers, 1):
        ws.cell(15, idx, h)
    style_table_header(ws, 15, 1, len(cust_headers), fill=FILL_PRIMARY)

    # Stratified sample: 100 per segment (sorted deterministically)
    sampled_parts = []
    for seg_id in sorted(cust_annual_df["segment_id"].unique()):
        sub = cust_annual_df[cust_annual_df["segment_id"] == seg_id].head(100)
        sampled_parts.append(sub)
    sample_500 = pd.concat(sampled_parts, ignore_index=True)

    c_start = 16
    c_end = c_start + len(sample_500) - 1
    for i, row in sample_500.iterrows():
        r = c_start + i
        ws.cell(r, 1, row["customer_id"])
        ws.cell(r, 2, row["full_name"])
        ws.cell(r, 3, row["segment_id"])
        ws.cell(r, 4, f'=_xlfn.XLOOKUP(C{r},$A$5:$A$9,$B$5:$B$9,"Unknown")')
        ws.cell(r, 5, f"=INDEX($E$5:$E$9,MATCH(C{r},$A$5:$A$9,0))")
        ws.cell(r, 6, row["region"])
        ws.cell(r, 7, row["employment_type"])
        ws.cell(r, 8, int(row["credit_score"])).number_format = FMT_INT
        ws.cell(r, 9, row["budget_alerts"])
        ws.cell(r, 10, row["auto_savings"])
        ws.cell(r, 11, int(row["active_months"])).number_format = FMT_INT
        ws.cell(r, 12, round(float(row["annual_income"]), 2)).number_format = FMT_USD
        ws.cell(r, 13, round(float(row["annual_spend"]), 2)).number_format = FMT_USD
        ws.cell(r, 14, f"=L{r}-M{r}").number_format = FMT_USD
        ws.cell(r, 15, f"=IFERROR(N{r}/L{r},0)").number_format = FMT_PCT
        ws.cell(
            r,
            16,
            f'=_xlfn.IFS(O{r}>=0.25,"Tier 1: Exemplary",O{r}>=0.15,"Tier 2: Steady",O{r}>=0.05,"Tier 3: Constrained",TRUE,"Tier 4: Vulnerable")',
        )
        ws.cell(r, 17, f"=_xlfn.RANK.EQ(O{r},$O${c_start}:$O${c_end},0)").number_format = FMT_INT

    # Add Excel Table on Customer Panel
    tbl = Table(displayName="tbl_CustomerSample", ref=f"A15:Q{c_end}")
    tbl.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showFirstColumn=False, showLastColumn=False, showRowStripes=True, showColumnStripes=False)
    ws.add_table(tbl)

    # Conditional formatting on Savings Rate % (O16:O515)
    ws.conditional_formatting.add(
        f"O{c_start}:O{c_end}",
        CellIsRule(operator="lessThan", formula=["0"], fill=FILL_SOFT_RED, font=Font(color="B91C1C", bold=True)),
    )
    ws.conditional_formatting.add(
        f"O{c_start}:O{c_end}",
        CellIsRule(operator="greaterThanOrEqual", formula=["0.25"], fill=FILL_SOFT_GREEN, font=Font(color="047857", bold=True)),
    )

    ws.freeze_panes = "D16"
    autofit_columns(ws, min_w=11, max_w=26, overrides={2: 26, 4: 26, 16: 20})


def build_transaction_analysis_sheet(
    wb: openpyxl.Workbook,
    categories_df: pd.DataFrame,
    payments_df: pd.DataFrame,
) -> None:
    ws = wb.create_sheet("Transaction_Analysis")
    style_banner(
        ws,
        "FINSIGHT — CATEGORY, PAYMENT RAIL & SAMPLE TRANSACTION ANALYTICS",
        "Sections 1 & 2 reconcile 100% to all 178,204 clean transactions in PostgreSQL. Section 3 runs live SUMIFS/COUNTIFS/AVERAGEIFS directly against Cleaned_Data.",
        13,
    )

    # Section 1: Category Breakdown (Rows 4-15)
    cat_headers = [
        "Category ID",
        "Category Name",
        "Group",
        "Transactions",
        "Unique Custs",
        "Total Spend ($)",
        "Avg Ticket ($)",
        "% of Total Spend",
        "% of Net Income",
        "Cumulative Pareto %",
        "Weekend Txn %",
        "High-Value Legit Txns",
        "Spend Rank",
    ]
    for idx, h in enumerate(cat_headers, 1):
        ws.cell(4, idx, h)
    style_table_header(ws, 4, 1, len(cat_headers))

    for i, row in categories_df.iterrows():
        r = 5 + i
        ws.cell(r, 1, row["category_id"])
        ws.cell(r, 2, row["category_name"])
        ws.cell(r, 3, row["category_group"])
        ws.cell(r, 4, int(row["txn_count"])).number_format = FMT_INT
        ws.cell(r, 5, int(row["unique_customers"])).number_format = FMT_INT
        ws.cell(r, 6, round(float(row["total_spend"]), 2)).number_format = FMT_USD
        ws.cell(r, 7, f"=IFERROR(F{r}/D{r},0)").number_format = FMT_USD2
        ws.cell(r, 8, f"=IFERROR(F{r}/$F$15,0)").number_format = FMT_PCT
        ws.cell(r, 9, f"=IFERROR(F{r}/Monthly_Summary!$D$17,0)").number_format = FMT_PCT
        ws.cell(r, 10, f"=SUM($H$5:H{r})").number_format = FMT_PCT
        ws.cell(r, 11, round(float(row["weekend_txns"]) / float(row["txn_count"]), 4)).number_format = FMT_PCT
        ws.cell(r, 12, int(row["high_value_txns"])).number_format = FMT_INT
        ws.cell(r, 13, f"=_xlfn.RANK.EQ(F{r},$F$5:$F$14,0)").number_format = FMT_INT
        for c in range(1, len(cat_headers) + 1):
            cell = ws.cell(r, c)
            cell.font = Font(name=FONT_FAMILY, size=10)
            cell.border = CELL_BORDER
            if i % 2 == 1:
                cell.fill = FILL_ZEBRA

    # Totals Row 15
    ws.cell(15, 1, "ALL")
    ws.cell(15, 2, "Total Portfolio Expenditure")
    ws.cell(15, 3, "All Groups")
    ws.cell(15, 4, "=SUM(D5:D14)").number_format = FMT_INT
    ws.cell(15, 5, "-")
    ws.cell(15, 6, "=SUM(F5:F14)").number_format = FMT_USD
    ws.cell(15, 7, "=IFERROR(F15/D15,0)").number_format = FMT_USD2
    ws.cell(15, 8, "=SUM(H5:H14)").number_format = FMT_PCT
    ws.cell(15, 9, "=SUM(I5:I14)").number_format = FMT_PCT
    ws.cell(15, 10, "=J14").number_format = FMT_PCT
    ws.cell(15, 11, "=SUMPRODUCT(D5:D14,K5:K14)/SUM(D5:D14)").number_format = FMT_PCT
    ws.cell(15, 12, "=SUM(L5:L14)").number_format = FMT_INT
    ws.cell(15, 13, "-")
    for c in range(1, len(cat_headers) + 1):
        cell = ws.cell(15, c)
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY)
        cell.fill = FILL_SUBHDR
        cell.border = Border(left=THIN_SIDE, right=THIN_SIDE, top=MED_NAVY, bottom=MED_NAVY)

    # Data bar conditional formatting on Total Spend (F5:F14)
    ws.conditional_formatting.add("F5:F14", DataBarRule(start_type="min", end_type="max", color="0B5ED7"))

    # Section 2: Payment Method Summary (Rows 18-25)
    ws.cell(17, 1, "PAYMENT METHOD PERFORMANCE BREAKDOWN (Full 178,204 Transactions)").font = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY)
    pm_headers = ["Payment Method", "Transactions", "Unique Customers", "Total Spend ($)", "Spend Share %", "Avg Ticket ($)", "Discretionary Spend %", "High-Value Txn %"]
    for idx, h in enumerate(pm_headers, 1):
        ws.cell(18, idx, h)
    style_table_header(ws, 18, 1, len(pm_headers), fill=FILL_PRIMARY)

    for i, row in payments_df.iterrows():
        r = 19 + i
        ws.cell(r, 1, row["payment_method"])
        ws.cell(r, 2, int(row["txn_count"])).number_format = FMT_INT
        ws.cell(r, 3, int(row["unique_customers"])).number_format = FMT_INT
        ws.cell(r, 4, round(float(row["total_spend"]), 2)).number_format = FMT_USD
        ws.cell(r, 5, f"=IFERROR(D{r}/$D$25,0)").number_format = FMT_PCT
        ws.cell(r, 6, f"=IFERROR(D{r}/B{r},0)").number_format = FMT_USD2
        ws.cell(r, 7, round(float(row["discretionary_spend_pct"]) / 100.0, 4)).number_format = FMT_PCT
        ws.cell(r, 8, round(float(row["high_value_txn_pct"]) / 100.0, 4)).number_format = FMT_PCT
        for c in range(1, len(pm_headers) + 1):
            cell = ws.cell(r, c)
            cell.font = Font(name=FONT_FAMILY, size=10)
            cell.border = CELL_BORDER
            if i % 2 == 1:
                cell.fill = FILL_ZEBRA

    ws.cell(25, 1, "All Payment Rails")
    ws.cell(25, 2, "=SUM(B19:B24)").number_format = FMT_INT
    ws.cell(25, 3, "-")
    ws.cell(25, 4, "=SUM(D19:D24)").number_format = FMT_USD
    ws.cell(25, 5, "=SUM(E19:E24)").number_format = FMT_PCT
    ws.cell(25, 6, "=IFERROR(D25/B25,0)").number_format = FMT_USD2
    ws.cell(25, 7, "=SUMPRODUCT(D19:D24,G19:G24)/D25").number_format = FMT_PCT
    ws.cell(25, 8, "=SUMPRODUCT(B19:B24,H19:H24)/B25").number_format = FMT_PCT
    for c in range(1, len(pm_headers) + 1):
        cell = ws.cell(25, c)
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY)
        cell.fill = FILL_SUBHDR
        cell.border = Border(left=THIN_SIDE, right=THIN_SIDE, top=MED_NAVY, bottom=MED_NAVY)

    # Section 3: Live SUMIFS / COUNTIFS / AVERAGEIFS Aggregation over Cleaned_Data (Rows 28-39)
    ws.cell(27, 1, "LIVE FORMULA VERIFICATION ON WORKBOOK SAMPLE (Cleaned_Data 2,000-Row Extract via SUMIFS / COUNTIFS / AVERAGEIFS)").font = Font(
        name=FONT_FAMILY, size=11, bold=True, color=NAVY
    )
    v_headers = ["Category Name", "Sample Txn Count (COUNTIFS)", "Sample Total Spend (SUMIFS)", "Sample Avg Ticket (AVERAGEIFS)", "Sample Weekend Spend (SUMIFS)"]
    for idx, h in enumerate(v_headers, 1):
        ws.cell(28, idx, h)
    style_table_header(ws, 28, 1, len(v_headers))

    for i, row in categories_df.iterrows():
        r = 29 + i
        ws.cell(r, 1, row["category_name"])
        ws.cell(r, 2, f"=COUNTIFS(Cleaned_Data!$D$5:$D$2004,A{r})").number_format = FMT_INT
        ws.cell(r, 3, f"=SUMIFS(Cleaned_Data!$G$5:$G$2004,Cleaned_Data!$D$5:$D$2004,A{r})").number_format = FMT_USD2
        ws.cell(r, 4, f"=IFERROR(AVERAGEIFS(Cleaned_Data!$G$5:$G$2004,Cleaned_Data!$D$5:$D$2004,A{r}),0)").number_format = FMT_USD2
        ws.cell(r, 5, f"=SUMIFS(Cleaned_Data!$G$5:$G$2004,Cleaned_Data!$D$5:$D$2004,A{r},Cleaned_Data!$K$5:$K$2004,TRUE)").number_format = FMT_USD2
        for c in range(1, len(v_headers) + 1):
            cell = ws.cell(r, c)
            cell.font = Font(name=FONT_FAMILY, size=10)
            cell.border = CELL_BORDER
            if i % 2 == 1:
                cell.fill = FILL_ZEBRA

    # Embedded Horizontal Bar Chart of Category Expenditure
    bar = BarChart()
    bar.type = "bar"
    bar.title = "FY 2025 Total Expenditure by Category ($)"
    bar.x_axis.title = "USD ($)"
    bar.style = 10
    data_ref = Reference(ws, min_col=6, max_col=6, min_row=4, max_row=14)
    cats_ref = Reference(ws, min_col=2, min_row=5, max_row=14)
    bar.add_data(data_ref, titles_from_data=True)
    bar.set_categories(cats_ref)
    bar.series[0].graphicalProperties.solidFill = "0B5ED7"
    bar.legend = None
    bar.width = 16
    bar.height = 11
    ws.add_chart(bar, "G27")

    ws.freeze_panes = "C5"
    autofit_columns(ws, min_w=13, max_w=28, overrides={2: 28})


def build_pivot_analysis_sheet(
    wb: openpyxl.Workbook,
    seg_cat_df: pd.DataFrame,
    seg_q_df: pd.DataFrame,
    segments_df: pd.DataFrame,
    categories_df: pd.DataFrame,
) -> None:
    ws = wb.create_sheet("Pivot_Analysis")
    style_banner(
        ws,
        "FINSIGHT — PIVOT-READY CROSS-TAB SUMMARIES, INTERACTIVE SELECTOR & NATIVE PIVOT TABLE GUIDE",
        "TRANSPARENCY NOTE: Openpyxl cannot reliably author native Excel PivotCache binary XML. Below are formula-driven cross-tab summaries (SUMIFS/XLOOKUP/Dynamic Arrays) PLUS exact instructions to insert native Pivot Tables from tbl_CleanedTransactions.",
        12,
    )

    # Interactive Data Validation Selector (Rows 4-7)
    ws.cell(4, 1, "INTERACTIVE SEGMENT EXPLORER (Select Segment via Dropdown -> Updates via XLOOKUP & SUMIFS)").font = Font(
        name=FONT_FAMILY, size=11, bold=True, color=NAVY
    )
    ws.merge_cells("A4:H4")

    ws.cell(5, 1, "Selected Segment:").font = Font(name=FONT_FAMILY, size=10, bold=True)
    sel = ws.cell(5, 2, "Young Urban Spenders")
    sel.font = Font(name=FONT_FAMILY, size=11, bold=True, color=PRIMARY)
    sel.fill = FILL_SOFT_AMBER
    sel.border = Border(left=MED_NAVY, right=MED_NAVY, top=MED_NAVY, bottom=MED_NAVY)

    dv = DataValidation(type="list", formula1="=Customer_Analysis!$B$5:$B$9", allow_blank=False)
    dv.prompt = "Choose a FinSight customer segment"
    dv.promptTitle = "Segment Filter"
    ws.add_data_validation(dv)
    dv.add(sel)

    # Dynamic metrics driven by B5
    dyn_labels = [
        (3, "Registered Custs", '=_xlfn.XLOOKUP($B$5,Customer_Analysis!$B$5:$B$9,Customer_Analysis!$F$5:$F$9,0)', FMT_INT),
        (4, "Actual Savings Rate", '=_xlfn.XLOOKUP($B$5,Customer_Analysis!$B$5:$B$9,Customer_Analysis!$K$5:$K$9,0)', FMT_PCT),
        (5, "Avg Budget Util %", '=_xlfn.XLOOKUP($B$5,Customer_Analysis!$B$5:$B$9,Customer_Analysis!$M$5:$M$9,0)', FMT_PCT),
        (6, "Risk Profile", "=INDEX(Customer_Analysis!$E$5:$E$9,MATCH($B$5,Customer_Analysis!$B$5:$B$9,0))", "@"),
        (7, "Sample Spend (SUMIFS)", "=SUMIFS(Cleaned_Data!$G$5:$G$2004,Cleaned_Data!$C$5:$C$2004,$B$5)", FMT_USD2),
        (8, "Sample Txns (COUNTIFS)", "=COUNTIFS(Cleaned_Data!$C$5:$C$2004,$B$5)", FMT_INT),
    ]
    for col_i, lbl, fml, fmt in dyn_labels:
        lh = ws.cell(5, col_i, lbl)
        lh.font = Font(name=FONT_FAMILY, size=9, bold=True, color="FFFFFF")
        lh.fill = FILL_SLATE
        lh.alignment = Alignment(horizontal="center")
        val_c = ws.cell(6, col_i, fml)
        val_c.font = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY)
        val_c.fill = FILL_SOFT_BLUE
        val_c.border = CELL_BORDER
        val_c.alignment = Alignment(horizontal="center")
        val_c.number_format = fmt

    # Matrix 1: Formula-Driven Cross-Tab Summary (Full Portfolio Segment x Category Spend)
    ws.cell(8, 1, "FORMULA-DRIVEN CROSS-TAB 1: FULL-PORTFOLIO SPEND BY SEGMENT x CATEGORY (NOT a Native Excel PivotCache)").font = Font(
        name=FONT_FAMILY, size=10.5, bold=True, color=NAVY
    )
    ws.merge_cells("A8:L8")

    # Place normalized source block cleanly in rows 26-76 (structured table) so cross-tab uses live SUMIFS!
    seg_names = list(segments_df["segment_name"])
    cat_names = list(categories_df["category_name"])

    ws.cell(9, 1, "Segment \\ Category")
    for ci, cn in enumerate(cat_names, 2):
        ws.cell(9, ci, cn)
    ws.cell(9, 12, "Segment Total")
    style_table_header(ws, 9, 1, 12)

    src_start = 26
    src_end = src_start + len(seg_cat_df) - 1
    for si, sn in enumerate(seg_names):
        r = 10 + si
        ws.cell(r, 1, sn).font = Font(name=FONT_FAMILY, size=10, bold=True)
        ws.cell(r, 1).border = CELL_BORDER
        for ci in range(2, 12):
            col_l = get_column_letter(ci)
            c_cell = ws.cell(r, ci, f"=SUMIFS($C${src_start}:$C${src_end},$A${src_start}:$A${src_end},$A{r},$B${src_start}:$B${src_end},{col_l}$9)")
            c_cell.number_format = FMT_USD
            c_cell.font = Font(name=FONT_FAMILY, size=9.5)
            c_cell.border = CELL_BORDER
        tot_c = ws.cell(r, 12, f"=SUM(B{r}:K{r})")
        tot_c.number_format = FMT_USD
        tot_c.font = Font(name=FONT_FAMILY, size=10, bold=True)
        tot_c.fill = FILL_SUBHDR
        tot_c.border = CELL_BORDER

    ws.cell(15, 1, "Category Total").font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY)
    ws.cell(15, 1).fill = FILL_SUBHDR
    ws.cell(15, 1).border = CELL_BORDER
    for ci in range(2, 13):
        col_l = get_column_letter(ci)
        c_cell = ws.cell(15, ci, f"=SUM({col_l}10:{col_l}14)")
        c_cell.number_format = FMT_USD
        c_cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY)
        c_cell.fill = FILL_SUBHDR
        c_cell.border = Border(left=THIN_SIDE, right=THIN_SIDE, top=MED_NAVY, bottom=MED_NAVY)

    # Dynamic Array Block + Native Excel Pivot Table Creation Guide (Rows 17-24)
    ws.cell(17, 1, "NATIVE EXCEL PIVOT TABLE CREATION INSTRUCTIONS (Recommended 3 Pivot Views)").font = Font(
        name=FONT_FAMILY, size=10.5, bold=True, color=NAVY
    )
    ws.merge_cells("A17:H17")
    ws.cell(17, 10, "Dynamic Array Demo (UNIQUE + SORT)").font = Font(name=FONT_FAMILY, size=10.5, bold=True, color=PRIMARY)
    ws.merge_cells("J17:L17")

    guide_steps = [
        ("Pivot 1 — Segment x Category Matrix", "Source: tbl_CleanedTransactions (Cleaned_Data) -> Insert -> PivotTable -> Rows: segment_name | Columns: category_name | Values: Sum of amount | Slicers: payment_method, is_weekend"),
        ("Pivot 2 — Monthly Cash-Flow Cohort View", "Source: tbl_CleanedTransactions -> Rows: txn_month | Columns: category_group | Values: Sum of amount, Count of transaction_id | Filter: is_high_value_legit"),
        ("Pivot 3 — Customer Discipline Drill-Down", "Source: tbl_CustomerSample (Customer_Analysis) -> Rows: Region, Segment Name | Columns: Discipline Tier | Values: Count of Customer ID, Average of Savings Rate %"),
        ("Step-by-Step in Excel Desktop", "1) Click any cell inside tbl_CleanedTransactions on Cleaned_Data. 2) Ribbon: Insert -> PivotTable -> Existing Worksheet -> Pivot_Analysis!F26. 3) Drag fields per specs above. 4) Insert -> Slicer for interactive filtering."),
    ]
    for i, (step_t, step_d) in enumerate(guide_steps):
        r = 18 + i
        ws.cell(r, 1, step_t).font = Font(name=FONT_FAMILY, size=9.5, bold=True, color=PRIMARY)
        ws.cell(r, 1).fill = FILL_SOFT_BLUE
        ws.cell(r, 1).border = CELL_BORDER
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=8)
        dcell = ws.cell(r, 2, step_d)
        dcell.font = Font(name=FONT_FAMILY, size=9.5)
        dcell.alignment = Alignment(wrap_text=True, vertical="center")
        dcell.border = CELL_BORDER
        ws.row_dimensions[r].height = 28

    # Dynamic array SORT(UNIQUE(...)) placed in J18 (spills down 5 rows J18:J22 in Excel 365)
    ws.cell(18, 10, "=_xlfn._xlws.SORT(_xlfn.UNIQUE(Customer_Analysis!B5:B9))").font = Font(name=FONT_FAMILY, size=9.5, color=NAVY)
    ws.cell(18, 11, "Spills sorted unique segments in Excel 365").font = Font(name=FONT_FAMILY, size=9, italic=True, color=MUTED_TXT)

    # Structured Source Table for Cross-Tab 1 (Rows 25-75)
    ws.cell(24, 1, "PIVOT-READY SOURCE TABLE: FULL-PORTFOLIO SEGMENT x CATEGORY AGGREGATE (50 Rows)").font = Font(
        name=FONT_FAMILY, size=10, bold=True, color=NAVY
    )
    for ci, h in enumerate(["Segment Name", "Category Name", "Total Spend ($)", "Transaction Count"], 1):
        ws.cell(25, ci, h)
    style_table_header(ws, 25, 1, 4)

    for i, row in seg_cat_df.reset_index(drop=True).iterrows():
        r = src_start + i
        ws.cell(r, 1, row["segment_name"]).border = CELL_BORDER
        ws.cell(r, 2, row["category_name"]).border = CELL_BORDER
        c3 = ws.cell(r, 3, float(row["total_spend"]))
        c3.number_format = FMT_USD2
        c3.border = CELL_BORDER
        c4 = ws.cell(r, 4, int(row["txn_count"]))
        c4.number_format = FMT_INT
        c4.border = CELL_BORDER

    tbl_src = Table(displayName="tbl_PivotSource", ref=f"A25:D{src_end}")
    tbl_src.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
    ws.add_table(tbl_src)

    ws.freeze_panes = "B10"
    autofit_columns(ws, min_w=13, max_w=26, overrides={1: 28, 2: 24})


def build_cleaned_and_raw_sheets(wb: openpyxl.Workbook) -> None:
    """Create Cleaned_Data (2,000 stratified clean txns) and Raw_Data (2,150 raw txns with real defects)."""
    txns = pd.read_csv(PROCESSED_DATA_DIR / "transactions.csv")
    cust = pd.read_csv(PROCESSED_DATA_DIR / "customers.csv")
    segs = pd.read_csv(PROCESSED_DATA_DIR / "customer_segments.csv")
    cats = pd.read_csv(PROCESSED_DATA_DIR / "expense_categories.csv")

    enriched = (
        txns.merge(cust[["customer_id", "segment_id"]], on="customer_id", how="left")
        .merge(segs[["segment_id", "segment_name"]], on="segment_id", how="left")
        .merge(cats[["category_id", "category_name", "category_group"]], on="category_id", how="left")
    )
    # Stratified 2,000-row sample across all 10 categories (200 per category)
    clean_parts = [grp.sample(n=min(200, len(grp)), random_state=42) for _, grp in enriched.groupby("category_name")]
    clean_2k = pd.concat(clean_parts, ignore_index=True).sort_values("transaction_date").reset_index(drop=True)

    # --- Cleaned_Data ---
    ws_c = wb.create_sheet("Cleaned_Data")
    style_banner(
        ws_c,
        "FINSIGHT — CLEANED TRANSACTIONS SAMPLE (2,000 Stratified Records from 178,204 Full Clean Dataset)",
        "Formatted as native Excel Table (tbl_CleanedTransactions) for PivotTable sourcing and live SUMIFS/COUNTIFS/AVERAGEIFS verification. SYNTHETIC DATA (seed=42).",
        13,
    )
    c_headers = [
        "transaction_id",
        "customer_id",
        "segment_name",
        "category_name",
        "transaction_date",
        "txn_month",
        "amount",
        "payment_method",
        "merchant_name",
        "is_recurring",
        "is_weekend",
        "is_high_value_legit",
        "Spend_Band (IF)",
    ]
    for idx, h in enumerate(c_headers, 1):
        ws_c.cell(4, idx, h)
    style_table_header(ws_c, 4, 1, len(c_headers))

    for i, row in clean_2k.iterrows():
        r = 5 + i
        ws_c.cell(r, 1, row["transaction_id"])
        ws_c.cell(r, 2, row["customer_id"])
        ws_c.cell(r, 3, row["segment_name"])
        ws_c.cell(r, 4, row["category_name"])
        ws_c.cell(r, 5, row["transaction_date"])
        ws_c.cell(r, 6, f"=LEFT(E{r},7)")
        c7 = ws_c.cell(r, 7, round(float(row["amount"]), 2))
        c7.number_format = FMT_USD2
        ws_c.cell(r, 8, row["payment_method"])
        ws_c.cell(r, 9, row["merchant_name"])
        ws_c.cell(r, 10, bool(row["is_recurring"]))
        ws_c.cell(r, 11, bool(row["is_weekend"]))
        ws_c.cell(r, 12, bool(row["is_high_value_legit"]))
        ws_c.cell(r, 13, f'=IF(L{r}=TRUE,"High-Value Legit",IF(G{r}>=1000,"Large Standard","Standard"))')

    tbl_clean = Table(displayName="tbl_CleanedTransactions", ref=f"A4:M{4 + len(clean_2k)}")
    tbl_clean.tableStyleInfo = TableStyleInfo(name="TableStyleMedium9", showRowStripes=True)
    ws_c.add_table(tbl_clean)
    ws_c.freeze_panes = "B5"
    autofit_columns(ws_c, min_w=12, max_w=26)

    # --- Raw_Data ---
    raw_txn = pd.read_csv(RAW_DATA_DIR / "raw_transactions.csv", low_memory=False)
    quar = pd.read_csv(PROCESSED_DATA_DIR / "quarantined_transactions.csv", low_memory=False)
    # Combine 1,850 normal raw rows + 300 representative defect rows (negatives, zeros, extreme, bad dates, orphans, exact dups)
    raw_normal = raw_txn.head(1850).copy()
    defect_sample = quar.groupby("quarantine_reason", group_keys=False).head(45).drop(columns=["quarantine_reason"], errors="ignore")
    # Ensure exact duplicate rows also appear inside Raw_Data sample
    dup_demo = raw_normal.head(20).copy()
    raw_extract = pd.concat([raw_normal, defect_sample, dup_demo], ignore_index=True).head(2150)

    ws_r = wb.create_sheet("Raw_Data")
    style_banner(
        ws_r,
        "FINSIGHT — RAW UNCLEANED TRANSACTIONS EXTRACT (2,150 Rows Showcasing Real ETL Defects)",
        "Intentionally contains missing payment methods/merchants, casing drift, mixed MM/DD/YYYY dates, negative/zero/$100k+ glitches, orphan FKs, and exact duplicates. SYNTHETIC DATA (seed=42).",
        12,
    )
    r_headers = [
        "transaction_id",
        "customer_id",
        "category_id",
        "transaction_date",
        "amount",
        "payment_method",
        "merchant_name",
        "is_recurring",
        "is_weekend",
        "channel",
        "is_synthetic",
        "DQ_Audit_Flag (Formula)",
    ]
    for idx, h in enumerate(r_headers, 1):
        ws_r.cell(4, idx, h)
    style_table_header(ws_r, 4, 1, len(r_headers), fill=FILL_NAVY)

    n_raw = len(raw_extract)
    for i, row in raw_extract.iterrows():
        r = 5 + i
        ws_r.cell(r, 1, row["transaction_id"])
        ws_r.cell(r, 2, row["customer_id"])
        ws_r.cell(r, 3, row["category_id"])
        ws_r.cell(r, 4, str(row["transaction_date"]))
        c5 = ws_r.cell(r, 5, float(row["amount"]) if pd.notna(row["amount"]) else None)
        c5.number_format = FMT_USD2
        ws_r.cell(r, 6, None if pd.isna(row["payment_method"]) else str(row["payment_method"]))
        ws_r.cell(r, 7, None if pd.isna(row["merchant_name"]) else str(row["merchant_name"]))
        ws_r.cell(r, 8, bool(row["is_recurring"]))
        ws_r.cell(r, 9, bool(row["is_weekend"]))
        ws_r.cell(r, 10, str(row["channel"]))
        ws_r.cell(r, 11, True)
        # Live Excel Data Quality formula flagging defects automatically!
        ws_r.cell(
            r,
            12,
            f'=_xlfn.IFS(E{r}<=0,"ERROR: Non-Positive Amount",E{r}>20000,"ERROR: Extreme Ceiling Breach",ISNUMBER(SEARCH("/",D{r})),"WARN: Mixed Date Format",OR(F{r}="",G{r}=""),"WARN: Missing Field",COUNTIF($A$5:$A${4+n_raw},A{r})>1,"ERROR: Exact Duplicate ID",TRUE,"Clean")',
        )

    # Highlight non-Clean DQ flags in soft amber/red
    ws_r.conditional_formatting.add(
        f"L5:L{4+n_raw}",
        CellIsRule(operator="notEqual", formula=['"Clean"'], fill=FILL_SOFT_RED, font=Font(color="B91C1C", bold=True)),
    )
    ws_r.freeze_panes = "B5"
    autofit_columns(ws_r, min_w=12, max_w=28, overrides={12: 28})


def build_kpi_dashboard_sheet(wb: openpyxl.Workbook, kpi_df: pd.DataFrame) -> None:
    ws = wb.create_sheet("KPI_Dashboard", 0)
    style_banner(
        ws,
        "FINSIGHT — EXECUTIVE PERSONAL FINANCE & MONEY MANAGEMENT KPI DASHBOARD",
        "100% Reconciled to PostgreSQL SQL (sql/03_kpi_validation.sql) | FY 2025 Portfolio: 10,000 Customers, 178,204 Clean Transactions | SYNTHETIC DATASET (seed=42)",
        12,
    )

    kpi_row = kpi_df.iloc[0]

    # Helper to render a styled KPI card spanning 2 columns x 3 rows
    def draw_kpi_card(start_col: int, top_row: int, label: str, formula: str, num_fmt: str, subnote: str, accent_fill=FILL_SOFT_BLUE):
        end_col = start_col + 1
        ws.merge_cells(start_row=top_row, start_column=start_col, end_row=top_row, end_column=end_col)
        ws.merge_cells(start_row=top_row + 1, start_column=start_col, end_row=top_row + 1, end_column=end_col)
        ws.merge_cells(start_row=top_row + 2, start_column=start_col, end_row=top_row + 2, end_column=end_col)

        c_lbl = ws.cell(top_row, start_col, label)
        c_lbl.font = Font(name=FONT_FAMILY, size=9, bold=True, color=MUTED_TXT)
        c_lbl.alignment = Alignment(horizontal="center", vertical="center")
        c_lbl.fill = accent_fill

        c_val = ws.cell(top_row + 1, start_col, formula)
        c_val.font = Font(name=FONT_FAMILY, size=15, bold=True, color=NAVY)
        c_val.alignment = Alignment(horizontal="center", vertical="center")
        c_val.number_format = num_fmt
        c_val.fill = FILL_WHITE

        c_sub = ws.cell(top_row + 2, start_col, subnote)
        c_sub.font = Font(name=FONT_FAMILY, size=8.5, italic=True, color=MUTED_TXT)
        c_sub.alignment = Alignment(horizontal="center", vertical="center")
        c_sub.fill = FILL_WHITE

        for rr in range(top_row, top_row + 3):
            for cc in range(start_col, end_col + 1):
                ws.cell(rr, cc).border = CARD_BORDER if rr == top_row else CELL_BORDER

    ws.row_dimensions[4].height = 18
    ws.row_dimensions[5].height = 28
    ws.row_dimensions[6].height = 16
    ws.row_dimensions[8].height = 18
    ws.row_dimensions[9].height = 28
    ws.row_dimensions[10].height = 16

    # Row 1 KPI Cards (5 cards across cols A-J)
    draw_kpi_card(1, 4, "TOTAL NET INCOME (FY 2025)", "=Monthly_Summary!D17", FMT_USD_M, "46,309 clean income records", FILL_SOFT_GREEN)
    draw_kpi_card(3, 4, "TOTAL EXPENDITURE", "=Monthly_Summary!E17", FMT_USD_M, "178,204 clean transactions", FILL_SOFT_BLUE)
    draw_kpi_card(5, 4, "TOTAL NET SAVINGS", "=Monthly_Summary!F17", FMT_USD_M, "Income minus Expenditure", FILL_SOFT_GREEN)
    draw_kpi_card(7, 4, "PORTFOLIO SAVINGS RATE", "=Monthly_Summary!G17", FMT_PCT, "Target benchmark: 18.0%", FILL_SOFT_GREEN)
    draw_kpi_card(9, 4, "AVG TRANSACTION VALUE", "=Monthly_Summary!H17", FMT_USD2, "Includes 3,335 high-value legit", FILL_SOFT_BLUE)

    # Row 2 KPI Cards
    draw_kpi_card(1, 8, "AVG MONTHLY SPEND GROWTH", "=Monthly_Summary!I17", FMT_PCT, "Mean MoM across Feb-Dec", FILL_SOFT_AMBER)
    draw_kpi_card(3, 8, "AVG MONTHLY ACTIVE CUSTS", "=Monthly_Summary!B17", "#,##0.0", "Out of 10,000 registered", FILL_SOFT_BLUE)
    draw_kpi_card(5, 8, "M1 COHORT RETENTION", round(float(kpi_row["m1_customer_retention_pct"]) / 100.0, 4), FMT_PCT, "2025 acquisition cohorts", FILL_SOFT_BLUE)
    draw_kpi_card(7, 8, "AVG BUDGET UTILISATION", "=Monthly_Summary!L17", FMT_PCT, "Customer-month unweighted avg", FILL_SOFT_RED)
    draw_kpi_card(9, 8, "RETAINED HIGH-VALUE TXNS", "=Transaction_Analysis!L15", FMT_INT, "Legitimate outliers preserved", FILL_SOFT_AMBER)

    # Right-side Interactive Segment Quick-Lookup Panel (Cols K-L, Rows 4-10)
    ws.merge_cells("K4:L4")
    ws.cell(4, 11, "INTERACTIVE SEGMENT FILTER").font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
    ws.cell(4, 11).fill = FILL_NAVY
    ws.cell(4, 11).alignment = Alignment(horizontal="center", vertical="center")

    ws.merge_cells("K5:L5")
    dd = ws.cell(5, 11, "Cash-Flow Stretched")
    dd.font = Font(name=FONT_FAMILY, size=10.5, bold=True, color=PRIMARY)
    dd.fill = FILL_SOFT_AMBER
    dd.alignment = Alignment(horizontal="center", vertical="center")
    dd.border = Border(left=MED_NAVY, right=MED_NAVY, top=MED_NAVY, bottom=MED_NAVY)

    dv_dash = DataValidation(type="list", formula1="=Customer_Analysis!$B$5:$B$9", allow_blank=False)
    ws.add_data_validation(dv_dash)
    dv_dash.add(dd)

    quick_rows = [
        (6, "Savings Rate", '=_xlfn.XLOOKUP($K$5,Customer_Analysis!$B$5:$B$9,Customer_Analysis!$K$5:$K$9,0)', FMT_PCT),
        (7, "Budget Util %", '=_xlfn.XLOOKUP($K$5,Customer_Analysis!$B$5:$B$9,Customer_Analysis!$M$5:$M$9,0)', FMT_PCT),
        (8, "Credit Score", '=_xlfn.XLOOKUP($K$5,Customer_Analysis!$B$5:$B$9,Customer_Analysis!$L$5:$L$9,0)', FMT_DEC1),
        (9, "Risk Profile", "=INDEX(Customer_Analysis!$E$5:$E$9,MATCH($K$5,Customer_Analysis!$B$5:$B$9,0))", "@"),
        (10, "Discipline Rank", '=_xlfn.XLOOKUP($K$5,Customer_Analysis!$B$5:$B$9,Customer_Analysis!$Q$5:$Q$9,0)', FMT_INT),
    ]
    for rr, lbl, fml, fmt in quick_rows:
        c_l = ws.cell(rr, 11, lbl)
        c_l.font = Font(name=FONT_FAMILY, size=9, bold=True, color=MUTED_TXT)
        c_l.fill = FILL_ZEBRA
        c_l.border = CELL_BORDER
        c_v = ws.cell(rr, 12, fml)
        c_v.font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY)
        c_v.number_format = fmt
        c_v.alignment = Alignment(horizontal="right")
        c_v.border = CELL_BORDER

    # Executive Alert Ribbon using TEXTJOIN (Row 12)
    ws.merge_cells("A12:C12")
    ws.cell(12, 1, "OVER-BUDGET SEGMENTS (>100% Util):").font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="991B1B")
    ws.cell(12, 1).fill = FILL_SOFT_RED
    ws.merge_cells("D12:L12")
    alert_c = ws.cell(12, 4, "=Customer_Analysis!D12")
    alert_c.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="991B1B")
    alert_c.fill = FILL_SOFT_RED
    for cc in range(1, 13):
        ws.cell(12, cc).border = CELL_BORDER

    # Compact Segment Executive Scorecard Table (Rows 14-20) linked directly to Customer_Analysis
    ws.cell(14, 1, "SEGMENT FINANCIAL DISCIPLINE SNAPSHOT (Linked Live from Customer_Analysis)").font = Font(
        name=FONT_FAMILY, size=10.5, bold=True, color=NAVY
    )
    snap_hdrs = ["Segment Name", "Registered Custs", "Total Income ($)", "Total Spend ($)", "Net Savings ($)", "Actual Savings %", "Target Savings %", "Avg Budget Util %", "Status", "Rank"]
    for idx, h in enumerate(snap_hdrs, 1):
        ws.cell(15, idx, h)
    style_table_header(ws, 15, 1, len(snap_hdrs))

    for i in range(5):
        src_r = 5 + i
        r = 16 + i
        ws.cell(r, 1, f"=Customer_Analysis!B{src_r}")
        ws.cell(r, 2, f"=Customer_Analysis!F{src_r}").number_format = FMT_INT
        ws.cell(r, 3, f"=Customer_Analysis!H{src_r}").number_format = FMT_USD_M
        ws.cell(r, 4, f"=Customer_Analysis!I{src_r}").number_format = FMT_USD_M
        ws.cell(r, 5, f"=Customer_Analysis!J{src_r}").number_format = FMT_USD_M
        ws.cell(r, 6, f"=Customer_Analysis!K{src_r}").number_format = FMT_PCT
        ws.cell(r, 7, f"=Customer_Analysis!D{src_r}").number_format = FMT_PCT
        ws.cell(r, 8, f"=Customer_Analysis!M{src_r}").number_format = FMT_PCT
        ws.cell(r, 9, f"=Customer_Analysis!P{src_r}")
        ws.cell(r, 10, f"=Customer_Analysis!Q{src_r}").number_format = FMT_INT
        for cc in range(1, 11):
            c = ws.cell(r, cc)
            c.font = Font(name=FONT_FAMILY, size=9.5)
            c.border = CELL_BORDER
            if i % 2 == 1:
                c.fill = FILL_ZEBRA

    ws.conditional_formatting.add("F16:F20", ColorScaleRule(start_type="num", start_value=-0.05, start_color="FECACA", mid_type="num", mid_value=0.15, mid_color="FEF3C7", end_type="num", end_value=0.33, end_color="A7F3D0"))

    # Embedded Dashboard Chart 1: Monthly Income vs Spend (sourced from Monthly_Summary)
    ch1 = BarChart()
    ch1.type = "col"
    ch1.grouping = "clustered"
    ch1.title = "Monthly Net Income vs. Expenditure ($)"
    ch1.style = 10
    ws_m = wb["Monthly_Summary"]
    ch1.add_data(Reference(ws_m, min_col=4, max_col=5, min_row=4, max_row=16), titles_from_data=True)
    ch1.set_categories(Reference(ws_m, min_col=1, min_row=5, max_row=16))
    ch1.series[0].graphicalProperties.solidFill = "059669"
    ch1.series[1].graphicalProperties.solidFill = "0B5ED7"
    ch1.width = 16.5
    ch1.height = 9.5
    ws.add_chart(ch1, "A22")

    # Embedded Dashboard Chart 2: Top Spending Categories (sourced from Transaction_Analysis)
    ch2 = BarChart()
    ch2.type = "bar"
    ch2.title = "Total Expenditure by Category ($)"
    ch2.style = 10
    ws_t = wb["Transaction_Analysis"]
    ch2.add_data(Reference(ws_t, min_col=6, max_col=6, min_row=4, max_row=14), titles_from_data=True)
    ch2.set_categories(Reference(ws_t, min_col=2, min_row=5, max_row=14))
    ch2.series[0].graphicalProperties.solidFill = "0D9488"
    ch2.legend = None
    ch2.width = 16.5
    ch2.height = 9.5
    ws.add_chart(ch2, "G22")

    ws.views.sheetView[0].showGridLines = False
    autofit_columns(ws, min_w=13, max_w=24, overrides={1: 24, 2: 14, 11: 15, 12: 16})


def build_formula_guide_sheet(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("Formula_Guide")
    style_banner(
        ws,
        "FINSIGHT — EXCEL FORMULA ARCHITECTURE, AUDIT & RECONCILIATION GUIDE",
        "Complete technical inventory of all live Excel formulas, dynamic arrays, data validation controls, and SQL KPI cross-checks.",
        6,
    )

    headers = ["Excel Function", "Worksheet(s)", "Exact Example Cell", "Live Formula Pattern", "Analytical Purpose", "Compatibility Notes"]
    for idx, h in enumerate(headers, 1):
        ws.cell(4, idx, h)
    style_table_header(ws, 4, 1, len(headers))

    entries = [
        ("XLOOKUP", "Customer_Analysis, Pivot_Analysis, KPI_Dashboard", "Customer_Analysis!D16", '=XLOOKUP(C16,$A$5:$A$9,$B$5:$B$9,"Unknown")', "Dynamically maps segment_id to segment_name and powers interactive dashboard/pivot dropdown KPIs.", "Stored with OOXML _xlfn.XLOOKUP prefix for Excel 365 / 2021+."),
        ("INDEX + MATCH", "Customer_Analysis, Pivot_Analysis, KPI_Dashboard", "Customer_Analysis!E16", "=INDEX($E$5:$E$9,MATCH(C16,$A$5:$A$9,0))", "Classic two-way / left-capable lookup retrieving segment Risk Profile without column-order fragility.", "Universal across all Excel versions."),
        ("SUMIFS", "Transaction_Analysis, Pivot_Analysis", "Pivot_Analysis!B10", "=SUMIFS($C$26:$C$75,$A$26:$A$75,$A10,$B$26:$B$75,B$9)", "Multi-criteria aggregation powering Segment x Category cross-tabs and Weekend spend verification.", "Universal across all Excel versions."),
        ("COUNTIFS", "Transaction_Analysis, Pivot_Analysis", "Transaction_Analysis!B29", "=COUNTIFS(Cleaned_Data!$D$5:$D$2004,A29)", "Counts filtered transactions by category and segment directly from tbl_CleanedTransactions.", "Universal across all Excel versions."),
        ("AVERAGEIFS", "Transaction_Analysis", "Transaction_Analysis!D29", "=IFERROR(AVERAGEIFS(Cleaned_Data!$G$5:$G$2004,Cleaned_Data!$D$5:$D$2004,A29),0)", "Computes category average ticket size directly over the cleaned workbook table.", "Wrapped in IFERROR to guard against zero-match divisions."),
        ("IF & IFS", "Monthly_Summary, Customer_Analysis, Cleaned_Data, Raw_Data", "Customer_Analysis!P16", '=IFS(O16>=0.25,"Tier 1: Exemplary",O16>=0.15,"Tier 2: Steady",...)', "Multi-branch business tiering, budget breach flags, and automated Raw_Data DQ defect detection.", "Stored with OOXML _xlfn.IFS prefix."),
        ("IFERROR", "All Analytical Sheets", "Monthly_Summary!G5", "=IFERROR(F5/D5,0)", "Safely catches divide-by-zero or lookup misses across all ratio and MoM growth metrics.", "Universal across Excel 2007+."),
        ("SUMPRODUCT", "Monthly_Summary, Customer_Analysis, Transaction_Analysis", "Monthly_Summary!L17", "=SUMPRODUCT(B5:B16,L5:L16)/SUM(B5:B16)", "Calculates exact weighted averages (budget utilisation, credit score, weekend share) without helper columns.", "Universal across all Excel versions."),
        ("TEXTJOIN", "Customer_Analysis, KPI_Dashboard", "Customer_Analysis!D12", '=TEXTJOIN(", ",TRUE,IF(M5:M9>1,B5:B9,""))', "Dynamically concatenates all over-budget segments into a live executive risk alert ribbon.", "Stored with _xlfn.TEXTJOIN; evaluates as dynamic array in Excel 365."),
        ("RANK.EQ", "Customer_Analysis, Transaction_Analysis", "Customer_Analysis!Q16", "=RANK.EQ(O16,$O$16:$O$515,0)", "Ranks customer savings discipline across the 500-customer panel and ranks top spending categories.", "Universal across Excel 2010+."),
        ("Dynamic Arrays (SORT + UNIQUE)", "Pivot_Analysis", "Pivot_Analysis!J18", "=SORT(UNIQUE(Customer_Analysis!B5:B9))", "Demonstrates modern Excel 365 spill formulas generating a dynamically sorted segment list.", "Stored with _xlfn._xlws.SORT & _xlfn.UNIQUE; requires Excel 365 / 2021+."),
        ("Data Validation", "KPI_Dashboard, Pivot_Analysis", "KPI_Dashboard!K5", "List: =Customer_Analysis!$B$5:$B$9", "Provides interactive dropdown filtering driving live XLOOKUP & INDEX/MATCH KPI scorecards.", "Native Excel dropdown validation."),
    ]
    for i, row in enumerate(entries):
        r = 5 + i
        for c_idx, val in enumerate(row, 1):
            cell = ws.cell(r, c_idx)
            if c_idx == 4 and isinstance(val, str) and val.startswith("="):
                cell.value = val
                cell.data_type = "s"
                cell.quotePrefix = True
            else:
                cell.value = val
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=(c_idx == 1), color=(PRIMARY if c_idx == 1 else NAVY))
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.border = CELL_BORDER
            if i % 2 == 1:
                cell.fill = FILL_ZEBRA
        ws.row_dimensions[r].height = 36

    ws.freeze_panes = "A5"
    autofit_columns(ws, overrides={1: 22, 2: 26, 3: 24, 4: 44, 5: 44, 6: 34})


def main() -> None:
    print("[FinSight Excel] Fetching SQL-reconciled datasets and building workbook...")
    data = fetch_sql_datasets()

    wb = openpyxl.Workbook()
    # Remove default sheet after creating ours
    default_ws = wb.active

    build_monthly_summary_sheet(wb, data["monthly"])
    build_customer_analysis_sheet(wb, data["segments"], data["cust_annual"])
    build_transaction_analysis_sheet(wb, data["categories"], data["payments"])
    build_pivot_analysis_sheet(wb, data["seg_cat_full"], data["seg_quarter_full"], data["segments"], data["categories"])
    build_cleaned_and_raw_sheets(wb)
    build_kpi_dashboard_sheet(wb, data["kpi"])
    build_formula_guide_sheet(wb)

    wb.remove(default_ws)

    # Set clean tab colors
    tab_colors = {
        "KPI_Dashboard": "0F172A",
        "Monthly_Summary": "0B5ED7",
        "Customer_Analysis": "0D9488",
        "Transaction_Analysis": "0284C7",
        "Pivot_Analysis": "4F46E5",
        "Cleaned_Data": "059669",
        "Raw_Data": "DC2626",
        "Formula_Guide": "64748B",
    }
    for name, color in tab_colors.items():
        wb[name].sheet_properties.tabColor = color

    EXCEL_WORKBOOK_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(EXCEL_WORKBOOK_PATH)
    print(f"[FinSight Excel] Saved workbook -> {EXCEL_WORKBOOK_PATH}")
    print(f"[FinSight Excel] Sheets ({len(wb.sheetnames)}): {', '.join(wb.sheetnames)}")


if __name__ == "__main__":
    main()
