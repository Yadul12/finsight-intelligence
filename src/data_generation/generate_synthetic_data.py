"""Synthetic Financial Dataset Generator for FinSight Intelligence Platform.

Generates a deterministic, economically coherent synthetic personal finance dataset:
- 10,000 customers across 5 behavioral segments
- ~170,000+ transactions spanning 12 full months (Jan 2025 - Dec 2025)
- Income records, monthly budgets, expense categories, and customer segments
- Intentional raw data quality issues (duplicates, missing values, formatting
  inconsistencies, true data errors, and genuine high-value outliers) written to
  data/raw/ so the ETL pipeline can demonstrate rigorous financial data cleaning.

SYNTHETIC DATA DISCLOSURE:
All generated records are 100% synthetic (seed=42) and explicitly tagged with
is_synthetic=True. Never present simulated metrics as real customer behaviour.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (
    ANALYSIS_YEAR,
    NUM_CUSTOMERS,
    RANDOM_SEED,
    RAW_DATA_DIR,
)


def build_customer_segments() -> pd.DataFrame:
    """Create the 5 canonical fintech customer segments."""
    segments = [
        {
            "segment_id": "SEG-01",
            "segment_name": "Affluent Wealth Builders",
            "description": "High-income earners with disciplined saving habits, automated investments, and high digital engagement.",
            "income_tier": "High",
            "target_savings_rate_pct": 30.0,
            "risk_profile": "Low",
        },
        {
            "segment_id": "SEG-02",
            "segment_name": "Disciplined Professionals",
            "description": "Upper-middle income salaried professionals maintaining consistent monthly budgets and steady savings.",
            "income_tier": "Upper-Middle",
            "target_savings_rate_pct": 22.0,
            "risk_profile": "Low",
        },
        {
            "segment_id": "SEG-03",
            "segment_name": "Budget-Conscious Families",
            "description": "Family households prioritizing essentials (housing, groceries, healthcare, education) with moderate savings.",
            "income_tier": "Middle",
            "target_savings_rate_pct": 16.0,
            "risk_profile": "Moderate",
        },
        {
            "segment_id": "SEG-04",
            "segment_name": "Young Urban Spenders",
            "description": "Early-career metro customers with strong discretionary spending across dining, retail, and travel.",
            "income_tier": "Lower-Middle",
            "target_savings_rate_pct": 12.0,
            "risk_profile": "Elevated",
        },
        {
            "segment_id": "SEG-05",
            "segment_name": "Cash-Flow Stretched",
            "description": "Entry-level or variable-income customers facing high essential-cost burdens and frequent budget overruns.",
            "income_tier": "Low",
            "target_savings_rate_pct": 8.0,
            "risk_profile": "High",
        },
    ]
    df = pd.DataFrame(segments)
    df["is_synthetic"] = True
    return df


def build_expense_categories() -> pd.DataFrame:
    """Create the 10 standardized spending categories with outlier triage bounds."""
    categories = [
        ("CAT-01", "Housing & Rent", "Essential", True, 34.0, 5000.0, 15000.0),
        ("CAT-02", "Groceries", "Essential", True, 14.0, 2100.0, 5000.0),
        ("CAT-03", "Utilities & Bills", "Essential", True, 7.0, 1200.0, 3500.0),
        ("CAT-04", "Transportation", "Essential", True, 7.0, 1800.0, 5500.0),
        ("CAT-05", "Healthcare & Insurance", "Essential", True, 7.0, 2500.0, 18000.0),
        ("CAT-06", "Dining & Coffee", "Discretionary", False, 8.0, 1650.0, 4000.0),
        ("CAT-07", "Shopping & Retail", "Discretionary", False, 10.0, 2800.0, 12000.0),
        ("CAT-08", "Entertainment & Subscriptions", "Discretionary", False, 4.0, 1300.0, 3500.0),
        ("CAT-09", "Travel & Leisure", "Discretionary", False, 5.0, 3500.0, 20000.0),
        ("CAT-10", "Education & Personal Growth", "Financial Investment", False, 4.0, 2400.0, 15000.0),
    ]
    df = pd.DataFrame(
        categories,
        columns=[
            "category_id",
            "category_name",
            "category_group",
            "is_essential",
            "typical_monthly_budget_pct",
            "outlier_legit_threshold",
            "error_ceiling_amount",
        ],
    )
    df["is_synthetic"] = True
    return df


CITY_REGION_MAP = {
    "New York": "Northeast",
    "Boston": "Northeast",
    "Philadelphia": "Northeast",
    "Chicago": "Midwest",
    "Minneapolis": "Midwest",
    "Detroit": "Midwest",
    "Austin": "South",
    "Atlanta": "South",
    "Miami": "South",
    "San Francisco": "West",
    "Seattle": "West",
    "Denver": "West",
}

FIRST_NAMES = [
    "Aarav", "Sophia", "Liam", "Olivia", "Noah", "Emma", "Ethan", "Ava",
    "Lucas", "Mia", "Mason", "Amelia", "Logan", "Harper", "Elijah", "Evelyn",
    "James", "Abigail", "Benjamin", "Emily", "Priya", "Daniel", "Chloe", "Henry",
    "Maya", "Alexander", "Zoe", "Sebastian", "Nora", "Jack", "Hannah", "Owen",
    "Rohan", "Grace", "Samuel", "Lily", "David", "Layla", "Joseph", "Aria",
]

LAST_NAMES = [
    "Patel", "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
    "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Sharma",
    "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill",
]

MERCHANTS_BY_CAT = {
    "CAT-01": ["AvalonBay Communities", "Equity Residential", "Zillow Rent Pay", "Greystar Properties", "Chase Mortgage"],
    "CAT-02": ["Whole Foods Market", "Trader Joe's", "Costco Wholesale", "Kroger Fresh", "Safeway"],
    "CAT-03": ["ConEdison Electric", "AT&T Fiber", "Verizon Wireless", "Comcast Xfinity", "Municipal Water Utility"],
    "CAT-04": ["Shell Station", "Chevron Fuel", "Uber Rides", "Metro Transit Authority", "GEICO Auto"],
    "CAT-05": ["BlueCross Health", "CVS Pharmacy", "Kaiser Permanente", "Walgreens Health", "One Medical"],
    "CAT-06": ["Sweetgreen", "Starbucks Reserve", "Chipotle Grill", "Local Bistro Co", "DoorDash Dining"],
    "CAT-07": ["Amazon Marketplace", "Target Retail", "Apple Store", "Nordstrom", "IKEA Home"],
    "CAT-08": ["Netflix & Media", "Spotify Family", "AMC Theatres", "Ticketmaster Live", "PlayStation Store"],
    "CAT-09": ["Delta Air Lines", "United Airlines", "Marriott Bonvoy", "Airbnb Stays", "Expedia Travel"],
    "CAT-10": ["Coursera Plus", "Udemy Pro", "University Extension", "O'Reilly Learning", "CFA Institute"],
}

HIGH_VALUE_MERCHANTS = {
    "CAT-01": ["AvalonBay Lease Deposit", "Equity Luxury Residence"],
    "CAT-05": ["Mayo Clinic Procedure", "BlueCross Annual Premium"],
    "CAT-09": ["Delta International Fare", "Marriott Resort Package"],
    "CAT-10": ["Executive MBA Tuition", "University Certification Program"],
}

PAYMENT_METHODS = ["Credit Card", "Debit Card", "Bank Transfer", "Digital Wallet", "Auto-Debit", "Cash"]

PAYMENT_PROBS_BY_CAT = {
    "CAT-01": [0.05, 0.08, 0.45, 0.02, 0.40, 0.00],
    "CAT-02": [0.42, 0.35, 0.02, 0.14, 0.02, 0.05],
    "CAT-03": [0.18, 0.15, 0.22, 0.05, 0.40, 0.00],
    "CAT-04": [0.40, 0.30, 0.03, 0.20, 0.03, 0.04],
    "CAT-05": [0.35, 0.25, 0.15, 0.05, 0.19, 0.01],
    "CAT-06": [0.48, 0.22, 0.01, 0.23, 0.00, 0.06],
    "CAT-07": [0.54, 0.22, 0.03, 0.18, 0.01, 0.02],
    "CAT-08": [0.45, 0.18, 0.02, 0.15, 0.19, 0.01],
    "CAT-09": [0.72, 0.14, 0.06, 0.07, 0.01, 0.00],
    "CAT-10": [0.44, 0.22, 0.24, 0.06, 0.04, 0.00],
}

CHANNEL_BY_PAYMENT = {
    "Credit Card": ["POS Tap", "Web", "Mobile App"],
    "Debit Card": ["POS Tap", "Mobile App", "Web"],
    "Bank Transfer": ["ACH / Auto-Pay", "Web", "Mobile App"],
    "Digital Wallet": ["Mobile App", "POS Tap"],
    "Auto-Debit": ["ACH / Auto-Pay"],
    "Cash": ["POS Tap"],
}


def generate_customers(rng: np.random.Generator) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """Generate 10,000 synthetic customers and latent behavioral vectors."""
    n = NUM_CUSTOMERS
    seg_ids = np.array(["SEG-01", "SEG-02", "SEG-03", "SEG-04", "SEG-05"])
    seg_probs = np.array([0.12, 0.24, 0.23, 0.26, 0.15])
    customer_seg = rng.choice(seg_ids, size=n, p=seg_probs)

    seg_params = {
        "SEG-01": {"age_mu": 44, "age_sd": 9, "inc_mu": 10200, "inc_sd": 2100, "cs_mu": 775, "cs_sd": 32, "alerts": 0.74, "autosave": 0.78, "erosion": 0.05, "spend_ratio": 0.67},
        "SEG-02": {"age_mu": 36, "age_sd": 8, "inc_mu": 6500, "inc_sd": 1050, "cs_mu": 738, "cs_sd": 38, "alerts": 0.68, "autosave": 0.65, "erosion": 0.09, "spend_ratio": 0.76},
        "SEG-03": {"age_mu": 41, "age_sd": 9, "inc_mu": 5400, "inc_sd": 900, "cs_mu": 706, "cs_sd": 42, "alerts": 0.62, "autosave": 0.52, "erosion": 0.14, "spend_ratio": 0.83},
        "SEG-04": {"age_mu": 27, "age_sd": 5, "inc_mu": 4150, "inc_sd": 720, "cs_mu": 665, "cs_sd": 50, "alerts": 0.41, "autosave": 0.32, "erosion": 0.25, "spend_ratio": 0.90},
        "SEG-05": {"age_mu": 31, "age_sd": 9, "inc_mu": 2750, "inc_sd": 440, "cs_mu": 612, "cs_sd": 54, "alerts": 0.31, "autosave": 0.18, "erosion": 0.34, "spend_ratio": 0.96},
    }

    ages = np.zeros(n, dtype=int)
    base_monthly_net = np.zeros(n, dtype=float)
    credit_scores = np.zeros(n, dtype=int)
    has_alerts = np.zeros(n, dtype=bool)
    has_autosave = np.zeros(n, dtype=bool)
    erosion_flag = np.zeros(n, dtype=bool)
    base_spend_ratio = np.zeros(n, dtype=float)
    employment = np.empty(n, dtype=object)

    emp_choices = {
        "SEG-01": (["Executive", "Salaried", "Self-Employed"], [0.42, 0.38, 0.20]),
        "SEG-02": (["Salaried", "Executive", "Self-Employed", "Freelance"], [0.72, 0.10, 0.10, 0.08]),
        "SEG-03": (["Salaried", "Self-Employed", "Part-Time", "Freelance"], [0.68, 0.16, 0.08, 0.08]),
        "SEG-04": (["Salaried", "Freelance", "Self-Employed", "Part-Time"], [0.62, 0.20, 0.10, 0.08]),
        "SEG-05": (["Salaried", "Part-Time", "Freelance", "Self-Employed"], [0.42, 0.28, 0.20, 0.10]),
    }

    for seg, p in seg_params.items():
        mask = customer_seg == seg
        cnt = int(mask.sum())
        ages[mask] = np.clip(rng.normal(p["age_mu"], p["age_sd"], cnt).round(), 19, 76).astype(int)
        base_monthly_net[mask] = np.clip(rng.normal(p["inc_mu"], p["inc_sd"], cnt), 1650, 24000)
        credit_scores[mask] = np.clip(rng.normal(p["cs_mu"], p["cs_sd"], cnt).round(), 420, 850).astype(int)
        has_alerts[mask] = rng.random(cnt) < p["alerts"]
        has_autosave[mask] = rng.random(cnt) < p["autosave"]
        erosion_flag[mask] = rng.random(cnt) < p["erosion"]
        # Customers with budget alerts or auto-savings have slightly stronger financial discipline (correlation)
        ratio = rng.normal(p["spend_ratio"], 0.065, cnt)
        ratio -= np.where(has_alerts[mask], 0.025, 0.0)
        ratio -= np.where(has_autosave[mask], 0.030, 0.0)
        base_spend_ratio[mask] = np.clip(ratio, 0.42, 1.12)
        ec, ep = emp_choices[seg]
        employment[mask] = rng.choice(ec, size=cnt, p=ep)

    # Signup dates: 6,000 existing in 2024; 4,000 newly acquired across 12 months of 2025 (~333/month)
    signup_dates = np.empty(n, dtype="datetime64[D]")
    n_existing = 6000
    existing_days = rng.integers(0, 365, size=n_existing)
    signup_dates[:n_existing] = np.datetime64("2024-01-01") + existing_days.astype("timedelta64[D]")

    n_new = n - n_existing
    new_months = np.repeat(np.arange(1, 13), n_new // 12)
    remainder = n_new - len(new_months)
    if remainder > 0:
        new_months = np.concatenate([new_months, np.arange(1, remainder + 1)])
    rng.shuffle(new_months)
    new_dates = []
    for m in new_months:
        days_in_m = pd.Period(f"{ANALYSIS_YEAR}-{m:02d}", freq="M").days_in_month
        d = int(rng.integers(1, min(days_in_m, 28) + 1))
        new_dates.append(np.datetime64(f"{ANALYSIS_YEAR}-{m:02d}-{d:02d}"))
    signup_dates[n_existing:] = np.array(new_dates, dtype="datetime64[D]")

    # Shuffle signup dates across customer index so customer IDs don't leak tenure
    perm = rng.permutation(n)
    signup_dates = signup_dates[perm]

    cities = list(CITY_REGION_MAP.keys())
    city_weights = np.array([0.14, 0.07, 0.06, 0.11, 0.05, 0.05, 0.10, 0.08, 0.08, 0.10, 0.09, 0.07])
    cust_cities = rng.choice(cities, size=n, p=city_weights)
    cust_regions = np.array([CITY_REGION_MAP[c] for c in cust_cities])

    first = rng.choice(FIRST_NAMES, size=n)
    last = rng.choice(LAST_NAMES, size=n)
    full_names = [f"{f} {l}" for f, l in zip(first, last)]
    genders = rng.choice(["Female", "Male", "Non-Binary"], size=n, p=[0.49, 0.48, 0.03])

    age_bands = pd.cut(
        ages,
        bins=[17, 24, 34, 44, 54, 100],
        labels=["18-24", "25-34", "35-44", "45-54", "55+"],
    ).astype(str)

    # Annual gross declared income
    tax_approx = np.where(base_monthly_net > 8000, 0.27, np.where(base_monthly_net > 5000, 0.22, 0.16))
    annual_declared = np.round((base_monthly_net / (1.0 - tax_approx)) * 12.0, -2)

    signup_ts = pd.to_datetime(signup_dates)
    customers_df = pd.DataFrame(
        {
            "customer_id": [f"CUST-{i:05d}" for i in range(1, n + 1)],
            "full_name": full_names,
            "age": ages,
            "age_band": age_bands,
            "gender": genders,
            "city": cust_cities,
            "region": cust_regions,
            "employment_type": employment,
            "segment_id": customer_seg,
            "signup_date": signup_ts.strftime("%Y-%m-%d"),
            "signup_cohort": signup_ts.strftime("%Y-%m"),
            "credit_score": credit_scores,
            "annual_income_declared": annual_declared,
            "has_budget_alerts_enabled": has_alerts,
            "has_auto_savings_rule": has_autosave,
            "account_status": "Active",
            "is_synthetic": True,
        }
    )

    latent = {
        "base_monthly_net": base_monthly_net,
        "base_spend_ratio": base_spend_ratio,
        "erosion_flag": erosion_flag,
        "signup_year": signup_ts.year.to_numpy(),
        "signup_month": signup_ts.month.to_numpy(),
        "has_alerts": has_alerts,
        "has_autosave": has_autosave,
        "segment_id": customer_seg,
    }
    return customers_df, latent


def build_active_matrix(rng: np.random.Generator, latent: dict[str, np.ndarray]) -> np.ndarray:
    """Simulate realistic monthly customer engagement & cohort retention across 2025."""
    n = NUM_CUSTOMERS
    active = np.zeros((n, 12), dtype=bool)

    seg_base_engage = {
        "SEG-01": 0.31,
        "SEG-02": 0.28,
        "SEG-03": 0.26,
        "SEG-04": 0.22,
        "SEG-05": 0.19,
    }
    base_prob = np.array([seg_base_engage[s] for s in latent["segment_id"]])
    # Engaged features strongly associate with higher retention
    base_prob += np.where(latent["has_alerts"], 0.11, -0.04)
    base_prob += np.where(latent["has_autosave"], 0.08, -0.03)
    # Individual propensity heterogeneity
    cust_propensity = rng.normal(0.0, 0.10, size=n)
    base_prob = np.clip(base_prob + cust_propensity, 0.12, 0.94)

    # Churn hazard for 2025 acquisition cohorts + existing customers
    is_2025 = latent["signup_year"] == ANALYSIS_YEAR
    signup_m_idx = np.where(is_2025, latent["signup_month"] - 1, 0)

    # Retention multipliers by months-since-signup for 2025 cohorts
    # Produces clean Month 0=100%, Month 1~76%, Month 3~64%, Month 6~53%, Month 11~44%
    cohort_decay = np.array([1.00, 0.78, 0.71, 0.66, 0.62, 0.59, 0.56, 0.53, 0.51, 0.49, 0.47, 0.45])

    for m in range(12):
        # Existing 2024 users: light natural attrition over the year + Q4 seasonal bump
        seasonal_engage = 1.04 if m in (10, 11) else (0.98 if m in (1, 2) else 1.00)
        exist_p = np.clip(base_prob * (0.985 ** m) * seasonal_engage, 0.08, 0.95)
        exist_active = (~is_2025) & (rng.random(n) < exist_p)

        # 2025 acquisition cohorts
        months_since = m - signup_m_idx
        eligible_new = is_2025 & (months_since >= 0)
        # Month 0 is strictly active (onboarding transaction)
        m0_active = eligible_new & (months_since == 0)

        # Months >= 1: retention scaled by segment & feature adoption
        later = eligible_new & (months_since > 0)
        decay_val = cohort_decay[np.clip(months_since, 0, 11)]
        feature_lift = 1.0 + np.where(latent["has_alerts"], 0.14, -0.08) + np.where(latent["has_autosave"], 0.10, -0.05)
        seg_ret_mult = np.where(
            latent["segment_id"] == "SEG-01", 1.12,
            np.where(latent["segment_id"] == "SEG-02", 1.06,
            np.where(latent["segment_id"] == "SEG-03", 1.03,
            np.where(latent["segment_id"] == "SEG-04", 0.92, 0.84))),
        )
        new_p = np.clip(decay_val * feature_lift * seg_ret_mult, 0.15, 0.95)
        later_active = later & (rng.random(n) < new_p)

        active[:, m] = exist_active | m0_active | later_active

    # Ensure every customer has at least 1 active month or stays realistically dormant
    return active


def generate_income_and_budgets(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    segments_df: pd.DataFrame,
    latent: dict[str, np.ndarray],
    active: np.ndarray,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate monthly income records and monthly budgets for all active customer-months."""
    seg_target_map = dict(zip(segments_df["segment_id"], segments_df["target_savings_rate_pct"] / 100.0))
    cust_ids = customers_df["customer_id"].to_numpy()
    emp_types = customers_df["employment_type"].to_numpy()
    seg_ids = customers_df["segment_id"].to_numpy()

    cust_idx, month_idx = np.where(active)
    m_count = len(cust_idx)

    # Monthly net income with realistic noise, seasonality, and H2 dip for erosion cohort
    base_net = latent["base_monthly_net"][cust_idx]
    is_erosion = latent["erosion_flag"][cust_idx]
    h2_income_shock = np.where(is_erosion & (month_idx >= 6), rng.uniform(0.88, 0.98, m_count), 1.0)
    monthly_var = rng.normal(1.0, 0.045, m_count)
    primary_net = np.round(np.clip(base_net * monthly_var * h2_income_shock, 1300.0, 32000.0), 2)

    tax_rate = np.where(primary_net > 8500, 0.28, np.where(primary_net > 5200, 0.22, 0.16))
    primary_gross = np.round(primary_net / (1.0 - tax_rate), 2)
    primary_tax = np.round(primary_gross - primary_net, 2)

    primary_source = np.where(
        emp_types[cust_idx] == "Freelance",
        "Freelance & Consulting",
        "Primary Salary",
    )
    pay_day = rng.choice([1, 15, 25, 28], size=m_count, p=[0.42, 0.28, 0.15, 0.15])
    income_months = [f"{ANALYSIS_YEAR}-{m + 1:02d}-01" for m in month_idx]
    income_dates = [f"{ANALYSIS_YEAR}-{m + 1:02d}-{d:02d}" for m, d in zip(month_idx, pay_day)]

    primary_df = pd.DataFrame(
        {
            "customer_idx": cust_idx,
            "month_idx": month_idx,
            "customer_id": cust_ids[cust_idx],
            "income_date": income_dates,
            "income_month": income_months,
            "income_source": primary_source,
            "gross_amount": primary_gross,
            "tax_deducted": primary_tax,
            "net_amount": primary_net,
            "is_recurring": True,
            "is_synthetic": True,
        }
    )

    # Secondary income events (~17% of active customer-months: bonuses in Mar/Dec, dividends quarterly, side gigs)
    sec_prob = np.full(m_count, 0.11)
    sec_prob += np.where(np.isin(month_idx, [2, 11]), 0.16, 0.0)  # Mar & Dec bonus season
    sec_prob += np.where(np.isin(seg_ids[cust_idx], ["SEG-01", "SEG-02"]) & np.isin(month_idx, [2, 5, 8, 11]), 0.12, 0.0)
    sec_mask = rng.random(m_count) < sec_prob
    sec_idx = np.where(sec_mask)[0]
    s_cnt = len(sec_idx)

    s_cidx = cust_idx[sec_idx]
    s_midx = month_idx[sec_idx]
    s_seg = seg_ids[s_cidx]

    sec_sources = np.where(
        np.isin(s_midx, [2, 11]) & (rng.random(s_cnt) < 0.62),
        "Bonus",
        np.where(
            np.isin(s_seg, ["SEG-01", "SEG-02"]) & (rng.random(s_cnt) < 0.55),
            "Investment Dividends",
            rng.choice(["Freelance & Consulting", "Rental & Side Income"], size=s_cnt, p=[0.6, 0.4]),
        ),
    )
    sec_mult = np.where(
        sec_sources == "Bonus",
        rng.uniform(0.18, 0.45, s_cnt),
        np.where(sec_sources == "Investment Dividends", rng.uniform(0.06, 0.22, s_cnt), rng.uniform(0.08, 0.25, s_cnt)),
    )
    sec_net = np.round(np.clip(base_net[sec_idx] * sec_mult, 150.0, 12000.0), 2)
    sec_tax_r = np.where(sec_sources == "Bonus", 0.28, 0.18)
    sec_gross = np.round(sec_net / (1.0 - sec_tax_r), 2)
    sec_tax = np.round(sec_gross - sec_net, 2)
    sec_days = rng.integers(5, 28, size=s_cnt)

    secondary_df = pd.DataFrame(
        {
            "customer_idx": s_cidx,
            "month_idx": s_midx,
            "customer_id": cust_ids[s_cidx],
            "income_date": [f"{ANALYSIS_YEAR}-{m + 1:02d}-{d:02d}" for m, d in zip(s_midx, sec_days)],
            "income_month": [f"{ANALYSIS_YEAR}-{m + 1:02d}-01" for m in s_midx],
            "income_source": sec_sources,
            "gross_amount": sec_gross,
            "tax_deducted": sec_tax,
            "net_amount": sec_net,
            "is_recurring": False,
            "is_synthetic": True,
        }
    )

    income_all = pd.concat([primary_df, secondary_df], ignore_index=True)
    income_all = income_all.sort_values(["income_date", "customer_id"]).reset_index(drop=True)
    income_all.insert(0, "income_id", [f"INC-{i:06d}" for i in range(1, len(income_all) + 1)])

    # Total monthly net income per active customer-month (for transaction & budget calibration)
    cm_income = (
        income_all.groupby(["customer_idx", "month_idx", "customer_id", "income_month"], as_index=False)["net_amount"]
        .sum()
        .rename(columns={"net_amount": "total_monthly_net_income", "income_month": "budget_month"})
    )

    # Monthly Budgets (1 per active customer-month)
    cm_segs = seg_ids[cm_income["customer_idx"].to_numpy()]
    target_sr = np.array([seg_target_map[s] for s in cm_segs])
    budget_plan_noise = rng.normal(1.0, 0.055, len(cm_income))
    # Customers set budget limits based on expected regular income (primary_net)
    prim_lookup = primary_df.set_index(["customer_idx", "month_idx"])["net_amount"]
    cm_prim_net = cm_income.set_index(["customer_idx", "month_idx"]).index.map(prim_lookup).to_numpy()

    total_budget = np.round(cm_prim_net * (1.0 - target_sr) * budget_plan_noise, 2)
    ess_share = np.where(
        cm_segs == "SEG-05", 0.76,
        np.where(cm_segs == "SEG-03", 0.70,
        np.where(cm_segs == "SEG-04", 0.58,
        np.where(cm_segs == "SEG-02", 0.64, 0.58))),
    )
    ess_budget = np.round(total_budget * ess_share, 2)
    disc_budget = np.round(total_budget - ess_budget, 2)
    savings_target = np.round(np.maximum(cm_prim_net * target_sr * rng.uniform(0.92, 1.08, len(cm_income)), 120.0), 2)

    budgets_df = pd.DataFrame(
        {
            "budget_id": [f"BDG-{i:06d}" for i in range(1, len(cm_income) + 1)],
            "customer_id": cm_income["customer_id"].to_numpy(),
            "budget_month": cm_income["budget_month"].to_numpy(),
            "total_budget_limit": total_budget,
            "essential_budget_limit": ess_budget,
            "discretionary_budget_limit": disc_budget,
            "savings_target_amount": savings_target,
            "is_synthetic": True,
        }
    )

    return income_all.drop(columns=["customer_idx", "month_idx"]), budgets_df, cm_income


