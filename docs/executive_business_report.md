# FinSight — Executive Business Intelligence & Product Strategy Report

> **Synthetic Data Disclosure:** All figures, cohorts, and customer behaviors analyzed in this report originate from FinSight's deterministic **synthetic FY 2025 dataset** (`seed=42`, `is_synthetic=TRUE`, 10,000 registered customers, 178,204 clean transactions). Simulated findings illustrate senior fintech analytical methodology and must not be represented as live customer behavior.

---

## Executive Portfolio Snapshot (FY 2025 — SQL Reconciled)

| Portfolio KPI | Verified FY 2025 Value | Analytical Signal |
|---|---:|---|
| **Total Net Income** | **$241,396,942.61** | 46,309 clean income records across 5 streams |
| **Total Expenditure** | **$195,535,783.18** | 178,204 clean transactions (incl. 3,335 high-value legit) |
| **Total Net Savings** | **$45,861,159.43** | Positive aggregate surplus masks negative-saving tail |
| **Portfolio Savings Rate** | **19.00%** | Wide 35+ pp spread between top and bottom segments |
| **Average Transaction Value** | **$1,097.26** | Right-skewed by rent, travel, medical, and tuition |
| **Average Monthly Spend Growth** | **+8.55%** | Cohort expansion plus Q4 retail surge |
| **Average Monthly Active Customers** | **3,345.6** | ~33.5% MAU of 10,000 registered base |
| **Month-1 Cohort Retention (2025)** | **80.12%** | Steepest lifecycle attrition occurs in first 30 days |
| **Average Budget Utilisation** | **107.01%** | Weighted: 105.10%; 4 of 5 segments exceed 100% |

---

## Analytical Findings & Product Intervention Blueprint (12 Business Questions)

> **Causal Standard:** Every observational pattern below explicitly separates **correlation from causation**. No intervention is claimed to have improved retention or savings without an experimental readout (A/B test, encouragement RCT, or stepped-wedge design).

### INS-01 — Which spending categories consume the largest share of customer income and total expenditure?
**Analytical Domain:** `Income & Cost Concentration`

- **Analytical Observation:** Housing & Rent is by far the single largest drain on household cash flow, absorbing 27.93% of portfolio net income and 34.48% of total expenditure ($67,426,319). The top 3 categories (Housing, Groceries, Shopping & Retail) account for 58.66% of all spend, and the top 6 account for 80.60%.
- **Supporting Metric:** `Housing: $67.43M (27.93% of net income) | Top 3 share: 58.66% | Portfolio savings rate: 19.00%`
- **Business Interpretation:** Generic across-the-board spending caps underperform because household cash flow is highly concentrated. When Housing exceeds 30–35% of net income, minor savings in small categories cannot offset structural fixed-cost drag.
- **Possible Product Intervention:** Launch a Fixed-Cost Ratio Diagnostic inside onboarding and monthly reviews that calculates Housing-to-Income % and offers automated rent-smoothing / biweekly escrow buckets to prevent pay-cycle liquidity crunches.
- **Measurement Method (Experiment Evaluation):** Randomized A/B rollout across customers with Housing-to-Income > 32%: measure 90-day overdraft/deficit-month incidence and budget-alert retention versus control; evaluate with Difference-in-Differences (DiD).
- **Correlation vs. Causation Boundary:** *Observational Pareto concentration describes spend allocation; it does not imply customers can immediately reduce fixed lease obligations.*

---

### INS-02 — Which customer segments demonstrate the strongest and weakest financial discipline?
**Analytical Domain:** `Segment Financial Discipline`

- **Analytical Observation:** Financial discipline diverges sharply across segments: Affluent Wealth Builders maintain a 32.81% savings rate (budget utilisation 99.6%), whereas Young Urban Spenders save only 2.69% (utilisation 114.4%) and Cash-Flow Stretched record a negative portfolio savings rate of -2.38% (utilisation 114.8%).
- **Supporting Metric:** `Affluent SR: 32.81% vs Young Urban Spenders: 2.69% vs Cash-Flow Stretched: -2.38% (35+ pp spread)`
- **Business Interpretation:** A one-size-fits-all personal finance experience fails both tails of the portfolio. High-capacity savers seek yield optimization and tax-advantaged automation, while negative-saving segments need cash-flow stabilization before wealth tools.
- **Possible Product Intervention:** Deploy segment-adaptive home journeys: Wealth Sweep & Yield Forecasting for Affluent/Professionals, Discretionary Pacing for Young Urban Spenders, and Bill-Synchronized Cash-Flow Guardrails for Cash-Flow Stretched.
- **Measurement Method (Experiment Evaluation):** Stratified randomized controlled experiment per segment measuring 6-month change in net savings rate (pp), monthly active retention, and segment-specific feature activation.
- **Correlation vs. Causation Boundary:** *Segment differences reflect underlying income capacity as well as behavior; income level confounds raw discipline comparisons.*

