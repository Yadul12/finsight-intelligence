"""Static GitHub Pages build & aggregate JSON integrity verification for FinSight."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from build_static_site import build_static_site
from config.settings import DOCS_DIR
from src.analytics.kpis import apply_filters, compute_executive_kpis, load_processed_tables


def test_finsight_static_site_build_and_parity():
    build_static_site()

    assert (DOCS_DIR / "index.html").exists()
    assert (DOCS_DIR / ".nojekyll").exists()
    assert (DOCS_DIR / "assets" / "css" / "workbench.css").exists()
    assert (DOCS_DIR / "assets" / "js" / "workbench.js").exists()

    data_dir = DOCS_DIR / "data"
    for fname in ["metadata.json", "overview.json", "trends.json", "segments.json", "deep_dive.json", "insights.json"]:
        p = data_dir / fname
        assert p.exists(), f"Missing {fname}"
        raw = p.read_text(encoding="utf-8")
        assert "NaN" not in raw and "Infinity" not in raw
        assert '"full_name"' not in raw
        json.loads(raw)

    total_bytes = sum(f.stat().st_size for f in data_dir.glob("*.json"))
    assert total_bytes < 2_000_000, f"Static JSON payload too large: {total_bytes} bytes"

    canonical = compute_executive_kpis(apply_filters(load_processed_tables()))
    overview = json.loads((data_dir / "overview.json").read_text(encoding="utf-8"))
    kpis = overview["baseline_kpis"]

    assert math.isclose(kpis["total_income"], canonical["total_income"], abs_tol=0.05)
    assert math.isclose(kpis["total_expenditure"], canonical["total_expenditure"], abs_tol=0.05)
    assert math.isclose(kpis["total_savings"], canonical["total_savings"], abs_tol=0.05)
    assert math.isclose(kpis["savings_rate_pct"], canonical["savings_rate_pct"], abs_tol=0.02)
    assert math.isclose(kpis["m1_customer_retention_pct"], canonical["m1_customer_retention_pct"], abs_tol=0.02)

    inc_cube = overview["inc_cube"]
    spend_cube = overview["spend_cube"]
    assert math.isclose(sum(r["inc"] for r in inc_cube), canonical["total_income"], abs_tol=5.0)
    assert math.isclose(sum(r["spend"] for r in spend_cube), canonical["total_expenditure"], abs_tol=5.0)
    assert sum(r["txns"] for r in spend_cube) == canonical["total_transactions"]

    meta = json.loads((data_dir / "metadata.json").read_text(encoding="utf-8"))
    for fig in meta["figures"]:
        assert (DOCS_DIR / "figures" / fig["filename"]).exists()
