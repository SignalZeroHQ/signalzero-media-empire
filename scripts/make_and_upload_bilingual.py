"""Generates QC-passed 9:16 Shorts in BOTH English (signalzero) and Hindi (signalzero_hi),
then uploads both to YouTube via official Data API v3 (defaults to --privacy unlisted for review).
Updates SQLite media_assets and publishing_queue with REAL returned video IDs and URLs.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from app.agents import VideoProductionAgent
from app.config import OUTPUT_DIR
from app.database import get_conn, init_db, utc_now
from publish_youtube import load_dotenv, upload_video


def build_en_script() -> dict:
    # visual_text = crisp on-screen takeaway | text = natural human spoken commentary
    sections = [
        {"part": "hook", "start": 0.0, "end": 4.2, "headline": "AI VOICE SCAM ALERT", "visual_text": "3 seconds of audio = cloned voice", "text": "Think about this — just three seconds of your voice online is enough for someone to clone you and fake an emergency call."},
        {"part": "context", "start": 4.2, "end": 8.4, "headline": "HOW THE SCAM WORKS", "visual_text": "Social clip → Urgent UPI call", "text": "They grab a quick voice note from social media, call your parents, and sound panicked enough to trigger an instant UPI transfer."},
        {"part": "main", "start": 8.4, "end": 12.8, "headline": "RED FLAG #1: URGENCY", "visual_text": "Never rush under panic", "text": "Here's the first dead giveaway: they push you to pay right now and beg you not to hang up or check with anyone else."},
        {"part": "twist", "start": 12.8, "end": 17.0, "headline": "RED FLAG #2: UNKNOWN UPI", "visual_text": "Always inspect the receiver ID", "text": "And look closely at where the money's going — it's almost always a stranger's UPI ID or a brand-new number you've never seen."},
        {"part": "takeaway", "start": 17.0, "end": 21.4, "headline": "3-SECOND SAFETY RULE", "visual_text": "Hang up. Call back directly.", "text": "So don't argue on the call. Just hang up, dial your relative on their saved number, and you'll know the truth in seconds."},
        {"part": "conclusion", "start": 21.4, "end": 25.4, "headline": "SIGNALZERO", "visual_text": "Pick a family code word today", "text": "Set one simple family code word tonight. Hit follow on SignalZero if you want clear, no-fluff AI and cyber safety tips."},
    ]
    return {
        "id": None,
        "brand_slug": "signalzero",
        "sections": sections,
        "full_text": " ".join(s["text"] for s in sections),
        "title": "AI Voice & UPI Scam Alert: 3 Red Flags to Know #Cybersecurity #AI #Shorts",
        "description": (
            "Educational cybersecurity awareness: how AI voice cloning scams target urgent UPI transfers "
            "and 3 simple steps to protect your family.\n\n"
            "#Cybersecurity #AI #UPISafety #TechTips #Shorts #SignalZero"
        ),
        "tags": ["AI Scam", "Cybersecurity", "UPI Safety", "Deepfake Voice", "Tech Tips", "Shorts", "SignalZero"],
    }


def build_hi_script() -> dict:
    # English title, description, headlines & visual cards; natural casual HINGLISH voiceover & SRT subtitles.
    sections = [
        {"part": "hook", "start": 0.0, "end": 4.2, "headline": "AI VOICE SCAM ALERT", "visual_text": "3 seconds of audio = cloned voice", "text": "यार ज़रा सोचो — तुम्हारी आवाज़ का सिर्फ 3 सेकंड का क्लिप किसी को भी फेक इमरजेंसी कॉल बनाने के लिए काफी है!"},
        {"part": "context", "start": 4.2, "end": 8.4, "headline": "HOW THE SCAM WORKS", "visual_text": "Social clip → Urgent UPI call", "text": "स्कैमर्स सोशल मीडिया से वॉइस नोट उठाते हैं, फैमिली को कॉल करते हैं, और अर्जेंट UPI ट्रांसफर मांगने लगते हैं।"},
        {"part": "main", "start": 8.4, "end": 12.8, "headline": "RED FLAG #1: URGENCY", "visual_text": "Never rush under panic", "text": "पहला रेड फ्लैग ये है कि वो तुमपे अभी पैसे भेजने का प्रेशर डालते हैं और किसी और से चेक करने से मना करते हैं।"},
        {"part": "twist", "start": 12.8, "end": 17.0, "headline": "RED FLAG #2: UNKNOWN UPI", "visual_text": "Always inspect the receiver ID", "text": "और दूसरा, ध्यान से देखो पैसा जा कहाँ रहा है — अपने रिलेटिव की बजाय किसी एकदम अनजान UPI आईडी या नए नंबर पे।"},
        {"part": "takeaway", "start": 17.0, "end": 21.4, "headline": "3-SECOND SAFETY RULE", "visual_text": "Hang up. Call back directly.", "text": "तो कॉल पे बहस मत करो। बस फोन कट करो और उनके सेव किए गए नंबर पे वापस कॉल लगाओ — सच तुरंत पता चल जाएगा!"},
        {"part": "conclusion", "start": 21.4, "end": 25.4, "headline": "SIGNALZERO", "visual_text": "Pick a family code word today", "text": "आज ही घर पे एक सिंपल सा कोड वर्ड फिक्स कर लो। और ऐसे ही सिंपल AI सेफ्टी टिप्स के लिए SignalZero को फॉलो करो!"},
    ]
    return {
        "id": None,
        "brand_slug": "signalzero_hi",
        "sections": sections,
        "full_text": " ".join(s["text"] for s in sections),
        "title": "AI Voice & UPI Scam Alert (Hinglish Voice) — 3 Red Flags #Cybersecurity #AI #Shorts",
        "description": (
            "Educational cybersecurity awareness with casual Hinglish narration & subtitles: how AI voice cloning scams "
            "target urgent UPI transfers and 3 simple steps to protect your family.\n\n"
            "#Cybersecurity #AI #UPISafety #Hinglish #TechTips #Shorts #SignalZero"
        ),
        "tags": ["AI Scam", "Cybersecurity", "UPI Safety", "Hinglish Tech", "Deepfake Voice", "Shorts", "SignalZero"],
    }


def record_published(asset_id: int, brand_slug: str, title: str, caption: str, tags: list[str], vid_id: str, url: str) -> None:
    now = utc_now()
    key = f"{brand_slug}|{asset_id}|youtube_shorts|{vid_id}"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO publishing_queue
            (idempotency_key, brand_slug, asset_id, platform, title, caption, hashtags_json,
             scheduled_for, status, platform_media_id, published_url, retry_count, created_at, updated_at)
            VALUES (?, ?, ?, 'youtube_shorts', ?, ?, ?, ?, 'PUBLISHED', ?, ?, 0, ?, ?)
            """,
            (key, brand_slug, asset_id, title, caption, json.dumps(tags), now, vid_id, url, now, now),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Render and upload both English and Hindi Shorts to YouTube.")
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="unlisted")
    parser.add_argument("--skip-upload", action="store_true")
    args = parser.parse_args()

    init_db()
    if not args.skip_upload:
        load_dotenv(ROOT / ".env")
    video_agent = VideoProductionAgent()

    jobs = [
        ("EN", build_en_script(), OUTPUT_DIR / "signalzero_en_short.mp4", OUTPUT_DIR / "signalzero_en_short.srt"),
        ("HI", build_hi_script(), OUTPUT_DIR / "signalzero_hi_short.mp4", OUTPUT_DIR / "signalzero_hi_short.srt"),
    ]

    summary = []
    for label, script, mp4_path, srt_path in jobs:
        print(f"\n=== [{label}] Rendering {mp4_path.name} ({script['brand_slug']}) ===")
        render_res = video_agent.render_short_9x16(script, mp4_path, srt_path)
        qc = render_res["qc"]
        print(f"[{label}] QC passed={qc['passed']} | res={qc.get('resolution')} | dur={qc.get('duration_sec')}s | tts={qc.get('tts_engine')}")
        if not qc["passed"]:
            summary.append({"lang": label, "status": "QC_FAILED", "qc": qc})
            continue

        if args.skip_upload:
            summary.append({"lang": label, "status": "RENDERED_ONLY", "file": str(mp4_path), "qc": qc})
            continue

        print(f"[{label}] Uploading to YouTube as '{args.privacy}'...")
        up = upload_video(mp4_path, script["title"], script["description"], script["tags"], privacy=args.privacy)
        record_published(
            render_res["asset_id"],
            script["brand_slug"],
            script["title"],
            script["description"],
            script["tags"],
            up["video_id"],
            up["url"],
        )
        print(f"[{label}] PUBLISHED_CONFIRMED: {up['url']} (id={up['video_id']}, privacy={up['privacy']})")
        summary.append({"lang": label, "status": "PUBLISHED", "url": up["url"], "video_id": up["video_id"], "privacy": up["privacy"], "tts_engine": qc.get("tts_engine")})

    print("\n=== SUMMARY ===")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
