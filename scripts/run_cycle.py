"""Fully automated daily cycle (English-only by default, optional --include-hindi):
1. Retries any RETRY_PENDING YouTube uploads from previous rate-limited runs.
2. Pulls LIVE public RSS trends + fetches real article bodies (INR 0.00).
3. Chooses (and periodically invents) a fitting video format informed by live YouTube views.
4. Scripts dynamic 3-9 beat English Short (Ollama), renders with Kokoro + FFmpeg, archives uniquely.
5. Generates dynamic per-trend thumbnail & graphic, uploads Short + attaches custom thumbnail,
   injects optional affiliate links + ASCI disclosure from .env (zero fake links).
6. Pulls REAL live YouTube channel/video analytics into SQLite and refreshes Daily Report + dashboard.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from app.agents import ScriptwriterAgent, VideoProductionAgent
from app.budget import FinancialController
from app.config import OUTPUT_DIR
from app.database import get_conn, init_db, utc_now
from app.pipeline import run_autonomous_cycle
from app.reporting import generate_report
from export_dashboard_html import export_html
from fetch_youtube_analytics import fetch_and_store_analytics
from publish_youtube import load_dotenv, set_thumbnail, upload_video


def smart_trim_title(text: str, max_len: int) -> str:
    """Trims a title cleanly on a word boundary so words are never cut in half."""
    clean = " ".join(text.strip().split())
    if len(clean) <= max_len:
        return clean
    cut = clean[:max_len].rsplit(" ", 1)[0].rstrip(" -:|,.")
    return cut if cut else clean[:max_len]


def build_affiliate_block() -> str:
    """Optional .env-driven affiliate section with ASCI disclosure (stays blank if unset)."""
    custom = os.getenv("AFFILIATE_LINKS_TEXT", "").strip()
    primary_url = os.getenv("AFFILIATE_PRIMARY_URL", "").strip()
    if not custom and not primary_url:
        return ""
    lines = ["\nUseful tools & links:"]
    if custom:
        lines.append(custom)
    elif primary_url:
        lines.append(primary_url)
    lines.append("Disclosure: Some links above may be affiliate links; SignalZero may earn a small commission at no extra cost to you.")
    return "\n".join(lines) + "\n"


def record_youtube_published(asset_id: int, brand_slug: str, title: str, desc: str, tags: list[str], vid_id: str, url: str) -> None:
    now = utc_now()
    key = f"{brand_slug}|{asset_id}|youtube_shorts|{vid_id}"
    with get_conn() as conn:
        updated = conn.execute(
            "UPDATE publishing_queue SET status='PUBLISHED', platform_media_id=?, published_url=?, updated_at=? "
            "WHERE asset_id=? AND platform='youtube_shorts'",
            (vid_id, url, now, asset_id),
        ).rowcount
        if updated == 0:
            conn.execute(
                """
                INSERT OR REPLACE INTO publishing_queue
                (idempotency_key, brand_slug, asset_id, platform, title, caption, hashtags_json,
                 scheduled_for, status, platform_media_id, published_url, retry_count, created_at, updated_at)
                VALUES (?, ?, ?, 'youtube_shorts', ?, ?, ?, ?, 'PUBLISHED', ?, ?, 0, ?, ?)
                """,
                (key, brand_slug, asset_id, title, desc, json.dumps(tags), now, vid_id, url, now, now),
            )


def mark_youtube_retry(asset_id: int, error_msg: str) -> None:
    now = utc_now()
    with get_conn() as conn:
        conn.execute(
            "UPDATE publishing_queue SET status='RETRY_PENDING', retry_count=retry_count+1, updated_at=? "
            "WHERE asset_id=? AND platform='youtube_shorts' AND status != 'PUBLISHED'",
            (now, asset_id),
        )
    print(f"[RETRY_QUEUE] Marked asset_id={asset_id} as RETRY_PENDING ({error_msg[:120]})", flush=True)


def retry_pending_youtube_uploads(privacy: str, max_retries: int = 2) -> list[dict]:
    """Retries queued YouTube uploads that previously hit rate limits or transient errors."""
    results = []
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT pq.asset_id, pq.brand_slug, pq.title, pq.caption, pq.hashtags_json, pq.retry_count, m.file_path
            FROM publishing_queue pq
            JOIN media_assets m ON m.id = pq.asset_id
            WHERE pq.platform = 'youtube_shorts'
              AND pq.status = 'RETRY_PENDING'
              AND pq.retry_count < 5
            ORDER BY pq.id ASC
            LIMIT ?
            """,
            (max_retries,),
        ).fetchall()

    for r in rows:
        mp4 = Path(r["file_path"])
        if not mp4.exists():
            continue
        tags = ["AI", "Tech", "Cybersecurity", "Shorts", "SignalZero"]
        try:
            tags_raw = json.loads(r["hashtags_json"] or "[]")
            if isinstance(tags_raw, list) and tags_raw:
                tags = [str(t).lstrip("#") for t in tags_raw][:12]
        except Exception:
            pass
        print(f"[RETRY_QUEUE] Retrying asset_id={r['asset_id']} ({mp4.name})...", flush=True)
        try:
            up = upload_video(mp4, r["title"], r["caption"], tags, privacy=privacy)
            thumb = mp4.parent / "thumbnail_16x9.png"
            if thumb.exists():
                set_thumbnail(up["video_id"], thumb)
            record_youtube_published(r["asset_id"], r["brand_slug"], r["title"], r["caption"], tags, up["video_id"], up["url"])
            results.append({"asset_id": r["asset_id"], "status": "PUBLISHED", **up})
            print(f"[RETRY_OK] PUBLISHED_CONFIRMED: {up['url']}", flush=True)
        except Exception as exc:
            err = str(exc)
            mark_youtube_retry(r["asset_id"], err)
            results.append({"asset_id": r["asset_id"], "status": "RETRY_PENDING", "error": err[:200]})
            if "uploadLimitExceeded" in err:
                print("[RETRY_QUEUE] YouTube 24h cap still active; stopping retries cleanly.", flush=True)
                break
    return results


