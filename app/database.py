"""SQLite database layer for Autonomous AI Media Empire."""
import sqlite3
import json
from datetime import datetime, timezone
from contextlib import contextmanager
from typing import Any, Dict, List, Optional
from .config import DB_PATH, BRANDS, FREE_QUOTAS


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS brands (
            slug TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            status TEXT NOT NULL,
            category TEXT NOT NULL,
            language TEXT NOT NULL,
            target_geo TEXT NOT NULL,
            tagline TEXT NOT NULL,
            palette_json TEXT NOT NULL,
            daily_shorts_target INTEGER NOT NULL,
            weekly_longform_target INTEGER NOT NULL,
            platforms_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS trends (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fingerprint TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            source_name TEXT NOT NULL,
            source_url TEXT NOT NULL,
            category TEXT NOT NULL,
            event_date TEXT,
            published_at TEXT,
            score_breakdown_json TEXT NOT NULL,
            total_score REAL NOT NULL,
            safety_status TEXT NOT NULL, -- SAFE | SKIPPED_SENSITIVE
            safety_reason TEXT,
            brand_slug TEXT,
            editorial_status TEXT NOT NULL, -- DISCOVERED | SELECTED | SKIPPED | SCRIPTED | RENDERED
            discovered_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS research_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trend_id INTEGER NOT NULL,
            verified_facts_json TEXT NOT NULL,
            uncertainties_json TEXT NOT NULL,
            sources_json TEXT NOT NULL,
            confidence_level TEXT NOT NULL,
            checked_at TEXT NOT NULL,
            FOREIGN KEY (trend_id) REFERENCES trends(id)
        );

        CREATE TABLE IF NOT EXISTS scripts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trend_id INTEGER NOT NULL,
            brand_slug TEXT NOT NULL,
            duration_label TEXT NOT NULL,
            format_type TEXT NOT NULL,
            hook TEXT NOT NULL,
            angle TEXT NOT NULL,
            body_json TEXT NOT NULL,
            full_text TEXT NOT NULL,
            platform_variants_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (trend_id) REFERENCES trends(id)
        );

        CREATE TABLE IF NOT EXISTS media_assets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            script_id INTEGER,
            brand_slug TEXT NOT NULL,
            asset_type TEXT NOT NULL, -- video_9x16 | video_16x9 | thumbnail | srt | meme
            file_path TEXT NOT NULL,
            aspect_ratio TEXT NOT NULL,
            duration_sec REAL,
            resolution TEXT,
            file_size_bytes INTEGER,
            qc_passed INTEGER NOT NULL DEFAULT 0,
            qc_report_json TEXT NOT NULL,
            ai_disclosure_required INTEGER NOT NULL DEFAULT 0,
            copyright_status TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS publishing_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idempotency_key TEXT UNIQUE NOT NULL,
            brand_slug TEXT NOT NULL,
            asset_id INTEGER NOT NULL,
            platform TEXT NOT NULL,
            title TEXT NOT NULL,
            caption TEXT NOT NULL,
            hashtags_json TEXT NOT NULL,
            scheduled_for TEXT,
            status TEXT NOT NULL, -- STAGED_AWAITING_OAUTH | PUBLISHED | FAILED | RETRYING | SKIPPED
            platform_media_id TEXT,
            published_url TEXT,
            retry_count INTEGER NOT NULL DEFAULT 0,
            last_error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (asset_id) REFERENCES media_assets(id)
        );

        CREATE TABLE IF NOT EXISTS analytics_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER,
            platform TEXT NOT NULL,
            brand_slug TEXT NOT NULL,
            window_label TEXT NOT NULL, -- 24h | 7d | 30d
            views INTEGER NOT NULL DEFAULT 0,
            reach INTEGER NOT NULL DEFAULT 0,
            impressions INTEGER NOT NULL DEFAULT 0,
            watch_time_min REAL NOT NULL DEFAULT 0.0,
            retention_pct REAL NOT NULL DEFAULT 0.0,
            shares INTEGER NOT NULL DEFAULT 0,
            saves INTEGER NOT NULL DEFAULT 0,
            comments INTEGER NOT NULL DEFAULT 0,
            followers_gained INTEGER NOT NULL DEFAULT 0,
            ctr_pct REAL NOT NULL DEFAULT 0.0,
            data_source TEXT NOT NULL, -- LIVE_API | NOT_CONNECTED
            recorded_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS experiments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            hypothesis TEXT NOT NULL,
            variant_a TEXT NOT NULL,
            variant_b TEXT NOT NULL,
            metric TEXT NOT NULL,
            status TEXT NOT NULL, -- PLANNED | RUNNING | CONCLUDED
            winner TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS affiliate_programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            region TEXT NOT NULL,
            entry_cost_inr REAL NOT NULL,
            qualification_rule TEXT NOT NULL,
            commission_summary TEXT NOT NULL,
            payout_threshold TEXT NOT NULL,
            approval_status TEXT NOT NULL, -- NOT_APPLIED | PENDING | APPROVED | PAUSED
            tracking_link_allowed INTEGER NOT NULL DEFAULT 0,
            notes TEXT,
            source_url TEXT
        );

        CREATE TABLE IF NOT EXISTS financial_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entry_type TEXT NOT NULL, -- EXPENSE | REVENUE_ESTIMATED | REVENUE_PENDING | REVENUE_APPROVED | REVENUE_PAID
            provider TEXT NOT NULL,
            description TEXT NOT NULL,
            amount_inr REAL NOT NULL,
            status TEXT NOT NULL, -- BLOCKED | RECORDED | VERIFIED_PAID
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS quota_usage (
            resource_key TEXT PRIMARY KEY,
            daily_limit REAL NOT NULL,
            used_today REAL NOT NULL DEFAULT 0.0,
            unit TEXT NOT NULL,
            cost_inr REAL NOT NULL DEFAULT 0.0,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS agent_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_name TEXT NOT NULL,
            action TEXT NOT NULL,
            status TEXT NOT NULL, -- OK | SKIPPED | BLOCKED | ERROR
            details_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_type TEXT NOT NULL, -- DAILY | WEEKLY | MONTHLY
            content_md TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """)

        # Seed brands
        for b in BRANDS.values():
            conn.execute("""
                INSERT OR IGNORE INTO brands
                (slug, name, status, category, language, target_geo, tagline, palette_json, daily_shorts_target, weekly_longform_target, platforms_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                b.slug, b.name, b.status, b.category, b.language, b.target_geo, b.tagline,
                json.dumps({"primary": b.primary_color, "secondary": b.secondary_color, "accent": b.accent_color, "bg": b.bg_color, "text": b.text_color}),
                b.daily_shorts_target, b.weekly_longform_target, json.dumps(b.platforms), utc_now()
            ))

        # Seed free quotas
        for k, v in FREE_QUOTAS.items():
            conn.execute("""
                INSERT OR IGNORE INTO quota_usage
                (resource_key, daily_limit, used_today, unit, cost_inr, updated_at)
                VALUES (?, ?, 0.0, ?, ?, ?)
            """, (k, v["daily_limit"], v["unit"], v["cost_inr"], utc_now()))

        # Seed verified India-eligible affiliate programs (none falsely marked APPROVED)
        existing_aff = conn.execute("SELECT COUNT(*) FROM affiliate_programs").fetchone()[0]
        if existing_aff == 0:
            affiliates = [
                ("EarnKaro (Flipkart/Myntra)", "India", 0.0, "Free signup with mobile number; no site/PAN to start", "Flipkart up to 8%; Fashion 6.4-8%; Electronics 2.4%", "INR 10 min", "NOT_APPLIED", 0, "Fastest zero-cost retail affiliate start", "https://earnkaro.com/blog/earn-money-by-becoming-a-flipkart-affiliate/"),
                ("Amazon Associates India", "India", 0.0, "3 qualifying sales in 180 days; public channel accepted", "6.4% Beauty, 3.78% Books, 2.24% Electronics, 1% Mobiles (0% Apple)", "INR 1,000 NEFT min", "NOT_APPLIED", 0, "Apply once channel has consistent original uploads", "https://affiliate-program.amazon.in/"),
                ("Cuelinks (Amazon/Flipkart/Myntra)", "India", 0.0, "Free signup; PAN mandatory for TDS payout", "Flipkart up to 7.2%; Myntra up to 8.55% CPS", "INR 500 min", "NOT_APPLIED", 0, "Myntra prohibits Telegram promo", "https://www.cuelinks.com/campaigns/myntra-affiliate-program"),
                ("Mangools / OutlierKit / Frase (SaaS)", "Global (USD)", 0.0, "Free creator signup; no paid website required on Mangools/OutlierKit", "20%-35% recurring SaaS commissions", "$0-$100 min (PayPal/Wise)", "NOT_APPLIED", 0, "Ideal high-LTV match for SignalZero AI & Tech", "https://superframeworks.com/articles/best-saas-ai-affiliate-programs"),
            ]
            conn.executemany("""
                INSERT INTO affiliate_programs
                (name, region, entry_cost_inr, qualification_rule, commission_summary, payout_threshold, approval_status, tracking_link_allowed, notes, source_url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, affiliates)

        # Seed initial controlled experiments
        existing_exp = conn.execute("SELECT COUNT(*) FROM experiments").fetchone()[0]
        if existing_exp == 0:
            exps = [
                ("Hook Style Test #1", "Surprising statistic hooks drive higher 3s retention than question hooks on AI Shorts.", "Question hook", "Data-backed surprising fact hook", "3-second hold rate & completion %", "PLANNED", None, utc_now()),
                ("Duration Test #1", "30-35s crisp pacing outperforms 55-60s pacing for cold Shorts audiences.", "30-35s Short", "50-60s Short", "Average percentage viewed", "PLANNED", None, utc_now()),
            ]
            conn.executemany("""
                INSERT INTO experiments
                (name, hypothesis, variant_a, variant_b, metric, status, winner, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, exps)


def log_agent(agent_name: str, action: str, status: str, details: Dict[str, Any]) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO agent_logs (agent_name, action, status, details_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (agent_name, action, status, json.dumps(details), utc_now()),
        )
