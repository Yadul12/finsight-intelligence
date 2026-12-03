"""Helper script to render docs/executive_business_report.md directly from verified JSON insights."""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import DOCS_DIR, PROCESSED_DATA_DIR


def main() -> None:
    insights = json.load(open(PROCESSED_DATA_DIR / "executive_insights.json", encoding="utf-8"))
    sql_rep = json.load(open(PROCESSED_DATA_DIR / "sql_execution_report.json", encoding="utf-8"))
    kv = sql_rep["kpi_validation"]

    lines = [
        "# FinSight — Executive Business Intelligence & Product Strategy Report",
        "",
        "> **Synthetic Data Disclosure:** All figures, cohorts, and customer behaviors analyzed in this report originate from FinSight's deterministic **synthetic FY 2025 dataset** (`seed=42`, `is_synthetic=TRUE`, 10,000 registered customers, 178,204 clean transactions). Simulated findings illustrate senior fintech analytical methodology and must not be represented as live customer behavior.",
        "",
        "---",
        "",
        "## Executive Portfolio Snapshot (FY 2025 — SQL Reconciled)",
        "",
        "| Portfolio KPI | Verified FY 2025 Value | Analytical Signal |",
        "|---|---:|---|",
        f"| **Total Net Income** | **${float(kv['total_income']):,.2f}** | 46,309 clean income records across 5 streams |",
        f"| **Total Expenditure** | **${float(kv['total_expenditure']):,.2f}** | 178,204 clean transactions (incl. 3,335 high-value legit) |",
        f"| **Total Net Savings** | **${float(kv['total_savings']):,.2f}** | Positive aggregate surplus masks negative-saving tail |",
        f"| **Portfolio Savings Rate** | **{float(kv['savings_rate_pct']):.2f}%** | Wide 35+ pp spread between top and bottom segments |",
        f"| **Average Transaction Value** | **${float(kv['avg_transaction_value']):,.2f}** | Right-skewed by rent, travel, medical, and tuition |",
        f"| **Average Monthly Spend Growth** | **+{float(kv['avg_monthly_spending_growth_pct']):.2f}%** | Cohort expansion plus Q4 retail surge |",
        f"| **Average Monthly Active Customers** | **{float(kv['avg_monthly_active_customers']):,.1f}** | ~33.5% MAU of 10,000 registered base |",
        f"| **Month-1 Cohort Retention (2025)** | **{float(kv['m1_customer_retention_pct']):.2f}%** | Steepest lifecycle attrition occurs in first 30 days |",
        f"| **Average Budget Utilisation** | **{float(kv['avg_budget_utilisation_pct']):.2f}%** | Weighted: {float(kv['weighted_budget_utilisation_pct']):.2f}%; 4 of 5 segments exceed 100% |",
        "",
        "---",
        "",
        "## Analytical Findings & Product Intervention Blueprint (12 Business Questions)",
        "",
        "> **Causal Standard:** Every observational pattern below explicitly separates **correlation from causation**. No intervention is claimed to have improved retention or savings without an experimental readout (A/B test, encouragement RCT, or stepped-wedge design).",
        "",
    ]

    for ins in insights:
        lines.extend(
            [
                f"### {ins['id']} — {ins['business_question']}",
                f"**Analytical Domain:** `{ins['category']}`",
                "",
                f"- **Analytical Observation:** {ins['observation']}",
                f"- **Supporting Metric:** `{ins['supporting_metric']}`",
                f"- **Business Interpretation:** {ins['interpretation']}",
                f"- **Possible Product Intervention:** {ins['intervention']}",
                f"- **Measurement Method (Experiment Evaluation):** {ins['measurement_method']}",
                f"- **Correlation vs. Causation Boundary:** *{ins['causal_caveat']}*",
                "",
                "---",
                "",
            ]
        )

    lines.extend(
        [
            "## Prioritized 90-Day Product Experimentation Roadmap",
            "",
            "| Priority | Target Cohort | Proposed Experiment | Primary Success Metric | Guardrail Metric |",
            "|---|---|---|---|---|",
            "| **P0** | New 2026 Acquisition Cohorts (Day 1–30) | 30-Day Activation Playbook + Payday Auto-Save Encouragement RCT | M1 & M3 Cohort Retention (+2.5 pp MDE) | Notification opt-out rate < 8% |",
            "| **P0** | Young Urban Spenders (n = 2,596) | Friday Afternoon Safe-to-Spend Digest + Discretionary Pacing Cap | Weekend discretionary spend & H2 savings drift | App engagement frequency |",
            "| **P1** | Cash-Flow Stretched (n = 1,475) | Essential Bill-Smoothing Calendar + $250 Micro-Emergency Buffer | Deficit-month incidence & Stress Score reduction | Zero increase in churn / overdraft fees |",
            "| **P1** | Multi-Month Users Crossing -4 pp Drift | Rolling 3M Savings Drift Early-Warning + Q4 Holiday Sinking Fund | Q4 net savings rate & budget adherence | Alert dismissal rate |",
            "| **P2** | Heavy Credit Card & Variable Earners | 'True Available Cash' Card Tracker + Percentage Income Smoothing | Over-budget month rate & monthly savings SD | Card linkage retention |",
        ]
    )

    out_path = DOCS_DIR / "executive_business_report.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[FinSight Docs] Wrote executive report -> {out_path}")


if __name__ == "__main__":
    main()
