"""End-to-end Trend-to-Publication orchestrator with dynamic assets, archiving, safety gates, and error recovery."""
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from .agents import (
    AICeoAgent,
    CreativeDirectorAgent,
    GrowthAnalystAgent,
    MemeGeneratorAgent,
    MonetisationManagerAgent,
    PublishingAgent,
    ResearchFactCheckAgent,
    ScriptwriterAgent,
    TrendIntelligenceAgent,
    VideoProductionAgent,
    ViralStrategistAgent,
)
from .budget import FinancialController
from .config import OUTPUT_DIR
from .database import init_db, log_agent


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower().strip()).strip("_")
    return slug[:44] or "video"


def run_autonomous_cycle(use_live_rss: bool = True, seed_candidates: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    init_db()
    fc = FinancialController()
    ceo = AICeoAgent(fc)
    trend_agent = TrendIntelligenceAgent(fc)
    research_agent = ResearchFactCheckAgent()
    strat_agent = ViralStrategistAgent()
    script_agent = ScriptwriterAgent()
    creative_agent = CreativeDirectorAgent()
    video_agent = VideoProductionAgent()
    meme_agent = MemeGeneratorAgent()
    pub_agent = PublishingAgent(fc)
    growth_agent = GrowthAnalystAgent()
    monet_agent = MonetisationManagerAgent()

    plan = ceo.allocate_cycle_plan()
    brand_slug = plan["primary_brand"]

    candidates: List[Dict[str, Any]] = []
    if use_live_rss:
        candidates.extend(trend_agent.discover_from_rss())
    if seed_candidates:
        candidates.extend(seed_candidates)

    if candidates:
        trend_agent.ingest_candidates(candidates, brand_slug=brand_slug)

    selected = trend_agent.select_top_safe_trend(brand_slug=brand_slug)
    if not selected:
        log_agent("PIPELINE", "run_autonomous_cycle", "SKIPPED", {"reason": "No safe un-scripted trends available"})
        return {"status": "SKIPPED", "reason": "No safe trends available"}

    research = research_agent.verify_trend(selected)
    strategy = strat_agent.choose_strategy(selected)
    script = script_agent.write_script(selected, research, strategy, brand_slug=brand_slug)

    # Unique per-video archive folder so older videos are never overwritten
    script_id = script.get("id", 0)
    archive_dir = OUTPUT_DIR / "videos" / f"{script_id:04d}_{_slugify(selected['title'])}"
    archive_dir.mkdir(parents=True, exist_ok=True)

    mp4_path = archive_dir / "short_9x16.mp4"
    srt_path = archive_dir / "short_9x16.srt"
    thumb_path = archive_dir / "thumbnail_16x9.png"
    meme_path = archive_dir / "meme_1x1.png"

    video_res = video_agent.render_short_9x16(script, mp4_path, srt_path)

    # Dynamic per-trend thumbnail & graphic (zero hardcoded copy)
    sections = script.get("sections", [])
    hook_hl = (sections[0].get("headline") if sections else None) or selected["title"][:44]
    hook_sub = (sections[0].get("visual_text") or sections[0].get("text") if sections else selected.get("summary", ""))[:110]
    bp = strategy.get("format_blueprint") if isinstance(strategy.get("format_blueprint"), dict) else {}
    accent = bp.get("primary_color")

    thumb_res = creative_agent.generate_thumbnail(
        brand_slug,
        headline=hook_hl,
        subline=hook_sub,
        out_path=thumb_path,
    )
    takeaway_txt = (sections[-2].get("visual_text") or sections[-2].get("text") if len(sections) >= 2 else selected.get("summary", ""))[:110]
    meme_res = meme_agent.create_original_meme(
        brand_slug,
        top_text=selected["title"][:68],
        bottom_text=f"Source: {selected.get('source_name', 'Verified report')} • Follow for daily signal.",
        out_path=meme_path,
        left_title="THE HEADLINE",
        left_body=hook_sub[:140] or "Most people stop after reading the alert.",
        right_title="WHAT TO DO",
        right_body=takeaway_txt[:140] or "Check the source, verify the facts, and stay ahead.",
        primary_color=accent,
    )

    # Keep convenience latest copies at output/sample_*
    for src, dst in (
        (mp4_path, OUTPUT_DIR / "sample_short_9x16.mp4"),
        (srt_path, OUTPUT_DIR / "sample_short_9x16.srt"),
        (thumb_path, OUTPUT_DIR / "sample_thumbnail_16x9.png"),
        (meme_path, OUTPUT_DIR / "sample_original_meme_1x1.png"),
    ):
        try:
            if src.exists():
                shutil.copy2(src, dst)
        except Exception:
            pass

    # Stage for YouTube Shorts, Instagram Reels, Facebook Reels (NEVER fakes published status)
    staged_posts = []
    for plat in ("youtube_shorts", "instagram_reels", "facebook_reels"):
        variant = script["platform_variants"].get(plat, {})
        title = variant.get("title", selected["title"][:80])
        caption = variant.get("caption", script["full_text"][:200])
        post = pub_agent.stage_post(brand_slug, video_res["asset_id"], plat, title, caption, ["#AI", "#Tech", "#Cybersecurity"])
        staged_posts.append(post)

    growth_agent.record_not_connected_baseline(brand_slug)
    elig = monet_agent.evaluate_eligibility()
    fin = fc.get_summary()

    result = {
        "status": "OK",
        "brand": brand_slug,
        "selected_trend": selected["title"],
        "trend_score": selected["total_score"],
        "video_format": strategy.get("video_format"),
        "format_reasoning": strategy.get("format_reasoning"),
        "archive_dir": str(archive_dir),
        "video": video_res,
        "thumbnail": thumb_res,
        "meme": meme_res,
        "staged_posts_count": len(staged_posts),
        "publishing_state": staged_posts[0]["status"] if staged_posts else "NONE",
        "monetisation": elig,
        "financials": fin,
    }
    log_agent("PIPELINE", "run_autonomous_cycle", "OK", {
        "brand": brand_slug,
        "trend": selected["title"],
        "video_format": strategy.get("video_format"),
        "archive_dir": str(archive_dir),
        "video_qc": video_res["qc"]["passed"],
    })
    return result