---

### INS-03 — Are budget breaches caused by discretionary overspending or essential fixed-cost strain?
**Analytical Domain:** `Budget Overrun Attribution`

- **Analytical Observation:** Budget breach drivers are structurally opposite across at-risk segments. Young Urban Spenders exceed their discretionary budgets heavily (114.5% utilisation; 55.7% breach rate; $4.58M overrun). Conversely, Cash-Flow Stretched stay well inside discretionary budgets (76.9%) but severely breach essential budgets (125.8% utilisation; 73.9% breach rate).
- **Supporting Metric:** `Young Urban Spenders Disc. Util: 114.5% | Cash-Flow Stretched Ess. Util: 125.8% vs Disc. Util: 76.9%`
- **Business Interpretation:** Sending discretionary 'cut back on dining' nudges to Cash-Flow Stretched customers is misaligned and likely increases churn, because their overruns stem from essentials (housing, groceries, utilities) outpacing tight income limits.
- **Possible Product Intervention:** Split budget alerts into two distinct workflows: (1) Real-time Discretionary Velocity Caps for Young Urban Spenders, and (2) Essential Bill Negotiation, Utility Benchmarking, and Dynamic Budget Re-baselining for Cash-Flow Stretched.
- **Measurement Method (Experiment Evaluation):** Two-arm A/B test comparing tailored Essential vs Discretionary coaching copy against generic budget alerts; primary KPIs: alert opt-out rate, 60-day budget overrun dollars, and M3 retention.
- **Correlation vs. Causation Boundary:** *Observed breach rates reflect current budget-setting accuracy as well as spending behavior; unrealistic initial limits may inflate breach percentages.*

---

### INS-04 — Which customers exhibit declining savings rates over time, and what drives H2 erosion?
**Analytical Domain:** `Declining Savings Velocity`

- **Analytical Observation:** Savings rates deteriorated across all segments from H1 to H2 2025, led sharply by Young Urban Spenders (8.78% in H1 -> -1.79% in H2; -10.58 pp drop) and Cash-Flow Stretched (3.28% -> -6.30%; -9.58 pp). Among multi-month Young Urban Spenders, 44.7% (507 users) suffered >5 pp rolling savings erosion, coinciding with a +8.99 pp surge in discretionary share of income.
- **Supporting Metric:** `YUS H2 vs H1: -10.58 pp (Disc. creep +8.99 pp) | CFS H2 vs H1: -9.58 pp`
- **Business Interpretation:** Lifestyle creep compounds gradually across Q3–Q4 and goes unnoticed until holiday spending pushes households into deficit. Rolling 3-month savings velocity detects deterioration 1–2 months earlier than static annual snapshots.
- **Possible Product Intervention:** Implement an automated 'Savings Drift Early-Warning Trigger' whenever a customer's rolling 3-month savings rate drops >= 4 pp below their 6-month baseline, offering a 1-tap discretionary category soft-lock and pre-Q4 Holiday Sinking Fund.
- **Measurement Method (Experiment Evaluation):** Triggered-eligibility RCT: randomize users crossing the -4 pp drift threshold into Drift Alert + Sinking Fund vs silent holdout; evaluate Q4 savings rate difference and deficit-month avoidance.
- **Correlation vs. Causation Boundary:** *H2 decline blends individual lifestyle creep with seasonal Q4 holiday effects; both seasonal and structural components must be separated via holdout controls.*

---

### INS-05 — How strongly do weekend spending patterns concentrate in discretionary categories?
**Analytical Domain:** `Weekend Impulse Spending`

