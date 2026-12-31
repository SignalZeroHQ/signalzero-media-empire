"""Official Meta Graph API Facebook Page Reels publisher (INR 0.00, zero password storage).

Requires in `.env` (only when you decide to connect a Facebook Page):
- META_FB_PAGE_ID=<your Facebook Page ID>
- META_PAGE_ACCESS_TOKEN=<long-lived Page Access Token with pages_manage_posts & pages_read_engagement>

Uses the official local-file binary upload flow (`video_reels` start -> upload -> finish),
so no external video hosting is required. Until credentials are configured, posts stay
honestly STAGED_AWAITING_OAUTH.
"""
import argparse
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from app.database import get_conn, init_db, utc_now
from publish_youtube import load_dotenv

GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v22.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"


def is_configured() -> bool:
    return bool(os.getenv("META_FB_PAGE_ID", "").strip() and os.getenv("META_PAGE_ACCESS_TOKEN", "").strip())


def publish_facebook_reel(mp4_path: Path, description: str) -> dict:
    page_id = os.getenv("META_FB_PAGE_ID", "").strip()
    token = os.getenv("META_PAGE_ACCESS_TOKEN", "").strip()
    if not page_id or not token:
        raise RuntimeError("Missing META_FB_PAGE_ID or META_PAGE_ACCESS_TOKEN in .env (keeping STAGED_AWAITING_OAUTH).")
    if not mp4_path.exists():
        raise FileNotFoundError(f"MP4 not found: {mp4_path}")

    # Step 1: Initialize upload session
    start_resp = requests.post(
        f"{GRAPH_BASE}/{page_id}/video_reels",
        data={"upload_phase": "start", "access_token": token},
        timeout=30,
    )
    if start_resp.status_code not in (200, 201):
        raise RuntimeError(f"FB Reel start failed ({start_resp.status_code}): {start_resp.text[:300]}")
    start_data = start_resp.json()
    video_id = start_data.get("video_id")
    upload_url = start_data.get("upload_url")
    if not video_id or not upload_url:
        raise RuntimeError(f"FB Reel start missing video_id/upload_url: {start_data}")

    # Step 2: Upload local MP4 bytes directly
    file_size = mp4_path.stat().st_size
    with mp4_path.open("rb") as fh:
        up_resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {token}",
                "offset": "0",
                "file_size": str(file_size),
            },
            data=fh.read(),
            timeout=120,
        )
    if up_resp.status_code not in (200, 201):
        raise RuntimeError(f"FB Reel binary upload failed ({up_resp.status_code}): {up_resp.text[:300]}")

    # Step 3: Publish Reel
    fin_resp = requests.post(
        f"{GRAPH_BASE}/{page_id}/video_reels",
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": description[:2200],
            "access_token": token,
        },
        timeout=30,
    )
    if fin_resp.status_code not in (200, 201):
        raise RuntimeError(f"FB Reel finish failed ({fin_resp.status_code}): {fin_resp.text[:300]}")
    return {"video_id": video_id, "url": f"https://www.facebook.com/reel/{video_id}/"}


def mark_published(queue_id: int, video_id: str, url: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE publishing_queue SET status='PUBLISHED', platform_media_id=?, published_url=?, updated_at=? WHERE id=?",
            (video_id, url, utc_now(), queue_id),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish a Facebook Page Reel via official Meta Graph API.")
    parser.add_argument("--file", help="Path to local 9:16 MP4")
    parser.add_argument("--description", default="", help="Reel description")
    parser.add_argument("--queue-id", type=int, default=None, help="Optional publishing_queue row ID to mark PUBLISHED")
    parser.add_argument("--check", action="store_true", help="Check whether Facebook OAuth env vars are configured")
    args = parser.parse_args()

    init_db()
    load_dotenv(ROOT / ".env")

    if args.check or not args.file:
        status = "CONFIGURED" if is_configured() else "STAGED_AWAITING_OAUTH"
        print(f"FACEBOOK_STATUS: {status}")
        if not is_configured():
            print("Add META_FB_PAGE_ID and META_PAGE_ACCESS_TOKEN to .env to enable Facebook Reels publishing.")
        return

    res = publish_facebook_reel(Path(args.file), args.description)
    if args.queue_id and res.get("video_id"):
        mark_published(args.queue_id, str(res["video_id"]), res["url"])
    print(f"FACEBOOK_PUBLISHED: {res}")


if __name__ == "__main__":
    main()