def generate_transactions(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    cm_income: pd.DataFrame,
    latent: dict[str, np.ndarray],
) -> pd.DataFrame:
    """Generate ~170,000 realistic transactions with seasonality, weekend lift, and genuine high-value outliers."""
    seg_ids = customers_df["segment_id"].to_numpy()

    # Category probability of appearing in an active customer-month, and relative weight of monthly spend
    # Order: CAT-01..CAT-10
    cat_codes = [f"CAT-{i:02d}" for i in range(1, 11)]

    # Presence probabilities tuned for ~4.1 transactions per active customer-month (~165k clean transactions)
    seg_cat_probs = {
        "SEG-01": np.array([0.88, 0.74, 0.62, 0.36, 0.30, 0.48, 0.42, 0.28, 0.24, 0.16]),
        "SEG-02": np.array([0.88, 0.76, 0.64, 0.40, 0.28, 0.44, 0.38, 0.26, 0.18, 0.14]),
        "SEG-03": np.array([0.90, 0.80, 0.68, 0.44, 0.34, 0.36, 0.34, 0.24, 0.12, 0.16]),
        "SEG-04": np.array([0.84, 0.68, 0.56, 0.38, 0.20, 0.62, 0.54, 0.42, 0.18, 0.10]),
        "SEG-05": np.array([0.90, 0.78, 0.66, 0.42, 0.24, 0.38, 0.32, 0.22, 0.05, 0.05]),
    }

    # Unconditional category budget share of monthly spend (scaled by presence probability
    # so absent categories do NOT artificially inflate other categories' ticket sizes!)
    seg_cat_weights = {
        "SEG-01": np.array([0.34, 0.11, 0.06, 0.06, 0.07, 0.08, 0.11, 0.04, 0.09, 0.04]),
        "SEG-02": np.array([0.36, 0.13, 0.07, 0.07, 0.07, 0.08, 0.10, 0.04, 0.05, 0.03]),
        "SEG-03": np.array([0.37, 0.17, 0.08, 0.08, 0.09, 0.05, 0.07, 0.03, 0.03, 0.03]),
        "SEG-04": np.array([0.33, 0.11, 0.06, 0.07, 0.04, 0.13, 0.14, 0.06, 0.04, 0.02]),
        "SEG-05": np.array([0.44, 0.17, 0.09, 0.09, 0.07, 0.05, 0.05, 0.03, 0.006, 0.004]),
    }

    # Monthly seasonality multipliers (12 x 10)
    seasonality = np.ones((12, 10), dtype=float)
    seasonality[[6, 7], 8] = 1.42   # Jul-Aug Travel surge
    seasonality[11, 8] = 1.38       # Dec Travel surge
    seasonality[10, 6] = 1.34       # Nov Black Friday Shopping
    seasonality[11, 6] = 1.48       # Dec Holiday Shopping
    seasonality[[7, 8], 9] = 1.45   # Aug-Sep Education back-to-school
    seasonality[[0, 1, 11], 2] = 1.15  # Winter Utilities
    seasonality[[6, 7], 2] = 1.12      # Summer AC Utilities
    seasonality[11, 5] = 1.18          # Dec Dining & Holiday entertaining

    # Precompute weekday vs weekend dates for each month in 2025
    month_dates = {}
    month_weekend_dates = {}
    month_weekday_dates = {}
    for m in range(1, 13):
        dates = pd.date_range(f"{ANALYSIS_YEAR}-{m:02d}-01", periods=pd.Period(f"{ANALYSIS_YEAR}-{m:02d}", freq="M").days_in_month, freq="D")
        month_dates[m - 1] = dates
        wknd = dates[dates.day_of_week >= 5]
        wkdy = dates[dates.day_of_week < 5]
        month_weekend_dates[m - 1] = wknd
        month_weekday_dates[m - 1] = wkdy

    c_idx_arr = cm_income["customer_idx"].to_numpy()
    m_idx_arr = cm_income["month_idx"].to_numpy()
    cust_id_arr = cm_income["customer_id"].to_numpy()
    inc_arr = cm_income["total_monthly_net_income"].to_numpy()
    cm_seg_arr = seg_ids[c_idx_arr]
    cm_base_sr = latent["base_spend_ratio"][c_idx_arr]
    cm_erosion = latent["erosion_flag"][c_idx_arr]

    n_cm = len(cm_income)

    # Target spend for each customer-month
    # Erosion cohort experiences progressive discretionary inflation from Q2 through Q4
    erosion_drift = np.where(cm_erosion, np.maximum(0.0, (m_idx_arr - 3) * 0.022), 0.0)
    # Q4 holiday spending lift across portfolio
    q4_lift = np.where(m_idx_arr == 11, 1.09, np.where(m_idx_arr == 10, 1.05, 1.0))
    monthly_spend_ratio = np.clip((cm_base_sr + erosion_drift) * q4_lift * rng.normal(1.0, 0.075, n_cm), 0.35, 1.32)
    target_total_spend = inc_arr * monthly_spend_ratio

    # Build presence matrix (n_cm x 10) vectorized per segment
    present = np.zeros((n_cm, 10), dtype=bool)
    weights = np.zeros((n_cm, 10), dtype=float)
    for seg in seg_cat_probs:
        smask = cm_seg_arr == seg
        scnt = int(smask.sum())
        if scnt == 0:
            continue
        probs = seg_cat_probs[seg]
        # Slightly adjust Dining/Shopping/Travel prob by seasonality
        p_mat = np.broadcast_to(probs, (scnt, 10)).copy()
        s_mult = seasonality[m_idx_arr[smask]]
        p_mat[:, [5, 6, 8, 9]] = np.clip(p_mat[:, [5, 6, 8, 9]] * np.sqrt(s_mult[:, [5, 6, 8, 9]]), 0.02, 0.96)
        present[smask] = rng.random((scnt, 10)) < p_mat
        # Divide weight by presence prob so E[category_spend] matches segment share
        # without re-normalizing absent categories onto present ones!
        w_mat = (np.broadcast_to(seg_cat_weights[seg] / np.maximum(probs, 0.05), (scnt, 10))) * s_mult
        # Extra discretionary weight for erosion cohort in H2
        ero_sub = cm_erosion[smask] & (m_idx_arr[smask] >= 5)
        if ero_sub.any():
            w_mat[ero_sub, 5:9] *= 1.38
        weights[smask] = w_mat * rng.lognormal(mean=0.0, sigma=0.22, size=(scnt, 10))

    # Guarantee at least 2 categories per active customer-month
    row_counts = present.sum(axis=1)
    low_rows = np.where(row_counts < 2)[0]
    if len(low_rows) > 0:
        present[low_rows, 0] = True
        present[low_rows, 1] = True

    masked_weights = np.where(present, weights, 0.0)
    # Cap extreme single-month total ratio at 1.45x target spend so absent months naturally boost savings
    row_factor = np.minimum(masked_weights.sum(axis=1, keepdims=True), 1.45)
    norm_weights = np.where(masked_weights.sum(axis=1, keepdims=True) > 1.45, masked_weights * (1.45 / np.maximum(masked_weights.sum(axis=1, keepdims=True), 1e-9)), masked_weights)
    alloc_amounts = np.round(norm_weights * target_total_spend[:, None], 2)

    # Flatten (cm_row, cat_idx) pairs where present
    cm_rows, cat_idx = np.where(present)
    txn_amounts = np.maximum(alloc_amounts[cm_rows, cat_idx], 12.00)
    n_txns = len(cm_rows)

    txn_cust_ids = cust_id_arr[cm_rows]
    txn_m_idx = m_idx_arr[cm_rows]
    txn_cat_ids = np.array([cat_codes[c] for c in cat_idx])

    # Assign realistic dates (Rent on days 1-5; Utilities on days 5-20; Dining/Entertainment weekend-biased)
    txn_dates = np.empty(n_txns, dtype="datetime64[D]")
    is_weekend = np.zeros(n_txns, dtype=bool)
    for m in range(12):
        mmask = txn_m_idx == m
        if not mmask.any():
            continue
        m_all_dates = month_dates[m]
        m_wknd = month_weekend_dates[m]
        m_wkdy = month_weekday_dates[m]

        # Housing (cat 0): days 1..5
        h_mask = mmask & (cat_idx == 0)
        if h_mask.any():
            d_choices = m_all_dates[:5]
            picked = rng.choice(d_choices, size=int(h_mask.sum()))
            txn_dates[h_mask] = picked.astype("datetime64[D]")

        # Utilities (cat 2): days 5..20
        u_mask = mmask & (cat_idx == 2)
        if u_mask.any():
            d_choices = m_all_dates[4:20]
            picked = rng.choice(d_choices, size=int(u_mask.sum()))
            txn_dates[u_mask] = picked.astype("datetime64[D]")

        # Dining (5) & Entertainment (7): 54% weekend preference
        de_mask = mmask & np.isin(cat_idx, [5, 7])
        if de_mask.any():
            cnt = int(de_mask.sum())
            use_wknd = rng.random(cnt) < 0.54
            picked = np.where(
                use_wknd,
                rng.choice(m_wknd, size=cnt),
                rng.choice(m_wkdy, size=cnt),
            )
            txn_dates[de_mask] = picked.astype("datetime64[D]")

        # All other categories: uniform across month with slight weekend bump for Groceries & Shopping
        other_mask = mmask & (~np.isin(cat_idx, [0, 2, 5, 7]))
        if other_mask.any():
            cnt = int(other_mask.sum())
            picked = rng.choice(m_all_dates, size=cnt)
            txn_dates[other_mask] = picked.astype("datetime64[D]")

    txn_dt_series = pd.to_datetime(txn_dates)
    is_weekend = np.asarray(txn_dt_series.day_of_week >= 5, dtype=bool)

    # Timestamps (hour/minute/second)
    hours = rng.integers(7, 23, size=n_txns)
    mins = rng.integers(0, 60, size=n_txns)
    secs = rng.integers(0, 60, size=n_txns)
    txn_timestamps = [
        f"{d} {h:02d}:{mi:02d}:{s:02d}"
        for d, h, mi, s in zip(txn_dt_series.strftime("%Y-%m-%d"), hours, mins, secs)
    ]

    # Payment methods, merchants, channels, recurring flags
    payment_method = np.empty(n_txns, dtype=object)
    merchant_name = np.empty(n_txns, dtype=object)
    channel = np.empty(n_txns, dtype=object)

    for c_i, c_code in enumerate(cat_codes):
        cmask = cat_idx == c_i
        cnt = int(cmask.sum())
        if cnt == 0:
            continue
        pms = rng.choice(PAYMENT_METHODS, size=cnt, p=PAYMENT_PROBS_BY_CAT[c_code])
        payment_method[cmask] = pms
        merchant_name[cmask] = rng.choice(MERCHANTS_BY_CAT[c_code], size=cnt)

    for pm, ch_list in CHANNEL_BY_PAYMENT.items():
        pmask = payment_method == pm
        if pmask.any():
            channel[pmask] = rng.choice(ch_list, size=int(pmask.sum()))

    is_recurring = np.isin(cat_idx, [0, 2]) | ((cat_idx == 7) & (rng.random(n_txns) < 0.45)) | ((cat_idx == 4) & (rng.random(n_txns) < 0.35))

    # Inject GENUINE HIGH-VALUE LEGITIMATE OUTLIERS (~0.35% of transactions, ~700 events)
    # Realistic large purchases in Travel, Healthcare, Education, Housing
    is_high_value_legit = np.zeros(n_txns, dtype=bool)
    hv_specs = [
        (8, "CAT-09", 0.018, 2600.0, 7400.0),  # International vacations / cruises
        (4, "CAT-05", 0.010, 1900.0, 5600.0),  # Medical procedures / annual insurance
        (9, "CAT-10", 0.015, 1750.0, 4800.0),  # Tuition / professional certification
        (0, "CAT-01", 0.004, 3800.0, 6200.0),  # Security deposit / luxury lease
    ]
    txn_segs = cm_seg_arr[cm_rows]
    for c_i, c_code, rate, lo, hi in hv_specs:
        # More common in Affluent, Professionals, Families
        elig = (cat_idx == c_i) & np.isin(txn_segs, ["SEG-01", "SEG-02", "SEG-03"])
        e_idx = np.where(elig)[0]
        if len(e_idx) == 0:
            continue
        pick = rng.choice(e_idx, size=max(1, int(len(e_idx) * rate)), replace=False)
        txn_amounts[pick] = np.round(rng.uniform(lo, hi, size=len(pick)), 2)
        merchant_name[pick] = rng.choice(HIGH_VALUE_MERCHANTS[c_code], size=len(pick))
        is_high_value_legit[pick] = True

    txns_df = pd.DataFrame(
        {
            "customer_id": txn_cust_ids,
            "category_id": txn_cat_ids,
            "transaction_date": txn_dt_series.strftime("%Y-%m-%d"),
            "transaction_timestamp": txn_timestamps,
            "amount": np.round(txn_amounts, 2),
            "payment_method": payment_method,
            "merchant_name": merchant_name,
            "is_recurring": is_recurring,
            "is_weekend": is_weekend,
            "is_high_value_legit": is_high_value_legit,
            "channel": channel,
            "is_synthetic": True,
        }
    )

    txns_df = txns_df.sort_values(["transaction_date", "transaction_timestamp", "customer_id"]).reset_index(drop=True)
    txns_df.insert(0, "transaction_id", [f"TXN-{i:07d}" for i in range(1, len(txns_df) + 1)])
    return txns_df