- **Analytical Observation:** While weekends represent 28.57% of calendar days, Entertainment & Subscriptions records 54.33% of transactions on weekends (1.90x index) and Dining & Coffee records 54.06% (1.89x index). Essential categories such as Housing (27.25%) and Groceries (27.75%) remain aligned with the calendar baseline.
- **Supporting Metric:** `Entertainment weekend share: 54.33% (1.90x) | Dining weekend share: 54.06% (1.89x)`
- **Business Interpretation:** Monthly end-of-month recaps arrive far too late to influence behavior. Most controllable discretionary leakage occurs in concentrated 48-hour Friday-to-Sunday windows.
- **Possible Product Intervention:** Introduce a 'Friday Afternoon Safe-to-Spend Digest' showing remaining weekend Dining & Entertainment allowance plus automatic Monday round-up transfers of unspent weekend allowance into savings.
- **Measurement Method (Experiment Evaluation):** Cluster-randomized Friday push notification experiment across Dining/Entertainment active users; track weekend discretionary spend per active week and Monday round-up savings conversion over 8 weeks.
- **Correlation vs. Causation Boundary:** *Weekend concentration indicates timing of spending, not proof that notifications alone reduce total monthly consumption rather than shifting it to weekdays.*

---

### INS-06 — How do Budget Alerts and Auto-Savings adoption correlate with financial outcomes and engagement?
**Analytical Domain:** `Feature Adoption & Engagement`

- **Analytical Observation:** Customers using BOTH Budget Alerts and Auto-Savings average a 24.42% savings rate, 5.24 active months/year, and 50.1% within-budget adherence — compared with 7.44% savings rate, 2.99 active months, and 38.4% within-budget adherence among customers using neither feature.
- **Supporting Metric:** `Both Features: 24.42% SR & 5.24 active mos vs Neither: 7.44% SR & 2.99 active mos (+16.98 pp observational gap)`
- **Business Interpretation:** STRONG CORRELATION — NOT PROVEN CAUSATION. Financially conscientious customers naturally self-select into alerts and auto-savings. However, the large engagement gap makes guided activation during Day 1–14 onboarding a high-priority causal hypothesis to test.
- **Possible Product Intervention:** Test an interactive 'Payday Auto-Save + Smart Budget Alert Setup' wizard during Day-3 onboarding with pre-calculated, segment-calibrated default rules (e.g., 5% starter auto-save for Cash-Flow Stretched, 12% for Young Urban Spenders).
- **Measurement Method (Experiment Evaluation):** Randomized encouragement design (Intent-to-Treat + Instrumental Variable / CACE analysis) on new cohorts; measure true causal lift in M3 retention and 90-day net savings rate rather than comparing opt-in users to non-opt-ins.
- **Correlation vs. Causation Boundary:** *Self-selection bias strongly inflates observational feature-lift comparisons; causal impact cannot be claimed without an RCT.*

---

### INS-07 — How does customer engagement change over the acquisition lifecycle, and when does churn peak?
**Analytical Domain:** `Retention & Engagement Decay`

- **Analytical Observation:** For 2025 acquisition cohorts, Month-1 survival drops to 80.12% (~19.9% early drop-off in the first 30 days), declining to 60.84% by Month 6 and 41.32% by Month 11. Across segments, users with Budget Alerts enabled exhibit an average Month-3 retention of 77.0% versus 64.9% without alerts.
- **Supporting Metric:** `Cohort Survival: M0 100.0% -> M1 80.12% -> M6 60.84% -> M11 41.32% | M3 Retention (Alerts vs No Alerts): 77.0% vs 64.9%`
- **Business Interpretation:** The steepest absolute churn cliff happens between Month 0 and Month 1. Once a customer crosses Month 3 with active feedback loops, the monthly decay rate flattens substantially — indicating habit formation occurs in the first 30–60 days.
- **Possible Product Intervention:** Build a structured 30-Day Activation Playbook: Day-1 bank sync verification, Day-7 first spending insight summary, and Day-21 first monthly cash-flow forecast before the Month-1 cliff.
- **Measurement Method (Experiment Evaluation):** New-user onboarding A/B test on incoming monthly cohorts; primary endpoint: Month-1 and Month-3 cohort retention % (two-proportion z-test with minimum detectable effect of +2.5 pp at 80% power).
- **Correlation vs. Causation Boundary:** *Higher retention among alert-enabled cohorts is partially confounded by initial user motivation and segment mix.*

---

### INS-08 — How do seasonal spending waves affect portfolio liquidity and savings targets across the year?
**Analytical Domain:** `Seasonality & Q4 Cash-Flow Compression`

