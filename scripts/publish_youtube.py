"""Official YouTube Data API v3 resumable video uploader (zero passwords, OAuth refresh token).
Uploads a QC-passed video from publishing_queue (or a specified MP4 path)
and updates SQLite with the REAL returned YouTube video ID and URL.
Defaults to --privacy unlisted so you can review your very first video before going public.
"""
import argparse
import os
import sqlite3
import sys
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
        raise RuntimeError("Missing YouTube OAuth credentials in .env. Run scripts/get_youtube_token.py first.")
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


def upload_video(video_path: Path, title: str, description: str, tags: list[str], privacy: str = "unlisted") -> dict:
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    token = get_access_token()
    metadata = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": tags[:15],
            "categoryId": "28",  # Science & Technology
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    init_resp = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos",
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(video_path.stat().st_size),
        },
        json=metadata,
        timeout=30,
    )
    if init_resp.status_code not in (200, 201):
        raise RuntimeError(f"Upload init failed ({init_resp.status_code}): {init_resp.text[:400]}")

    upload_url = init_resp.headers.get("Location")
    if not upload_url:
        raise RuntimeError("No resumable upload Location header returned by YouTube.")

    with video_path.open("rb") as fh:
        put_resp = requests.put(
            upload_url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "video/mp4",
            },
            data=fh,
            timeout=180,
        )
    if put_resp.status_code not in (200, 201):
        raise RuntimeError(f"Video binary upload failed ({put_resp.status_code}): {put_resp.text[:400]}")

    data = put_resp.json()
    vid_id = data.get("id")
    if not vid_id:
        raise RuntimeError(f"Unexpected YouTube response (no id): {data}")
    return {"video_id": vid_id, "url": f"https://www.youtube.com/watch?v={vid_id}", "privacy": privacy}


def set_thumbnail(video_id: str, thumb_path: Path) -> bool:
    """Attaches a custom PNG/JPG thumbnail to an uploaded YouTube video via Data API v3."""
    if not thumb_path or not thumb_path.exists():
        return False
    token = get_access_token()
    mime = "image/png" if thumb_path.suffix.lower() == ".png" else "image/jpeg"
    with thumb_path.open("rb") as fh:
        resp = requests.post(
            "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
            params={"videoId": video_id},
            headers={"Authorization": f"Bearer {token}", "Content-Type": mime},
            data=fh.read(),
            timeout=30,
        )
    if resp.status_code in (200, 201):
        return True
    print(f"[THUMBNAIL_SKIP] Custom thumbnail not applied ({resp.status_code}): {resp.text[:160]}", flush=True)
    return False


def mark_published(video_path: Path, vid_id: str, url: str) -> None:
    if not DB_PATH.exists():
        return
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn = sqlite3.connect(str(DB_PATH))
    try:
        row = conn.execute(
            "SELECT id FROM media_assets WHERE file_path LIKE ? ORDER BY id DESC LIMIT 1",
            (f"%{video_path.name}",),
        ).fetchone()
        if row:
            conn.execute(
                "UPDATE publishing_queue SET status='PUBLISHED', platform_media_id=?, published_url=?, updated_at=? "
                "WHERE asset_id=? AND platform='youtube_shorts'",
                (vid_id, url, now, row[0]),
            )
            conn.commit()
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload a rendered Short/video to YouTube via official Data API v3.")
    parser.add_argument("--file", default=str(ROOT / "output" / "sample_short_9x16.mp4"), help="Path to MP4 file")
    parser.add_argument("--title", default="2027 YouTube YPP Rules vs ₹0 Open-Source AI Stack #AI #Tech #Shorts", help="Video title")
    parser.add_argument(
        "--description",
        default=(
            "Data-backed breakdown of YouTube's Feb 1, 2027 YPP updates vs a ₹0 open-source AI media stack.\n\n"
            "Source: YouTube Official Blog (Aug 2026).\n"
                        "Educational content only.\n\n#AI #Tech #Cybersecurity #Shorts #ZeroBudget"
        ),
        help="Video description",
    )
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="unlisted", help="Visibility status")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    mp4 = Path(args.file)
    tags = ["AI", "Tech", "Cybersecurity", "YouTube Shorts", "Zero Budget", "Open Source", "SignalZero"]

    print(f"Uploading {mp4.name} as '{args.privacy}' via YouTube Data API v3...")
    res = upload_video(mp4, args.title, args.description, tags, privacy=args.privacy)
    mark_published(mp4, res["video_id"], res["url"])
    print(f"PUBLISHED_CONFIRMED: {res['url']} (id={res['video_id']}, privacy={res['privacy']})")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"UPLOAD_ERROR: {exc}")
        sys.exit(1)
