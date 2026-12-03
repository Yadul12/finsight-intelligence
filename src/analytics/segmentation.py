"""Behavioral Customer Segmentation, Financial Discipline Scoring & K-Means Clustering."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler


def build_customer_feature_table(
    customers: pd.DataFrame,
    cms: pd.DataFrame,
    transactions: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate per-customer financial behavior features for segmentation & clustering."""
    if cms.empty or transactions.empty:
        return pd.DataFrame()

    c_fin = (
        cms.groupby("customer_id", as_index=False)
        .agg(
            active_months=("summary_month", "count"),
            annual_income=("total_net_income", "sum"),
            annual_spend=("total_spend", "sum"),
            essential_spend=("essential_spend", "sum"),
            discretionary_spend=("discretionary_spend", "sum"),
            annual_savings=("net_savings", "sum"),
            avg_budget_util=("budget_utilisation_pct", "mean"),
            over_budget_months=("budget_utilisation_pct", lambda s: int((s > 100.0).sum())),
            deficit_months=("net_savings", lambda s: int((s < 0).sum())),
        )
    )

    t_beh = (
        transactions.groupby("customer_id", as_index=False)
        .agg(
            total_txns=("transaction_id", "count"),
            avg_ticket=("amount", "mean"),
            weekend_txn_share=("is_weekend", "mean"),
            recurring_share=("is_recurring", "mean"),
            high_value_txns=("is_high_value_legit", "sum"),
            distinct_categories=("category_id", "nunique"),
        )
    )

    df = customers.merge(c_fin, on="customer_id", how="inner").merge(t_beh, on="customer_id", how="left")
    df["monthly_avg_income"] = df["annual_income"] / df["active_months"]
    df["monthly_avg_spend"] = df["annual_spend"] / df["active_months"]
    df["savings_rate_pct"] = np.where(df["annual_income"] > 0, df["annual_savings"] / df["annual_income"] * 100.0, 0.0)
    df["discretionary_share_pct"] = np.where(df["annual_spend"] > 0, df["discretionary_spend"] / df["annual_spend"] * 100.0, 0.0)
    df["over_budget_rate_pct"] = df["over_budget_months"] / df["active_months"] * 100.0
    df["weekend_txn_share_pct"] = df["weekend_txn_share"].fillna(0.0) * 100.0

    # Composite Financial Discipline Score (0 to 100)
    # 40% Savings Rate (scaled 0..35% -> 0..40)
    # 30% Budget Adherence (100 - overshoot beyond 90%, bounded 0..30)
    # 15% Credit Health (credit_score 500..850 -> 0..15)
    # 15% Deficit Avoidance (1 - deficit_months/active_months -> 0..15)
    sr_score = np.clip(df["savings_rate_pct"] / 35.0, 0.0, 1.0) * 40.0
    bud_score = np.clip(1.0 - np.maximum(df["avg_budget_util"].fillna(100.0) - 90.0, 0.0) / 35.0, 0.0, 1.0) * 30.0
    cred_score = np.clip((df["credit_score"] - 500.0) / 350.0, 0.0, 1.0) * 15.0
    def_score = (1.0 - df["deficit_months"] / df["active_months"]) * 15.0
    df["discipline_score"] = (sr_score + bud_score + cred_score + def_score).round(1)

    df["discipline_tier"] = np.where(
        (df["savings_rate_pct"] >= 25.0) & (df["avg_budget_util"] <= 95.0),
        "Tier 1: Exemplary Savers",
        np.where(
            (df["savings_rate_pct"] >= 15.0) & (df["avg_budget_util"] <= 102.0),
            "Tier 2: Steady Planners",
            np.where(df["savings_rate_pct"] >= 5.0, "Tier 3: Margin-Constrained", "Tier 4: Financially Vulnerable"),
        ),
    )
    return df


def run_behavioral_kmeans(
    cust_features: pd.DataFrame,
    k_range: range = range(2, 7),
    random_state: int = 42,
) -> dict:
    """Standardize behavioral features, sweep k via silhouette score, fit optimal K-Means + PCA 2D."""
    feature_cols = [
        "monthly_avg_income",
        "savings_rate_pct",
        "avg_budget_util",
        "discretionary_share_pct",
        "active_months",
        "credit_score",
    ]
    clean = cust_features.dropna(subset=feature_cols).copy()
    X = clean[feature_cols].to_numpy(dtype=float)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Sample up to 3,500 rows for fast exact silhouette evaluation
    rng = np.random.default_rng(random_state)
    eval_idx = rng.choice(len(X_scaled), size=min(len(X_scaled), 3500), replace=False)

    scores = []
    for k in k_range:
        km = KMeans(n_clusters=k, n_init=10, random_state=random_state)
        labels_k = km.fit_predict(X_scaled)
        sil = float(silhouette_score(X_scaled[eval_idx], labels_k[eval_idx]))
        scores.append({"k": k, "silhouette_score": round(sil, 4), "inertia": round(float(km.inertia_), 1)})

    scores_df = pd.DataFrame(scores)
    # Pick optimal k >= 3 for actionable multi-persona granularity while reporting full k=2..6 sweep
    best_row = scores_df.loc[scores_df["silhouette_score"].idxmax()]
    best_k = int(best_row["k"])

    # Also fit k=4 behavioral personas if best_k == 2, or use best_k directly; let's strictly honor best_k from silhouette!
    final_km = KMeans(n_clusters=best_k, n_init=15, random_state=random_state)
    clean["cluster_id"] = final_km.fit_predict(X_scaled)

    # Order clusters by average savings_rate_pct descending and label cleanly
    order = clean.groupby("cluster_id")["savings_rate_pct"].mean().sort_values(ascending=False).index.tolist()
    rank_map = {cid: idx for idx, cid in enumerate(order)}
    clean["cluster_rank"] = clean["cluster_id"].map(rank_map)

    persona_names = [
        "High-Capacity Disciplined Savers",
        "Balanced Core Planners",
        "Discretionary Lifestyle Spenders",
        "Budget-Strained Watchlist",
        "Emerging Variable Earners",
        "High-Risk Deficit Cluster",
    ]
    clean["cluster_label"] = clean["cluster_rank"].apply(lambda r: f"C{r + 1}: {persona_names[r]}")

    pca = PCA(n_components=2, random_state=random_state)
    coords = pca.fit_transform(X_scaled)
    clean["pca_1"] = coords[:, 0]
    clean["pca_2"] = coords[:, 1]

    profiles = (
        clean.groupby("cluster_label", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_monthly_income=("monthly_avg_income", "mean"),
            avg_savings_rate_pct=("savings_rate_pct", "mean"),
            avg_budget_util_pct=("avg_budget_util", "mean"),
            avg_discretionary_share_pct=("discretionary_share_pct", "mean"),
            avg_active_months=("active_months", "mean"),
            avg_credit_score=("credit_score", "mean"),
            avg_discipline_score=("discipline_score", "mean"),
        )
        .round(2)
        .sort_values("avg_savings_rate_pct", ascending=False)
    )

    return {
        "best_k": best_k,
        "silhouette_sweep": scores_df,
        "pca_explained_variance": [round(float(v * 100.0), 2) for v in pca.explained_variance_ratio_],
        "clustered_df": clean,
        "profiles": profiles,
        "feature_cols": feature_cols,
    }