- **Analytical Observation:** Monthly expenditure grows across the year (avg MoM growth 8.55%), accelerating sharply in Q4 holiday retail and December entertaining. December net savings rate compresses to 4.26% (spend $25.55M) compared with January's 22.42% (spend $10.56M), widening monthly savings target shortfalls.
- **Supporting Metric:** `Jan SR: 22.42% vs Dec SR: 4.26% | Avg Monthly Spend Growth: +8.55%`
- **Business Interpretation:** Static monthly budgets assume flat 12-month expenditure, guaranteeing artificial 'failure' in July/August (travel) and November/December (holiday retail), which discourages users from maintaining budgets.
- **Possible Product Intervention:** Offer 'Season-Aware Dynamic Budgets' with automated Q3/Q4 Holiday & Summer Travel Sinking Funds that accrue small monthly reserves from Q1–Q2 surplus months.
- **Measurement Method (Experiment Evaluation):** Pre-Q4 opt-in RCT starting September 1: compare Q4 over-budget incidence, credit card revolving balances, and January retention between Holiday Sinking Fund users and standard static-budget controls.
- **Correlation vs. Causation Boundary:** *2025 monthly volume growth reflects both seasonal spend intensity and expanding active user count as 2025 cohorts accumulate.*

---

### INS-09 — How does payment method choice relate to transaction size and discretionary spending share?
**Analytical Domain:** `Payment Rail Behaviour`

- **Analytical Observation:** Credit Card accounts for 31.34% of total expenditure ($61.28M), with 51.89% of Credit Card dollars flowing into discretionary categories. By contrast, Bank Transfer ($39.89M, avg ticket $1,469.92) shows only 3.68% discretionary concentration because it anchors fixed housing and essential obligations.
- **Supporting Metric:** `Credit Card: 31.34% of spend (51.89% discretionary) | Bank Transfer: 3.68% discretionary`
- **Business Interpretation:** Credit cards are the dominant behavioral rail for discretionary spending. Delayed statement billing decouples the psychological pain of payment from purchase timing, amplifying budget drift unless real-time balance visibility is surfaced.
- **Possible Product Intervention:** Display a 'Real-Time Credit Card Statement Tracker' next to checking cash balance ('True Available Cash = Checking - Unpaid Card Balance') so card spend immediately updates remaining discretionary budget.
- **Measurement Method (Experiment Evaluation):** A/B test exposing the 'True Available Cash' widget on the mobile home card to 50% of heavy credit-card users; measure monthly discretionary card spend growth and end-of-month over-budget rates.
- **Correlation vs. Causation Boundary:** *High discretionary share on credit cards reflects merchant acceptance, rewards optimization, and consumer preference — not solely credit-induced overspending.*

---

### INS-10 — How does monthly income volatility across employment types affect savings stability?
**Analytical Domain:** `Income Volatility & Employment Resilience`

- **Analytical Observation:** Executive customers experience the highest income volatility (mean monthly income CV 7.96%) and savings-rate dispersion (21.30 pp SD), compared with Salaried earners (income CV 7.45%, savings rate 14.43%).
- **Supporting Metric:** `Executive Income CV: 7.96% (SR SD: 21.30 pp) | Salaried Income CV: 7.45%`
- **Business Interpretation:** Fixed-dollar monthly savings targets break down for variable earners (freelancers, part-time workers, bonus-heavy roles), triggering deficit months during lean pay periods and idle unallocated cash during spike months.
- **Possible Product Intervention:** Launch 'Percentage-of-Paycheck Income Smoothing': automatically skim a flexible percentage of above-baseline deposits into an Income Buffer Vault that tops up lean months automatically.
- **Measurement Method (Experiment Evaluation):** Targeted randomized pilot among Freelance and Part-Time customers (n >= 1,200); track month-to-month savings volatility (SD), deficit-month frequency, and 6-month buffer accumulation.
- **Correlation vs. Causation Boundary:** *Employment type correlates with age, segment, and total income level; multivariate adjustment or randomization is required to isolate volatility effects.*

---

### INS-11 — Why must analytical pipelines separate genuine high-value spending outliers from data errors?
**Analytical Domain:** `Genuine High-Value Outliers vs Data Errors`

