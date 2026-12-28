"""Safe read-only check that exchanges your YOUTUBE_OAUTH_REFRESH_TOKEN
and reads your connected YouTube channel title (costs 1 quota unit, INR 0.00).
Never prints client secrets or tokens.
"""
import os
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def main() -> None:
    load_dotenv(ROOT / ".env")
    cid = os.getenv("YOUTUBE_CLIENT_ID", "")
    csec = os.getenv("YOUTUBE_CLIENT_SECRET", "")
    rtok = os.getenv("YOUTUBE_OAUTH_REFRESH_TOKEN", "")
    if not (cid and csec and rtok):
        print("MISSING_KEYS: Check .env for YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_OAUTH_REFRESH_TOKEN.")
        return

    tok_resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": cid,
            "client_secret": csec,
            "refresh_token": rtok,
            "grant_type": "refresh_token",
        },
        timeout=15,
    )
    if tok_resp.status_code != 200:
        print(f"TOKEN_EXCHANGE_FAILED ({tok_resp.status_code}): {tok_resp.text[:300]}")
        return

    access_token = tok_resp.json().get("access_token", "")
    ch_resp = requests.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "snippet,statistics", "mine": "true"},
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=15,
    )
    if ch_resp.status_code != 200:
        print(f"YOUTUBE_API_FAILED ({ch_resp.status_code}): {ch_resp.text[:300]}")
        return

    items = ch_resp.json().get("items", [])
    if not items:
        print("OAUTH_OK_NO_CHANNEL: Token is valid, but this Google account has no YouTube channel created yet.")
        return

    ch = items[0]
    title = ch["snippet"]["title"]
    subs = ch.get("statistics", {}).get("subscriberCount", "0")
    vids = ch.get("statistics", {}).get("videoCount", "0")
    print(f"LIVE_VERIFIED: Connected to YouTube channel '{title}' | subscribers={subs} | videos={vids}")


if __name__ == "__main__":
    main()
