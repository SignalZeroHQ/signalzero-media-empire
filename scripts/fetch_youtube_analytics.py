"""Fetches REAL live YouTube channel and video statistics via official YouTube Data API v3
and records them in SQLite analytics_snapshots with data_source='LIVE_API'.
Costs only ~2-3 free quota units per run (out of 10,000/day). INR 0.00.
"""
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "media_empire.db"


def load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def get_access_token() -> str:
    cid = os.getenv("YOUTUBE_CLIENT_ID", "")
    csec = os.getenv("YOUTUBE_CLIENT_SECRET", "")
    rtok = os.getenv("YOUTUBE_OAUTH_REFRESH_TOKEN", "")
    if not (cid and csec and rtok):
        raise RuntimeError("Missing YouTube OAuth credentials in .env.")
    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": cid,
            "client_secret": csec,
            "refresh_token": rtok,
            "grant_type": "refresh_token",
        },
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def fetch_and_store_analytics() -> dict:
    load_dotenv(ROOT / ".env")
    if not DB_PATH.exists():
        return {"status": "SKIPPED", "reason": "Database not found"}

    token = get_access_token()
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Channel-level stats (subscribers, total views, video count)
    ch_resp = requests.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "snippet,statistics", "mine": "true"},
        headers=headers,
        timeout=20,
    )
    ch_resp.raise_for_status()
    ch_items = ch_resp.json().get("items", [])
    channel_title = ch_items[0]["snippet"]["title"] if ch_items else "Unknown"
    ch_stats = ch_items[0].get("statistics", {}) if ch_items else {}
    subs = int(ch_stats.get("subscriberCount", 0))
    total_views = int(ch_stats.get("viewCount", 0))

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    updated_videos = []

    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT id, brand_slug, platform_media_id FROM publishing_queue "
            "WHERE platform LIKE 'youtube%' AND status='PUBLISHED' AND platform_media_id IS NOT NULL"
        ).fetchall()

        # Deduplicate video IDs (some test runs may share the same asset/id)
        vid_map = {}
        for r in rows:
            vid_map[r["platform_media_id"]] = (r["id"], r["brand_slug"])

        vid_ids = list(vid_map.keys())
        if vid_ids:
            v_resp = requests.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "statistics", "id": ",".join(vid_ids[:50])},
                headers=headers,
                timeout=20,
            )
            v_resp.raise_for_status()
            for item in v_resp.json().get("items", []):
                vid_id = item["id"]
                stats = item.get("statistics", {})
                views = int(stats.get("viewCount", 0))
                likes = int(stats.get("likeCount", 0))
                comments = int(stats.get("commentCount", 0))
                post_id, brand_slug = vid_map[vid_id]
                conn.execute(
                    """
                    INSERT INTO analytics_snapshots
                    (post_id, platform, brand_slug, window_label, views, reach, impressions,
                     watch_time_min, retention_pct, shares, saves, comments, followers_gained, ctr_pct, data_source, recorded_at)
                    VALUES (?, 'youtube_shorts', ?, '24h', ?, ?, 0, 0.0, 0.0, 0, ?, ?, ?, 0.0, 'LIVE_API', ?)
                    """,
                    (post_id, brand_slug, views, views, likes, comments, subs, now),
                )
                updated_videos.append({"video_id": vid_id, "views": views, "likes": likes, "comments": comments})

        conn.commit()
    finally:
        conn.close()

    return {
        "status": "OK",
        "channel": channel_title,
        "subscribers": subs,
        "total_channel_views": total_views,
        "videos_synced": len(updated_videos),
        "videos": updated_videos,
    }


def main() -> None:
    try:
        res = fetch_and_store_analytics()
        print(f"ANALYTICS_SYNC: {res}")
    except Exception as exc:
        print(f"ANALYTICS_ERROR: {exc}")


if __name__ == "__main__":
    main()
