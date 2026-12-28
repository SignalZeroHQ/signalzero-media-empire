# Autonomous AI Media Empire — Operational Handover (₹0 Hard Cap)

A complete, zero-capital, multi-agent digital media production and operations system built for **India + Global high-RPM English/Hinglish audiences**.

## Non-Negotiable Architecture Rules
- **Hard Budget Cap:** `₹0.00` enforced in code (`app/budget.py`). Any paid API/hosting operation raises `BudgetViolationError` and is logged as `BLOCKED`.
- **Zero Fake Metrics:** Live views, subscribers, and revenue remain `0` until official OAuth tokens are connected. Unconnected posts are marked `STAGED_AWAITING_OAUTH`, never `PUBLISHED`.
- **Zero Unlicensed Assets:** All sample graphics, charts, and ambient audio are generated locally via Pillow, Matplotlib, NumPy, and FFmpeg (`CLEAR_100PCT_ORIGINAL`).
- **Safety-First Autonomy:** Sensitive topics (elections, medical treatment claims, unverified rumors, personalized stock tips) are auto-skipped before scripting.

## Verified 2026–2027 Market & Policy Highlights
- **Flagship Brand:** `SignalZero` (AI, Tech & Cybersecurity Awareness — Niche scores **24/25** & **23/25**).
- **YouTube YPP Update (Feb 1, 2027):** New ad-revenue applicants need **1,000 subs + 8,000 watch hrs/365d** OR **20M Shorts views/90d**. Fan Funding remains at 500 subs + 3,000 watch hrs / 3M Shorts views.
- **YouTube Data API v3 (Nov 2026):** Unverified projects are no longer locked to private uploads; default free quota is **100 `videos.insert`/day**, **100 `search.list`/day**, and **10,000 units/day**.
- **Instagram in India:** Pays **₹0 per view**. Monetization is via Gifts (500+ followers), Creator Marketplace (1K+), Flipkart/Myntra links (2K+), brand deals, and bio-link affiliates.
- **Excluded Tools:** **TikTok** and **CapCut** are banned in India and excluded from this stack. **edge-tts** carries Microsoft commercial-use ToS risk; use **Kokoro-82M (Apache 2.0)** locally for voiced renders.
- **Fastest ₹0 Affiliate Path:** **EarnKaro** (mobile signup only, ₹10 min payout) → **Cuelinks** (₹500 min, PAN) → **Amazon Associates India** (3 qualifying sales/180 days, ₹1,000 NEFT min) + **SaaS/AI recurring affiliates** (20–35%).

## Project Structure
- `app/config.py` — Hard ₹0 limit, quotas, YPP thresholds, excluded keywords, brand definitions
- `app/database.py` — SQLite WAL database schema + verified seed data
- `app/budget.py` — INR 0.00 Financial Controller & free-quota tracker
- `app/agents.py` — All 11 coordinated agents (AI CEO, Trend Intelligence, Research/Fact-Check, Viral Strategist, Scriptwriter, Creative Director, Video Production/QC, Meme Generator, Publishing Agent, Growth Analyst, Monetisation Manager)
- `app/pipeline.py` — End-to-end Trend-to-Publication orchestrator
- `app/main.py` — FastAPI backend API (`/api/health`, `/api/dashboard`, `/api/run-cycle`, `/api/reports/{type}`)
- `app/scheduler.py` — Lightweight Python loop (no paid cloud cron required)
- `scripts/run_cycle.py` — CLI runner executing one full verified cycle
- `scripts/setup_windows.ps1` — One-click Windows installer (Python 3.12, FFmpeg, Git, venv, Task Scheduler)
- `tests/test_pipeline.py` — Automated acceptance-criteria test suite

## Running Locally
### Linux / Cloud VM
```bash
python3 scripts/run_cycle.py
python3 -m unittest tests/test_pipeline.py -v
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Windows PC (One-Time Setup)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
```
**Honest Uptime Limitation:** If you run this on your personal Windows PC, scheduled daily execution runs **only while the PC is powered on**. For zero-cost cloud scheduling, GitHub Actions free tier gives **2,000 Linux min/month** (private repos) or free on public repos, and Cloudflare Workers Free offers **100,000 req/day** (10 ms CPU cap — lightweight orchestration only, not FFmpeg rendering).

## One-Time Owner OAuth Setup (Never Paste Passwords)
Copy `.env.example` to `.env` and populate after approving official OAuth apps:
1. **YouTube Data API v3:** Create a free Google Cloud project → enable YouTube Data API v3 → OAuth consent screen → store `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_OAUTH_REFRESH_TOKEN`.
2. **Instagram Graph API v26.0:** Switch to an Instagram **Business** account linked to a Meta Developer app → grant `instagram_business_basic` and `instagram_business_content_publish` → store `META_IG_USER_ID` and `META_IG_ACCESS_TOKEN`.
3. **India Affiliate Disclosures (ASCI):** Keep affiliate disclosure visible for ≥3s (videos ≤15s), 1/3rd length (15s–2m), or full mention section (≥2m).
