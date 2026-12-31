"""Official Meta Graph API Instagram Reels publisher (INR 0.00, zero password storage).

Requires in `.env` (only when you decide to connect an Instagram Business/Creator account):
- META_IG_USER_ID=<your Instagram professional account ID>
- META_PAGE_ACCESS_TOKEN=<long-lived Meta Graph API token with instagram_content_publish>
- PUBLIC_MEDIA_BASE_URL=<public HTTPS base URL serving the MP4, or pass --video-url>

Note: Instagram Graph API requires a publicly reachable HTTPS video URL to create a Reels
container. Until these credentials are configured, posts stay honestly STAGED_AWAITING_OAUTH.
"""
import argparse
import os
import sys
import time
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
    return bool(os.getenv("META_IG_USER_ID", "").strip() and os.getenv("META_PAGE_ACCESS_TOKEN", "").strip())


def publish_reel(video_url: str, caption: str, share_to_feed: bool = True, poll_timeout: int = 180) -> dict:
    ig_user_id = os.getenv("META_IG_USER_ID", "").strip()
    token = os.getenv("META_PAGE_ACCESS_TOKEN", "").strip()
    if not ig_user_id or not token:
        raise RuntimeError("Missing META_IG_USER_ID or META_PAGE_ACCESS_TOKEN in .env (keeping STAGED_AWAITING_OAUTH).")
    if not video_url.startswith("https://"):
        raise ValueError("Instagram Graph API requires a public https:// video URL.")

    # Step 1: Create Reels media container
    c_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption[:2200],
            "share_to_feed": "true" if share_to_feed else "false",
            "access_token": token,
        },
        timeout=30,
    )
    if c_resp.status_code not in (200, 201):
        raise RuntimeError(f"IG container create failed ({c_resp.status_code}): {c_resp.text[:300]}")
    creation_id = c_resp.json().get("id")
    if not creation_id:
        raise RuntimeError(f"IG container response missing id: {c_resp.text[:300]}")

    # Step 2: Poll until container status is FINISHED
    deadline = time.time() + poll_timeout
    while time.time() < deadline:
        s_resp = requests.get(
            f"{GRAPH_BASE}/{creation_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=20,
        )
        data = s_resp.json() if s_resp.ok else {}
        code = data.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"IG container processing failed: {data}")
        time.sleep(5)
    else:
        raise TimeoutError(f"IG container {creation_id} did not finish within {poll_timeout}s.")

    # Step 3: Publish container
    p_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": creation_id, "access_token": token},
        timeout=30,
    )
    if p_resp.status_code not in (200, 201):
        raise RuntimeError(f"IG publish failed ({p_resp.status_code}): {p_resp.text[:300]}")
    media_id = p_resp.json().get("id")
    return {"media_id": media_id, "url": f"https://www.instagram.com/reel/{media_id}/" if media_id else None}


def mark_published(queue_id: int, media_id: str, url: str | None) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE publishing_queue SET status='PUBLISHED', platform_media_id=?, published_url=?, updated_at=? WHERE id=?",
            (media_id, url, utc_now(), queue_id),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish an Instagram Reel via official Meta Graph API.")
    parser.add_argument("--video-url", help="Public HTTPS URL of the 9:16 MP4")
    parser.add_argument("--caption", default="", help="Reel caption")
    parser.add_argument("--queue-id", type=int, default=None, help="Optional publishing_queue row ID to mark PUBLISHED")
    parser.add_argument("--check", action="store_true", help="Check whether Instagram OAuth env vars are configured")
    args = parser.parse_args()

    init_db()
    load_dotenv(ROOT / ".env")

    if args.check or not args.video_url:
        status = "CONFIGURED" if is_configured() else "STAGED_AWAITING_OAUTH"
        print(f"INSTAGRAM_STATUS: {status}")
        if not is_configured():
            print("Add META_IG_USER_ID and META_PAGE_ACCESS_TOKEN to .env to enable Instagram Reels publishing.")
        return

    res = publish_reel(args.video_url, args.caption)
    if args.queue_id and res.get("media_id"):
        mark_published(args.queue_id, str(res["media_id"]), res.get("url"))
    print(f"INSTAGRAM_PUBLISHED: {res}")


if __name__ == "__main__":
    main()