def load_latest_script(brand_slug: str = "signalzero") -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, brand_slug, duration_label, body_json, full_text FROM scripts "
            "WHERE brand_slug=? ORDER BY id DESC LIMIT 1",
            (brand_slug,),
        ).fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "brand_slug": row["brand_slug"],
        "duration_label": row["duration_label"],
        "sections": json.loads(row["body_json"]),
        "full_text": row["full_text"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one autonomous daily cycle (English-only by default).")
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default=None, help="Override YouTube upload privacy")
    parser.add_argument("--skip-upload", action="store_true", help="Render and QC only; do not upload to YouTube")
    parser.add_argument("--no-rss", action="store_true", help="Skip live RSS fetch")
    parser.add_argument("--include-hindi", action="store_true", help="Also build & upload optional Hindi/Hinglish version")
    args = parser.parse_args()

    init_db()
    load_dotenv(ROOT / ".env")
    FinancialController()
    privacy = args.privacy or os.getenv("AUTO_UPLOAD_PRIVACY", "public")

    if not args.skip_upload:
        retry_pending_youtube_uploads(privacy=privacy)

    print("=== [1/5] Running Autonomous Production Cycle (RSS -> Article Fetch -> FormatEngine -> Ollama -> Kokoro -> FFmpeg -> QC) ===", flush=True)
    result = run_autonomous_cycle(use_live_rss=not args.no_rss)
    print(f"Cycle status: {result.get('status')} | format={result.get('video_format')} | trend={result.get('selected_trend')}", flush=True)

    uploads = []
    if result.get("status") == "OK":
        en_video = result.get("video", {})
        en_qc = en_video.get("qc", {})
        en_mp4 = Path(en_video.get("file_path", ""))
        en_thumb = Path((result.get("thumbnail") or {}).get("file_path", ""))
        en_title = f"{smart_trim_title(result['selected_trend'], 75)} #AI #Tech #Shorts"
        affiliate_block = build_affiliate_block()
        en_desc = (
            f"{result['selected_trend']}\n\n"
            f"Educational breakdown by SignalZero.\n"
            f"{affiliate_block}\n"
            f"#AI #Tech #Cybersecurity #Shorts #SignalZero"
        )
        en_tags = ["AI", "Tech", "Cybersecurity", "Shorts", "Open Source", "SignalZero"]

        if not args.skip_upload and en_qc.get("passed") and en_mp4.exists():
            print(f"=== [2/5] Auto-uploading ENGLISH Short ({en_mp4.name}, privacy={privacy}) ===", flush=True)
            try:
                up = upload_video(en_mp4, en_title, en_desc, en_tags, privacy=privacy)
                if en_thumb.exists():
                    thumb_ok = set_thumbnail(up["video_id"], en_thumb)
                    print(f"[EN] Custom thumbnail attached={thumb_ok}", flush=True)
                record_youtube_published(en_video["asset_id"], "signalzero", en_title, en_desc, en_tags, up["video_id"], up["url"])
                uploads.append({"lang": "EN", "status": "PUBLISHED", **up})
                print(f"[EN] PUBLISHED_CONFIRMED: {up['url']} (id={up['video_id']})", flush=True)
            except Exception as exc:
                mark_youtube_retry(en_video["asset_id"], str(exc))
                uploads.append({"lang": "EN", "status": "RETRY_PENDING", "error": str(exc)[:300]})
                print(f"[EN] UPLOAD_QUEUED_FOR_RETRY: {exc}", flush=True)

        en_script = load_latest_script("signalzero")
        if args.include_hindi and en_script:
            print("=== [3/5] Building Optional HINDI Voiceover Companion ===", flush=True)
            hi_script = ScriptwriterAgent().translate_script_to_hindi(en_script)
            hi_mp4 = OUTPUT_DIR / "sample_short_9x16_hi.mp4"
            hi_srt = OUTPUT_DIR / "sample_short_9x16_hi.srt"
            hi_video = VideoProductionAgent().render_short_9x16(hi_script, hi_mp4, hi_srt)
            hi_qc = hi_video.get("qc", {})
            print(f"[HI] QC passed={hi_qc.get('passed')} | dur={hi_qc.get('duration_sec')}s | translate={hi_script.get('llm_engine')}", flush=True)
            if not args.skip_upload and hi_qc.get("passed") and hi_script.get("is_hindi_translation_ok"):
                hi_title = f"{smart_trim_title(result['selected_trend'], 62)} (Hindi Voice) #AI #Shorts"
                hi_desc = (
                    f"{result['selected_trend']} — Hinglish voiceover & subtitles edition by SignalZero.\n"
                    f"{affiliate_block}\n#AI #Tech #Cybersecurity #Hindi #Shorts #SignalZero"
                )
                hi_tags = ["AI", "Tech", "Cybersecurity", "Hindi", "Shorts", "SignalZero"]
                try:
                    up_hi = upload_video(hi_mp4, hi_title, hi_desc, hi_tags, privacy=privacy)
                    record_youtube_published(hi_video["asset_id"], "signalzero_hi", hi_title, hi_desc, hi_tags, up_hi["video_id"], up_hi["url"])
                    uploads.append({"lang": "HI", "status": "PUBLISHED", **up_hi})
                    print(f"[HI] PUBLISHED_CONFIRMED: {up_hi['url']} (id={up_hi['video_id']})", flush=True)
                except Exception as exc:
                    mark_youtube_retry(hi_video["asset_id"], str(exc))
                    print(f"[HI] UPLOAD_QUEUED_FOR_RETRY: {exc}", flush=True)

        if not args.skip_upload and en_qc.get("passed") and en_mp4.exists():
            # Optional Facebook Page Reels auto-cross-post (only runs when Meta OAuth is configured in .env)
            try:
                from publish_facebook import is_configured as fb_ready, publish_facebook_reel
                if fb_ready():
                    fb_res = publish_facebook_reel(en_mp4, en_desc)
                    print(f"[FB] PUBLISHED_CONFIRMED: {fb_res['url']}", flush=True)
            except Exception as fb_exc:
                print(f"[FB] CROSSPOST_SKIPPED (continuing safely): {fb_exc}", flush=True)

    print("=== [4/5] Pulling Live YouTube Analytics into SQLite ===", flush=True)
    try:
        analytics_res = fetch_and_store_analytics()
        print(f"ANALYTICS_SYNC: {json.dumps(analytics_res)}", flush=True)
    except Exception as exc:
        print(f"ANALYTICS_ERROR (continuing safely): {exc}", flush=True)

    try:
        from app.format_engine import prune_underperforming_formats
        prune_underperforming_formats(min_total_videos=15)
    except Exception:
        pass

    print("=== [5/5] Generating Daily Report & Refreshing Dashboard ===", flush=True)
    report = generate_report("daily")
    export_html(OUTPUT_DIR / "media_empire_dashboard.html")
    print("REPORT_OK:", report.get("report_date") if isinstance(report, dict) else "saved", flush=True)

    try:
        from app.notifier import notify_windows, record_run_status
        has_retry = any(u.get("status") == "RETRY_PENDING" for u in uploads)
        status_label = "RETRY_PENDING" if has_retry else str(result.get("status", "OK"))
        summary_msg = f"Format: {result.get('video_format')} | Trend: {str(result.get('selected_trend', ''))[:60]}"
        record_run_status(status_label, summary_msg, {"uploads": uploads, "archive_dir": result.get("archive_dir")})
        if has_retry:
            notify_windows("SignalZero: Upload Queued", "Hit a temporary YouTube limit; saved for auto-retry on the next run.")
    except Exception:
        pass


if __name__ == "__main__":
    main()
