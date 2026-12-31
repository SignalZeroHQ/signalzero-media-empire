"""Autonomous Video Format Research & Suitability Engine (INR 0.00, self-expanding).

Maintains a persistent, growing library of creative Shorts format blueprints in
`data/format_library.json`. On every cycle:
1. Optionally researches and invents a NEW creative variety suited to emerging trends
   using free local Ollama (or free-tier GEMINI_API_KEY when present).
2. Thinks through the topic, tone, audience angle, and recent format history to pick
   the single BEST variety for that specific video (avoiding repetitive back-to-back formats).
3. Feeds the chosen declarative blueprint (layout engine, palette, badge, camera moves,
   and transitions) directly into VideoProductionAgent.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import DATA_DIR
from .database import log_agent

LIBRARY_PATH = DATA_DIR / "format_library.json"

VALID_LAYOUT_ENGINES = (
    "cinematic_story",
    "split_myth_fact",
    "kinetic_news_flash",
    "chat_dialogue",
    "editorial_minimal",
)

VALID_TRANSITIONS = (
    "fade",
    "fadeblack",
    "dissolve",
    "slideleft",
    "slideright",
    "slideup",
    "smoothleft",
    "smoothright",
    "smoothup",
    "wipeleft",
    "wipeup",
    "horzopen",
)

VALID_CAMERAS = (
    "push_in",
    "pan_lr",
    "pull_out",
    "pan_rl",
    "drift_up",
)

SEED_FORMATS: List[Dict[str, Any]] = [
    {
        "id": "cinematic_story",
        "name": "Cinematic Story",
        "layout_engine": "cinematic_story",
        "description": "Full-bleed real photo with dark gradient scrim, floating typography, no box card, alternating peeking mascot.",
        "best_for": ["story", "breakthrough", "launch", "history", "ai", "technology", "deep dive", "documentary"],
        "bg_color": "#0B1020",
        "primary_color": "#00E5FF",
        "secondary_color": "#7C4DFF",
        "badge_label": "TECH STORY",
        "camera_pack": ["push_in", "pan_lr", "pull_out", "pan_rl", "drift_up"],
        "transition_pack": ["fade", "smoothleft", "fade", "smoothright"],
        "use_count": 0,
        "last_used_at": None,
        "origin": "seed",
    },
    {
        "id": "split_myth_fact",
        "name": "Split Myth vs Fact",
        "layout_engine": "split_myth_fact",
        "description": "Two-tone vertical split with sharp angled divider contrasting red catch vs emerald reality.",
        "best_for": ["myth", "fact", "vs", "compare", "mistake", "truth", "debunk", "wrong", "limit", "cost"],
        "bg_color": "#0C111D",
        "primary_color": "#10B981",
        "secondary_color": "#FB7185",
        "badge_label": "MYTH VS FACT",
        "camera_pack": ["pan_lr", "push_in", "pan_rl", "pull_out", "drift_up"],
        "transition_pack": ["horzopen", "slideleft", "wipeleft", "fade"],
        "use_count": 0,
        "last_used_at": None,
        "origin": "seed",
    },
    {
        "id": "kinetic_news_flash",
        "name": "Kinetic News Flash",
        "layout_engine": "kinetic_news_flash",
        "description": "Urgent broadcast top ribbon, left vertical accent bar framing headline + sentence, crisp ticker strip.",
        "best_for": ["breach", "alert", "scam", "security", "hack", "fraud", "breaking", "cyber", "leak", "warning"],
        "bg_color": "#140A18",
        "primary_color": "#FF4D6D",
        "secondary_color": "#7C4DFF",
        "badge_label": "CYBER ALERT",
        "camera_pack": ["push_in", "drift_up", "pull_out", "pan_lr", "push_in"],
        "transition_pack": ["fadeblack", "wipeup", "slideleft", "fade"],
        "use_count": 0,
        "last_used_at": None,
        "origin": "seed",
    },
    {
        "id": "chat_dialogue",
        "name": "Chat Thread Dialogue",
        "layout_engine": "chat_dialogue",
        "description": "Native DM/message bubble interface with question bubble on left, informative answer bubble on right, reacting mascot.",
        "best_for": ["meme", "funny", "humour", "roast", "relatable", "pov", "conversation", "scam call", "office", "qa"],
        "bg_color": "#0D111C",
        "primary_color": "#C084FC",
        "secondary_color": "#F472B6",
        "badge_label": "LIVE THREAD",
        "camera_pack": ["drift_up", "push_in", "pan_rl", "drift_up", "pull_out"],
        "transition_pack": ["slideup", "fade", "smoothup", "fade"],
        "use_count": 0,
        "last_used_at": None,
        "origin": "seed",
    },
    {
        "id": "editorial_minimal",
        "name": "Editorial Minimal Poster",
        "layout_engine": "editorial_minimal",
        "description": "Clean magazine poster with oversized background quote mark, generous negative space, left-aligned headline.",
        "best_for": ["lesson", "story", "reflection", "shayari", "career", "burnout", "philosophy", "insight", "quote", "future"],
        "bg_color": "#1D1128",
        "primary_color": "#FBBF24",
        "secondary_color": "#FB7185",
        "badge_label": "DEEP NOTE",
        "camera_pack": ["pull_out", "drift_up", "push_in", "pan_lr", "pull_out"],
        "transition_pack": ["fade", "dissolve", "fade", "smoothup"],
        "use_count": 0,
        "last_used_at": None,
        "origin": "seed",
    },
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_hex(val: Any) -> bool:
    return isinstance(val, str) and bool(re.match(r"^#[0-9A-Fa-f]{6}$", val.strip()))


def _slugify(val: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", val.lower().strip()).strip("_")
    return slug[:36] or "custom_variety"


def _call_free_llm(prompt: str, timeout: int = 75) -> Tuple[Optional[str], str]:
    """Calls free-tier Gemini API (if GEMINI_API_KEY is set) or local Ollama CLI (INR 0.00)."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        try:
            from google import genai
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(model=gemini_model, contents=prompt)
            raw = (getattr(resp, "text", "") or "").strip()
            if raw:
                return raw, f"gemini_free ({gemini_model})"
        except Exception:
            pass

    env_model = os.getenv("OLLAMA_MODEL", "").strip()
    models = [env_model] if env_model else ["qwen2.5:3b", "llama3.2:3b"]
    for model in models:
        try:
            proc = subprocess.run(
                ["ollama", "run", model],
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=timeout,
            )
            if proc.returncode == 0 and (proc.stdout or "").strip():
                return proc.stdout.strip(), f"ollama_local ({model})"
        except Exception:
            continue
    return None, "heuristic_fallback"