def inject_raw_data_defects(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    income_df: pd.DataFrame,
    budgets_df: pd.DataFrame,
    txns_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Inject realistic, documented raw data quality issues for ETL cleaning demonstration."""
    raw_cust = customers_df.copy()
    raw_inc = income_df.copy()
    raw_bdg = budgets_df.copy()
    raw_txn = txns_df.drop(columns=["is_high_value_legit"]).copy()

    manifest = {}

    # 1. Customers missing values & city casing/typos
    n_c = len(raw_cust)
    miss_age = rng.choice(n_c, size=int(n_c * 0.030), replace=False)
    miss_city = rng.choice(n_c, size=int(n_c * 0.025), replace=False)
    miss_emp = rng.choice(n_c, size=int(n_c * 0.020), replace=False)
    miss_cs = rng.choice(n_c, size=int(n_c * 0.035), replace=False)
    raw_cust.loc[miss_age, "age"] = np.nan
    raw_cust.loc[miss_city, "city"] = np.nan
    raw_cust.loc[miss_emp, "employment_type"] = np.nan
    raw_cust.loc[miss_cs, "credit_score"] = np.nan

    # City typos & inconsistent casing
    ny_idx = raw_cust.index[raw_cust["city"] == "New York"].to_numpy()
    sf_idx = raw_cust.index[raw_cust["city"] == "San Francisco"].to_numpy()
    chi_idx = raw_cust.index[raw_cust["city"] == "Chicago"].to_numpy()
    if len(ny_idx) > 120:
        raw_cust.loc[rng.choice(ny_idx, 60, replace=False), "city"] = " new york "
        raw_cust.loc[rng.choice(ny_idx, 60, replace=False), "city"] = "NEW YORK"
    if len(sf_idx) > 80:
        raw_cust.loc[rng.choice(sf_idx, 75, replace=False), "city"] = "San Fransisco"
    if len(chi_idx) > 60:
        raw_cust.loc[rng.choice(chi_idx, 55, replace=False), "city"] = "chicago "

    manifest["customers_missing_age"] = len(miss_age)
    manifest["customers_missing_city"] = len(miss_city)
    manifest["customers_missing_employment"] = len(miss_emp)
    manifest["customers_missing_credit_score"] = len(miss_cs)
    manifest["customers_city_inconsistencies"] = 250

    # 2. Income formatting inconsistencies & small duplicate slice
    n_i = len(raw_inc)
    sal_idx = raw_inc.index[raw_inc["income_source"] == "Primary Salary"].to_numpy()
    raw_inc.loc[rng.choice(sal_idx, 450, replace=False), "income_source"] = "primary salary "
    raw_inc.loc[rng.choice(sal_idx, 300, replace=False), "income_source"] = "PRIMARY SALARY"
    inc_dups = raw_inc.sample(n=180, random_state=RANDOM_SEED)
    raw_inc = pd.concat([raw_inc, inc_dups], ignore_index=True)
    manifest["income_exact_duplicates"] = 180
    manifest["income_source_casing_issues"] = 750

    # 3. Budgets missing savings target & duplicates
    n_b = len(raw_bdg)
    miss_st = rng.choice(n_b, size=int(n_b * 0.030), replace=False)
    raw_bdg.loc[miss_st, "savings_target_amount"] = np.nan
    bdg_dups = raw_bdg.sample(n=140, random_state=RANDOM_SEED + 1)
    raw_bdg = pd.concat([raw_bdg, bdg_dups], ignore_index=True)
    manifest["budgets_missing_savings_target"] = len(miss_st)
    manifest["budgets_exact_duplicates"] = 140

    # 4. Transactions: missing values, messy payment methods, mixed date formats
    n_t = len(raw_txn)
    miss_pm = rng.choice(n_t, size=int(n_t * 0.022), replace=False)
    miss_merch = rng.choice(n_t, size=int(n_t * 0.018), replace=False)
    raw_txn.loc[miss_pm, "payment_method"] = np.nan
    raw_txn.loc[miss_merch, "merchant_name"] = np.nan

    # Inconsistent payment method strings
    pm_variants = {
        "Credit Card": ["credit card", "CREDIT CARD ", "Credit_Card"],
        "Debit Card": ["debit-card", "DEBIT CARD"],
        "Digital Wallet": ["Digital wallet", "digital_wallet"],
        "Auto-Debit": ["auto debit", "Auto_Debit"],
    }
    pm_dirty_count = 0
    for canonical, variants in pm_variants.items():
        elig = raw_txn.index[raw_txn["payment_method"] == canonical].to_numpy()
        take = min(len(elig), 900)
        chosen = rng.choice(elig, size=take, replace=False)
        raw_txn.loc[chosen, "payment_method"] = rng.choice(variants, size=take)
        pm_dirty_count += take

    # Mixed date formats (MM/DD/YYYY) on ~1.5% of rows
    date_dirty_idx = rng.choice(n_t, size=int(n_t * 0.015), replace=False)
    dt_parsed = pd.to_datetime(raw_txn.loc[date_dirty_idx, "transaction_date"])
    raw_txn.loc[date_dirty_idx, "transaction_date"] = dt_parsed.dt.strftime("%m/%d/%Y")

    # True Data Error rows (APPENDED so clean population stays intact & clean metrics remain pure)
    # a) Negative amounts (corrupted sign on non-refund records)
    neg_sample = raw_txn.sample(n=380, random_state=RANDOM_SEED + 10).copy()
    neg_sample["transaction_id"] = [f"TXN-ERRNEG-{i:04d}" for i in range(1, 381)]
    neg_sample["amount"] = -np.abs(neg_sample["amount"])

    # b) Zero-dollar glitch rows
    zero_sample = raw_txn.sample(n=120, random_state=RANDOM_SEED + 11).copy()
    zero_sample["transaction_id"] = [f"TXN-ERRZERO-{i:04d}" for i in range(1, 121)]
    zero_sample["amount"] = 0.0

    # c) Impossible magnitude errors (e.g., $99,999.99 or $450,000.00 coffee / grocery decimal shift)
    ext_sample = raw_txn[raw_txn["category_id"].isin(["CAT-02", "CAT-06", "CAT-08"])].sample(n=85, random_state=RANDOM_SEED + 12).copy()
    ext_sample["transaction_id"] = [f"TXN-ERREXT-{i:04d}" for i in range(1, 86)]
    ext_sample["amount"] = np.round(rng.uniform(25000.0, 480000.0, size=85), 2)

    # d) Out-of-range / impossible dates (future 2029 or 1999 epoch glitch)
    bad_date_sample = raw_txn.sample(n=80, random_state=RANDOM_SEED + 13).copy()
    bad_date_sample["transaction_id"] = [f"TXN-ERRDT-{i:04d}" for i in range(1, 81)]
    bad_dates = rng.choice(["2029-06-15", "2030-01-01", "1999-12-31"], size=80)
    bad_date_sample["transaction_date"] = bad_dates
    bad_date_sample["transaction_timestamp"] = [f"{d} 12:00:00" for d in bad_dates]

    # e) Orphan foreign keys (invalid customer_id or category_id)
    orphan_sample = raw_txn.sample(n=90, random_state=RANDOM_SEED + 14).copy()
    orphan_sample["transaction_id"] = [f"TXN-ERRFK-{i:04d}" for i in range(1, 91)]
    orphan_sample.iloc[:60, orphan_sample.columns.get_loc("customer_id")] = "CUST-99999"
    orphan_sample.iloc[60:, orphan_sample.columns.get_loc("category_id")] = "CAT-99"

    # f) Exact duplicate transaction_id rows (~1,200)
    exact_dups = raw_txn.sample(n=1200, random_state=RANDOM_SEED + 15).copy()

    # g) Near-duplicate gateway double-post rows (~720: new TXN ID, identical customer/cat/date/amount/merchant)
    near_dups = raw_txn[raw_txn["merchant_name"].notna()].sample(n=720, random_state=RANDOM_SEED + 16).copy()
    near_dups["transaction_id"] = [f"TXN-DUPGW-{i:04d}" for i in range(1, 721)]

    raw_txn = pd.concat(
        [raw_txn, neg_sample, zero_sample, ext_sample, bad_date_sample, orphan_sample, exact_dups, near_dups],
        ignore_index=True,
    )

    manifest.update(
        {
            "transactions_missing_payment_method": len(miss_pm),
            "transactions_missing_merchant": len(miss_merch),
            "transactions_payment_casing_issues": pm_dirty_count,
            "transactions_mixed_date_formats": len(date_dirty_idx),
            "transactions_negative_amount_errors": 380,
            "transactions_zero_amount_errors": 120,
            "transactions_impossible_magnitude_errors": 85,
            "transactions_out_of_range_date_errors": 80,
            "transactions_orphan_fk_errors": 90,
            "transactions_exact_duplicates": 1200,
            "transactions_near_duplicates": 720,
            "genuine_high_value_outliers_embedded": int(txns_df["is_high_value_legit"].sum()),
        }
    )

    return raw_cust, raw_inc, raw_bdg, raw_txn, manifest


def main() -> None:
    """Run deterministic synthetic dataset generation and export raw CSVs."""
    rng = np.random.default_rng(RANDOM_SEED)
    print("[FinSight] Generating synthetic personal finance datasets (seed=42)...")

    segments_df = build_customer_segments()
    categories_df = build_expense_categories()
    customers_df, latent = generate_customers(rng)
    active_matrix = build_active_matrix(rng, latent)
    income_df, budgets_df, cm_income = generate_income_and_budgets(
        rng, customers_df, segments_df, latent, active_matrix
    )
    txns_df = generate_transactions(rng, customers_df, cm_income, latent)

    # Update customer account_status based on Q4 activity (Oct-Dec)
    q4_active = active_matrix[:, 9:].any(axis=1)
    q3_active = active_matrix[:, 6:9].any(axis=1)
    customers_df["account_status"] = np.where(
        q4_active, "Active", np.where(q3_active, "At-Risk", "Dormant")
    )

    raw_cust, raw_inc, raw_bdg, raw_txn, manifest = inject_raw_data_defects(
        rng, customers_df, income_df, budgets_df, txns_df
    )

    # Save raw files
    segments_df.to_csv(RAW_DATA_DIR / "raw_customer_segments.csv", index=False)
    categories_df.to_csv(RAW_DATA_DIR / "raw_expense_categories.csv", index=False)
    raw_cust.to_csv(RAW_DATA_DIR / "raw_customers.csv", index=False)
    raw_inc.to_csv(RAW_DATA_DIR / "raw_income_records.csv", index=False)
    raw_bdg.to_csv(RAW_DATA_DIR / "raw_monthly_budgets.csv", index=False)
    raw_txn.to_csv(RAW_DATA_DIR / "raw_transactions.csv", index=False)

    manifest["raw_row_counts"] = {
        "customer_segments": len(segments_df),
        "expense_categories": len(categories_df),
        "customers": len(raw_cust),
        "income_records": len(raw_inc),
        "monthly_budgets": len(raw_bdg),
        "transactions": len(raw_txn),
    }
    manifest["is_synthetic"] = True
    manifest["random_seed"] = RANDOM_SEED

    with open(RAW_DATA_DIR / "generation_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"[FinSight] Exported raw synthetic CSVs to {RAW_DATA_DIR}")
    for k, v in manifest["raw_row_counts"].items():
        print(f"  - raw_{k}.csv: {v:,} rows")
    print(f"  - Embedded genuine high-value outliers: {manifest['genuine_high_value_outliers_embedded']:,}")


if __name__ == "__main__":
    main()
