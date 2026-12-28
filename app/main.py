"""FastAPI Control Plane for Autonomous AI Media Empire."""
import json
from typing import Dict, Any, List
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from .budget import FinancialController
from .config import HARD_BUDGET_LIMIT_INR, YPP_THRESHOLDS
from .database import get_conn, init_db
from .pipeline import run_autonomous_cycle
from .reporting import generate_report

app = FastAPI(title="Autonomous AI Media Empire", version="1.0.0")


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {"status": "ok", "hard_budget_limit_inr": HARD_BUDGET_LIMIT_INR, "paid_apis_enabled": False}


@app.get("/api/dashboard")
def dashboard_summary() -> Dict[str, Any]:
    init_db()
    fc = FinancialController()
    with get_conn() as conn:
        brands = [dict(r) for r in conn.execute("SELECT * FROM brands").fetchall()]
        trends = [dict(r) for r in conn.execute("SELECT * FROM trends ORDER BY total_score DESC LIMIT 20").fetchall()]
        scripts = [dict(r) for r in conn.execute("SELECT id, trend_id, brand_slug, duration_label, format_type, hook, angle, created_at FROM scripts ORDER BY id DESC LIMIT 10").fetchall()]
        assets = [dict(r) for r in conn.execute("SELECT * FROM media_assets ORDER BY id DESC LIMIT 10").fetchall()]
        queue = [dict(r) for r in conn.execute("SELECT * FROM publishing_queue ORDER BY id DESC LIMIT 20").fetchall()]
        analytics = [dict(r) for r in conn.execute("SELECT * FROM analytics_snapshots ORDER BY id DESC LIMIT 10").fetchall()]
        experiments = [dict(r) for r in conn.execute("SELECT * FROM experiments ORDER BY id DESC").fetchall()]
        affiliates = [dict(r) for r in conn.execute("SELECT * FROM affiliate_programs").fetchall()]
        quotas = [dict(r) for r in conn.execute("SELECT * FROM quota_usage").fetchall()]
        logs = [dict(r) for r in conn.execute("SELECT * FROM agent_logs ORDER BY id DESC LIMIT 25").fetchall()]
        reports = [dict(r) for r in conn.execute("SELECT * FROM reports ORDER BY id DESC LIMIT 5").fetchall()]

    return {
        "financials": fc.get_summary(),
        "ypp_thresholds": YPP_THRESHOLDS,
        "brands": brands,
        "trends": trends,
        "scripts": scripts,
        "assets": assets,
        "publishing_queue": queue,
        "analytics": analytics,
        "experiments": experiments,
        "affiliates": affiliates,
        "quotas": quotas,
        "agent_logs": logs,
        "reports": reports,
    }


@app.post("/api/run-cycle")
def trigger_cycle() -> JSONResponse:
    res = run_autonomous_cycle(use_live_rss=True)
    return JSONResponse(content=res)


@app.post("/api/reports/{report_type}")
def create_report(report_type: str) -> Dict[str, Any]:
    return generate_report(report_type)