def load_library() -> Dict[str, Any]:
    if not LIBRARY_PATH.exists():
        data = {
            "version": 1,
            "updated_at": _utc_now(),
            "recent_history": [],
            "formats": SEED_FORMATS,
        }
        save_library(data)
        return data
    try:
        data = json.loads(LIBRARY_PATH.read_text(encoding="utf-8"))
        if not isinstance(data.get("formats"), list) or not data["formats"]:
            data["formats"] = list(SEED_FORMATS)
        data.setdefault("recent_history", [])
        return data
    except Exception:
        data = {
            "version": 1,
            "updated_at": _utc_now(),
            "recent_history": [],
            "formats": list(SEED_FORMATS),
        }
        save_library(data)
        return data


def save_library(data: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _utc_now()
    LIBRARY_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def get_format_blueprint(format_id: str) -> Optional[Dict[str, Any]]:
    lib = load_library()
    for f in lib["formats"]:
        if f.get("id") == format_id:
            return f
    return None


def research_and_add_new_variety(trend: Dict[str, Any], force: bool = False) -> Optional[Dict[str, Any]]:
    """Researches & invents a brand-new creative video format blueprint and saves it to the library.

    Runs automatically whenever `force=True` or on a smart cadence (so the format library keeps
    growing organically without creating junk duplicates).
    """
    lib = load_library()
    existing_ids = {f["id"] for f in lib["formats"]}
    # Keep library growing steadily (max 25 curated formats to stay high quality)
    if len(existing_ids) >= 25 and not force:
        return None
    # Auto-research roughly once every 2 video selections unless forced
    total_uses = sum(int(f.get("use_count", 0)) for f in lib["formats"])
    if not force and total_uses > 0 and total_uses % 2 != 0:
        return None

    existing_summary = ", ".join(f"{f['id']} ({f['name']})" for f in lib["formats"][:12])
    prompt = (
        "You are a Creative Director designing fresh, high-retention faceless YouTube Shorts video formats.\n"
        f"Current trend inspiring new variety: {trend.get('title', 'Tech & AI news')}\n"
        f"Summary: {trend.get('summary', '')[:240]}\n"
        f"Existing formats (DO NOT repeat these names or ideas): {existing_summary}\n\n"
        f"Allowed layout_engine values: {', '.join(VALID_LAYOUT_ENGINES)}\n"
        f"Allowed transition names: {', '.join(VALID_TRANSITIONS)}\n"
        f"Allowed camera moves: {', '.join(VALID_CAMERAS)}\n\n"
        "Invent ONE fresh, distinct video variety blueprint tailored to modern Shorts storytelling "
        "(e.g., investigative dossier, rapid countdown, founder confession, cold open warning, versus showdown, "
        "timeline decode, late-night signal). Output STRICT JSON ONLY with keys:\n"
        "{\n"
        '  "id": "lowercase_snake_case_id",\n'
        '  "name": "Short Creative Name",\n'
        '  "layout_engine": "<one allowed layout_engine>",\n'
        '  "description": "1 crisp sentence describing visual vibe & pacing",\n'
        '  "best_for": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5"],\n'
        '  "bg_color": "#0A0F1E",\n'
        '  "primary_color": "#38BDF8",\n'
        '  "secondary_color": "#F59E0B",\n'
        '  "badge_label": "UPPERCASE 2 WORDS",\n'
        '  "camera_pack": ["push_in", "pan_lr", "pull_out", "drift_up"],\n'
        '  "transition_pack": ["fade", "smoothleft", "wipeup", "dissolve"]\n'
        "}\n"
        "Return ONLY valid JSON, no markdown."
    )

    raw, engine = _call_free_llm(prompt)
    if not raw:
        log_agent("FORMAT_RESEARCH", "research_variety", "SKIPPED", {"reason": "No LLM available"})
        return None
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        log_agent("FORMAT_RESEARCH", "research_variety", "SKIPPED", {"reason": "Non-JSON response", "engine": engine})
        return None
    try:
        cand = json.loads(m.group(0))
        fid = _slugify(str(cand.get("id") or cand.get("name") or ""))
        bad_tokens = ("fresh_", "distinctive", "new_format", "custom_format", "untitled", "placeholder", "generic", "format_name")
        if not fid or fid in existing_ids or len(fid.split("_")) > 3 or any(tok in fid for tok in bad_tokens):
            log_agent("FORMAT_RESEARCH", "research_variety", "SKIPPED", {"reason": f"Rejected duplicate/generic/overlong id '{fid}'"})
            return None
        layout = str(cand.get("layout_engine", "")).strip().lower()
        if layout not in VALID_LAYOUT_ENGINES:
            layout = "cinematic_story"
        bg = str(cand.get("bg_color", "")).strip()
        pri = str(cand.get("primary_color", "")).strip()
        sec = str(cand.get("secondary_color", "")).strip()
        cams = [c for c in (cand.get("camera_pack") or []) if c in VALID_CAMERAS]
        trans = [t for t in (cand.get("transition_pack") or []) if t in VALID_TRANSITIONS]
        best_for = [str(k).strip().lower() for k in (cand.get("best_for") or []) if str(k).strip()][:8]
        new_fmt = {
            "id": fid,
            "name": str(cand.get("name", fid.replace("_", " ").title())).strip()[:48],
            "layout_engine": layout,
            "description": str(cand.get("description", "Fresh Shorts visual variety.")).strip()[:180],
            "best_for": best_for or ["tech", "ai", "story"],
            "bg_color": bg if _is_hex(bg) else "#0D1321",
            "primary_color": pri if _is_hex(pri) else "#38BDF8",
            "secondary_color": sec if _is_hex(sec) else "#A855F7",
            "badge_label": str(cand.get("badge_label", "NEW ANGLE")).strip().upper()[:22],
            "camera_pack": cams[:5] if cams else ["push_in", "pan_lr", "pull_out", "drift_up"],
            "transition_pack": trans[:4] if trans else ["fade", "smoothleft", "wipeup", "fade"],
            "use_count": 0,
            "last_used_at": None,
            "origin": f"researched_{engine.split()[0]}",
            "inspired_by": str(trend.get("title", ""))[:120],
            "created_at": _utc_now(),
        }
        lib["formats"].append(new_fmt)
        save_library(lib)
        log_agent("FORMAT_RESEARCH", "new_variety_added", "OK", {"id": fid, "name": new_fmt["name"], "engine": engine, "layout_engine": layout})
        print(f"[FormatEngine] Researched & added NEW variety: '{new_fmt['name']}' (id={fid}, engine={layout})", flush=True)
        return new_fmt
    except Exception as exc:
        log_agent("FORMAT_RESEARCH", "research_variety", "SKIPPED", {"error": str(exc)[:180]})
        return None


def _load_performance_signals() -> Dict[str, float]:
    """Reads REAL live YouTube view counts from SQLite to compute per-format performance boosts."""
    try:
        from .database import get_conn
        perf: Dict[str, List[float]] = {}
        with get_conn() as conn:
            rows = conn.execute(
                """
                SELECT s.body_json, a.views
                FROM analytics_snapshots a
                JOIN publishing_queue pq ON pq.platform = 'youtube_shorts'
                JOIN media_assets m ON m.id = pq.asset_id
                JOIN scripts s ON s.id = m.script_id
                WHERE a.data_source = 'LIVE_API' AND a.views > 0
                ORDER BY a.id DESC LIMIT 40
                """
            ).fetchall()
        for r in rows:
            try:
                secs = json.loads(r["body_json"] or "[]")
                fid = str(secs[0].get("video_format") or "") if secs else ""
                if fid:
                    perf.setdefault(fid, []).append(float(r["views"]))
            except Exception:
                continue
        return {k: sum(v) / len(v) for k, v in perf.items() if v}
    except Exception:
        return {}


def choose_best_format_for_trend(trend: Dict[str, Any], allow_research: bool = True) -> Dict[str, Any]:
    """Thinks which format variety best suits this exact video, avoiding recent repeats & favoring live winners."""
    env_fmt = os.getenv("VIDEO_FORMAT", "").strip().lower()
    lib = load_library()

    if env_fmt:
        for f in lib["formats"]:
            if f["id"] == env_fmt:
                return {"blueprint": f, "reasoning": f"Manually pinned via VIDEO_FORMAT={env_fmt}", "picker_engine": "env_override"}

    # Optionally invent & add a new variety to keep the library evolving
    if allow_research:
        try:
            research_and_add_new_variety(trend, force=False)
            lib = load_library()
        except Exception:
            pass

    formats = lib["formats"]
    recent = list(lib.get("recent_history", []))[-5:]
    perf_avg = _load_performance_signals()
    max_views = max(perf_avg.values()) if perf_avg else 0.0

    # 1. Ask LLM to reason about suitability + live performance + anti-repetition
    options_txt = "\n".join(
        f"- {f['id']}: {f['name']} | layout={f['layout_engine']} | best_for={','.join(f.get('best_for', [])[:6])} | used={f.get('use_count', 0)}"
        + (f" | avg_views={int(perf_avg[f['id']])}" if f['id'] in perf_avg else "")
        for f in formats
    )
    prompt = (
        "You are an expert YouTube Shorts Creative Director deciding the BEST video format for today's story.\n"
        f"Topic: {trend.get('title', '')}\n"
        f"Summary: {trend.get('summary', '')[:280]}\n"
        f"Recently used formats (avoid repeating the last 1-2 if another strong option fits!): {recent}\n\n"
        f"Available format library:\n{options_txt}\n\n"
        "Output STRICT JSON ONLY:\n"
        '{"format_id": "<exact id from library>", "reasoning": "<1 crisp sentence explaining why this format fits this topic and keeps the channel fresh>"}\n'
        "Return ONLY JSON, no markdown."
    )

    chosen: Optional[Dict[str, Any]] = None
    reasoning = ""
    picker_engine = "heuristic_scorer"

    raw, llm_label = _call_free_llm(prompt, timeout=45)
    if raw:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            try:
                parsed = json.loads(m.group(0))
                cand_id = str(parsed.get("format_id", "")).strip().lower()
                for f in formats:
                    if f["id"] == cand_id:
                        chosen = f
                        reasoning = str(parsed.get("reasoning", "")).strip()[:220]
                        picker_engine = llm_label
                        break
            except Exception:
                pass

    # 2. Recency + live-performance suitability fallback
    if not chosen:
        blob = f"{trend.get('title', '')} {trend.get('summary', '')}".lower()
        best_score = -999.0
        for f in formats:
            matches = sum(1 for kw in f.get("best_for", []) if kw in blob)
            score = matches * 2.5
            if recent and f["id"] == recent[-1]:
                score -= 4.0
            elif f["id"] in recent[-3:]:
                score -= 1.5
            # Boost formats proven by real live YouTube views (capped so variety stays alive)
            if max_views > 0 and f["id"] in perf_avg:
                score += 1.8 * (perf_avg[f["id"]] / max_views)
            # Slight bonus for fresh, less-used researched varieties
            score += max(0.0, 1.0 - (int(f.get("use_count", 0)) * 0.25))
            if score > best_score:
                best_score = score
                chosen = f
        chosen = chosen or formats[0]
        reasoning = f"Selected '{chosen['name']}' by topic-fit & live-view scoring while rotating away from recent formats ({', '.join(recent[-2:]) or 'none'})."

    # Record usage history so future videos keep rotating intelligently
    chosen["use_count"] = int(chosen.get("use_count", 0)) + 1
    chosen["last_used_at"] = _utc_now()
    lib["recent_history"] = (recent + [chosen["id"]])[-12:]
    save_library(lib)

    log_agent(
        "FORMAT_STRATEGIST",
        "select_best_format",
        "OK",
        {
            "format_id": chosen["id"],
            "name": chosen["name"],
            "layout_engine": chosen["layout_engine"],
            "picker_engine": picker_engine,
            "reasoning": reasoning,
            "library_size": len(lib["formats"]),
        },
    )
    print(f"[FormatEngine] Picked '{chosen['name']}' ({chosen['id']}) via {picker_engine} | Why: {reasoning}", flush=True)
    return {"blueprint": chosen, "reasoning": reasoning, "picker_engine": picker_engine}


def prune_underperforming_formats(min_total_videos: int = 15) -> List[str]:
    """Retires the weakest non-seed format once enough real LIVE_API views exist.

    Never drops below the 5 core seed formats and never prunes when view data is 0.
    """
    lib = load_library()
    formats = lib.get("formats", [])
    if len(formats) <= 5:
        return []
    total_uses = sum(int(f.get("use_count", 0)) for f in formats)
    if total_uses < min_total_videos:
        return []
    perf = _load_performance_signals()
    if len(perf) < 2 or max(perf.values(), default=0.0) <= 0.0:
        return []

    non_seed_measured = [
        f for f in formats
        if f.get("origin") != "seed" and int(f.get("use_count", 0)) >= 3 and f["id"] in perf
    ]
    if not non_seed_measured:
        return []
    overall_avg = sum(perf.values()) / len(perf)
    weakest = min(non_seed_measured, key=lambda f: perf[f["id"]])
    if perf[weakest["id"]] >= overall_avg * 0.45:
        return []

    removed_id = weakest["id"]
    lib["formats"] = [f for f in formats if f["id"] != removed_id]
    lib["recent_history"] = [x for x in lib.get("recent_history", []) if x != removed_id]
    save_library(lib)
    log_agent("FORMAT_STRATEGIST", "prune_underperforming", "OK", {
        "removed": removed_id,
        "avg_views": round(perf[removed_id], 1),
        "overall_avg": round(overall_avg, 1),
    })
    print(f"[FormatEngine] Pruned underperforming format '{removed_id}' (avg {perf[removed_id]:.1f} vs overall {overall_avg:.1f}).", flush=True)
    return [removed_id]