- **Analytical Observation:** After quarantining 2,677 true data defects (duplicates, negative/zero glitches, impossible decimal errors, orphan FKs), the cleaned dataset retains 3,335 validated high-value transactions totaling $9.33M. In Travel & Leisure alone, 394 legitimate high-value trips (5.85% of txns) generate 16.53% of category dollars (avg $4,644).
- **Supporting Metric:** `Retained high-value legit txns: 3,335 ($9.33M) | Travel HV share: 16.53% | Quarantined true errors: 2,677`
- **Business Interpretation:** Naive statistical trimming (e.g., dropping all transactions > 3 SD or > 1.5x IQR) would silently erase millions in legitimate vacations, medical procedures, and tuition — systematically understating household expenditure and overstating savings rates.
- **Possible Product Intervention:** Expose an in-app 'One-Time / Lumpy Expense Tag' that keeps large legitimate purchases in annual cash flow totals while allowing users to exclude them from recurring monthly budget burn-rate alerts.
- **Measurement Method (Experiment Evaluation):** Product UX experiment measuring user budget-abandonment rates after a legitimate >$1,500 transaction occurs, comparing Lump-Sum Exclusion Tag users against standard alert behavior.
- **Correlation vs. Causation Boundary:** *Threshold-based outlier triage uses domain ceilings; in production, merchant-category rules and user confirmation should refine edge cases.*

---

### INS-12 — Which multi-signal customer cohort should be prioritized for proactive intervention and win-back?
**Analytical Domain:** `Proactive Financial Stress & Churn Intervention`

- **Analytical Observation:** Combining 4 stress signals (Housing > 35% of income, Budget Utilisation > 100%, Savings Rate < 8%, Credit Score < 660) identifies 2,641 High-Priority Intervention customers (27.43% of the active base) scoring 3–4, averaging negative savings rates (-9.1% to -15.0%) and 131% budget utilisation. Meanwhile, Q4 dormancy lapse rates peak in Cash-Flow Stretched at 40.80%.
- **Supporting Metric:** `Stress Score 3–4 Cohort: 2,641 users (27.43% of active base) | Highest Q4 Lapse Segment: Cash-Flow Stretched (40.80%)`
- **Business Interpretation:** Multi-factor stress scoring isolates a concentrated ~27% sub-population accounting for disproportionate deficit risk and attrition. Intervening when a user hits Stress Score >= 2 (Moderate Watchlist) offers a proactive prevention window before chronic distress.
- **Possible Product Intervention:** Launch a 'Financial Wellness Recovery Track' triggered at Stress Score >= 3: personalized debt/bill triage checklist, zero-fee micro-emergency goal ($250 starter buffer), and non-judgmental weekly cash-flow check-ins.
- **Measurement Method (Experiment Evaluation):** Randomized stepped-wedge rollout across Stress Score 3–4 cohort; primary outcomes: 6-month transition rate down to Stress Score <= 2, Q1 retention lift, and reduction in consecutive deficit months.
- **Correlation vs. Causation Boundary:** *Stress score predicts heightened vulnerability via observational co-occurrence; regression-to-the-mean makes a randomized holdout group essential when measuring recovery.*

---

## Prioritized 90-Day Product Experimentation Roadmap

| Priority | Target Cohort | Proposed Experiment | Primary Success Metric | Guardrail Metric |
|---|---|---|---|---|
| **P0** | New 2026 Acquisition Cohorts (Day 1–30) | 30-Day Activation Playbook + Payday Auto-Save Encouragement RCT | M1 & M3 Cohort Retention (+2.5 pp MDE) | Notification opt-out rate < 8% |
| **P0** | Young Urban Spenders (n = 2,596) | Friday Afternoon Safe-to-Spend Digest + Discretionary Pacing Cap | Weekend discretionary spend & H2 savings drift | App engagement frequency |
| **P1** | Cash-Flow Stretched (n = 1,475) | Essential Bill-Smoothing Calendar + $250 Micro-Emergency Buffer | Deficit-month incidence & Stress Score reduction | Zero increase in churn / overdraft fees |
| **P1** | Multi-Month Users Crossing -4 pp Drift | Rolling 3M Savings Drift Early-Warning + Q4 Holiday Sinking Fund | Q4 net savings rate & budget adherence | Alert dismissal rate |
| **P2** | Heavy Credit Card & Variable Earners | 'True Available Cash' Card Tracker + Percentage Income Smoothing | Over-budget month rate & monthly savings SD | Card linkage retention |