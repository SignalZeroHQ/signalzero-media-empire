"""Builds and publicly uploads 1 weekly 16:9 long-form Tech & AI Roundup (INR 0.00)."""
import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from app.agents import CreativeDirectorAgent
from app.config import OUTPUT_DIR
from app.database import init_db
from app.notifier import notify_windows, record_run_status
from build_weekly_roundup import build_roundup
from publish_youtube import load_dotenv, set_thumbnail, upload_video
from run_cycle import build_affiliate_block


def main() -> None:
    parser = argparse.ArgumentParser(description="Build & upload weekly 16:9 roundup video.")
    parser.add_argument("--clips", type=int, default=7, help="Number of recent Shorts to stitch (default 7)")
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default=None)
    parser.add_argument("--skip-upload", action="store_true", help="Build roundup MP4 only")
    args = parser.parse_args()

    init_db()
    load_dotenv(ROOT / ".env")
    privacy = args.privacy or os.getenv("AUTO_UPLOAD_PRIVACY", "public")

    out_mp4 = build_roundup(max_clips=max(3, min(14, args.clips)))
    thumb_path = OUTPUT_DIR / "weekly_roundup_thumb_16x9.png"
    week_label = datetime.now(timezone.utc).strftime("%b %d, %Y")
    CreativeDirectorAgent().generate_thumbnail(
        "signalzero",
        headline="THIS WEEK IN AI & TECH",
        subline=f"Top {args.clips} briefings • Cybersecurity, Local AI & Industry Shifts ({week_label})",
        out_path=thumb_path,
    )

    if args.skip_upload:
        print(f"WEEKLY_LONGFORM_BUILT_ONLY: {out_mp4}", flush=True)
        return

    title = f"This Week in AI & Cybersecurity ({week_label}) | SignalZero Roundup"
    affiliate_block = build_affiliate_block()
    desc = (
        f"Weekly AI, Tech, and Cybersecurity roundup covering the top {args.clips} stories from SignalZero ({week_label}).\n\n"
        f"Subscribe for daily Shorts and one deep weekly roundup.\n"
        f"{affiliate_block}\n"
        f"#AI #TechNews #Cybersecurity #WeeklyRoundup #SignalZero"
    )
    tags = ["AI", "Tech News", "Cybersecurity", "Weekly Roundup", "Technology", "SignalZero"]

    try:
        up = upload_video(out_mp4, title, desc, tags, privacy=privacy)
        if thumb_path.exists():
            set_thumbnail(up["video_id"], thumb_path)
        record_run_status("OK", f"Weekly long-form published: {up['url']}", {"type": "weekly_roundup", **up})
        print(f"WEEKLY_LONGFORM_PUBLISHED: {up['url']} (privacy={privacy})", flush=True)
    except Exception as exc:
        record_run_status("ERROR", f"Weekly long-form upload failed: {str(exc)[:140]}", {"type": "weekly_roundup"})
        notify_windows("SignalZero: Weekly Roundup Failed", str(exc)[:160])
        raise


if __name__ == "__main__":
    main()
