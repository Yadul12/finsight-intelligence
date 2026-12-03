# FinSight — Analytical Methodology & Data Governance

## 1. Synthetic Dataset Engineering (`seed=42`)
All customer profiles, income streams, budgets, and transactions in FinSight are **100% synthetic** (`is_synthetic=True`). Rather than drawing independent random numbers, the simulator models economically linked household cash flows:
- **Cohort & Tenure Structure:** 6,000 existing customers onboarded across 2024 (providing a realistic Jan 2025 baseline) plus 4,000 newly acquired customers spread uniformly across Jan–Dec 2025 (~333/month) to power an unbiased 12-month cohort retention matrix.
- **Behavioral Heterogeneity:** Five segments span high-capacity savers (`Affluent Wealth Builders`, target 30% savings) to strained households (`Cash-Flow Stretched`, target 8% savings), with segment-specific category shares, weekend discretionary affinity (`Dining` & `Entertainment` ~54% weekend share), Q4 holiday retail surges, summer travel spikes, and a latent H2 savings-erosion sub-cohort (~18% overall, concentrated in `Young Urban Spenders` and `Cash-Flow Stretched`).
- **Controlled Raw Data Defects:** Intentional defects (exact PK duplicates, payment-gateway near-duplicates, missing demographics/payment methods/merchants/savings targets, city typos, casing drift, mixed `MM/DD/YYYY` dates, negative/zero/$100k+ amount glitches, out-of-range dates, orphan FKs) are injected exclusively into `data/raw/*.csv` so the ETL workflow is demonstrably tested end-to-end.

---

## 2. ETL Cleaning & Imputation Rationale (`src/etl/clean_and_validate.py`)
| Defect Type | Volume Detected | Cleaning Action | Analytical Rationale |
|---|---|---|---|
| **Exact Duplicate IDs** | 1,200 txns, 180 income, 140 budgets | Keep first occurrence; quarantine duplicates | Eliminates ingestion replay double-counting |
| **Near-Duplicate Gateway Posts** | 720 txns | Deduplicate on `(customer_id, category_id, date, amount, merchant_name)` excluding `"Unclassified Merchant"` | Catches payment-processor double charges with distinct transaction IDs |
| **Missing `age` / `credit_score`** | 300 / 350 customers | **Segment-stratified median** imputation | Preserves distinct demographic and credit risk distributions across segments |
| **Missing `employment_type` / `city`** | 200 / 250 customers | **Segment / region mode** after trimming & typo mapping (`San Fransisco` -> `San Francisco`) | Prevents dropping ~10% of valid customer records |
| **Missing `payment_method`** | ~3,900 txns | **Category-stratified mode** after casing canonicalization | Respects real rail affinity (Bank Transfer for Rent vs. Credit Card for Dining) |
| **Missing `merchant_name`** | ~3,200 txns | Explicit `"Unclassified Merchant"` label | Preserves spend dollars while flagging unknown merchant provenance transparently |
| **Missing `savings_target_amount`** | ~1,200 budgets | Imputed via `total_budget_limit * r / (1 - r)` using segment target rate `r` | Mathematically consistent with customer's planned spending limit |
| **True Data Errors** | 757 txns (380 negative, 120 zero, 90 orphan FK, 85 impossible ceiling, 82 bad dates) | Quarantined to `quarantined_transactions.csv` with explicit `quarantine_reason` | Protects database FK/CHECK constraints and prevents astronomical spend distortion |

---

## 3. Outlier Triage: Never Blindly Remove Outliers
Consumer financial transactions follow a heavy right-tailed distribution. Applying naive univariate trimming (`amount > Q3 + 1.5 * IQR` or `Z > 3`) silently deletes legitimate international travel, medical procedures, university tuition, and rent deposits — artificially inflating household savings rates.

FinSight uses **two-tier domain-calibrated triage** defined on `expense_categories`:
1. **Hard Implausibility Ceiling (`error_ceiling_amount`)**: Transactions violating physical/domain plausibility (e.g., `$250,000` at a coffee shop) are quarantined as `impossible_magnitude_error`.
2. **Legitimate High-Value Threshold (`outlier_legit_threshold`)**: Transactions between the category's ~98th–99th percentile threshold and hard ceiling (**3,335 transactions totaling `$9.13M`**) are **RETAINED** in all financial totals and explicitly flagged (`is_high_value_legit = TRUE`) so analysts and Streamlit users can inspect sensitivity without corrupting true cash flow.

---

## 4. Analytical Models & Scoring Frameworks
- **Composite Financial Discipline Score (0–100):**
  - `40%` Savings Rate component (linearly scaled `0%..35%`)
  - `30%` Budget Adherence component (`100%` score at `<=90%` utilisation, tapering to `0` at `>=125%`)
  - `15%` Credit Health component (scaled `500..850`)
  - `15%` Deficit Avoidance component (`1 - deficit_months / active_months`)
- **Unsupervised Behavioral Clustering:** Numerical features (`monthly_avg_income`, `savings_rate_pct`, `avg_budget_util`, `discretionary_share_pct`, `active_months`, `credit_score`) are standardized via `StandardScaler`, clustered via K-Means across `k = 2..6` selecting optimal `k` via maximum Silhouette Score, and projected onto 2D via PCA for visual cluster inspection.
- **Declining Savings Rate Velocity:** For customers with `>= 4` active months, compares their most recent rolling 3-month savings rate against their full-year baseline (`drift <= -5.0 pp` flagged as declining; `<= -10.0 pp` flagged severe) alongside consecutive two-period `LAG()` drops.
- **Unbiased Cohort Retention:** Restricts every Month-`k` survival denominator exclusively to acquisition cohorts with `>= k` observable months inside FY 2025 to prevent right-censoring bias.

---

## 5. Causal Discipline (Correlation vs. Causation)
Throughout FinSight, observational associations (such as Budget Alert & Auto-Savings adopters exhibiting a **+16.98 pp higher portfolio savings rate**) are explicitly treated as **hypotheses, never causal proof**. Stratified analysis in Notebook Section 7 confirms substantial segment confounding (higher-income segments self-select into alerts at >2x the rate of strained segments). Every proposed product intervention in [`docs/executive_business_report.md`](./executive_business_report.md) therefore requires a **randomized controlled experiment (A/B test, encouragement RCT, or stepped-wedge rollout)** before claiming lift.
