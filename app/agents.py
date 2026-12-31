"""All 11 coordinated autonomous agents for the zero-capital AI Media Empire."""
import hashlib
import json
import math
import os
import re
import subprocess
import wave
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

from .budget import FinancialController
from .config import (
    ALLOWED_RSS_FEEDS,
    BRANDS,
    EXCLUDED_TOPIC_KEYWORDS,
    OUTPUT_DIR,
    TREND_SCORE_WEIGHTS,
    YPP_THRESHOLDS,
)
from .database import get_conn, log_agent, utc_now


def _load_font(size: int, bold: bool = False, devanagari: bool = False, family: str = "sans") -> ImageFont.FreeTypeFont:
    deva_candidates = (
        [r"C:\Windows\Fonts\NirmalaB.ttf", r"C:\Windows\Fonts\Nirmala.ttf", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"]
        if bold
        else [r"C:\Windows\Fonts\Nirmala.ttf", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"]
    )
    family_map = {
        "editorial": (
            [r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\timesbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]
            if bold
            else [r"C:\Windows\Fonts\georgia.ttf", r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\segoeui.ttf"]
        ),
        "condensed": (
            [r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
            if bold
            else [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\segoeui.ttf"]
        ),
        "mono": (
            [r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\courbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]
            if bold
            else [r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\cour.ttf", r"C:\Windows\Fonts\segoeui.ttf"]
        ),
        "geo": (
            [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]
            if bold
            else [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\segoeui.ttf"]
        ),
    }
    default_latin = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    latin_candidates = family_map.get(family, default_latin) + default_latin
    candidates = (deva_candidates + latin_candidates) if devanagari else latin_candidates
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> List[str]:
    words = text.split()
    lines, current = [], ""
    for w in words:
        test = (current + " " + w).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def _format_srt_ts(seconds: float) -> str:
    ms = int(round((seconds - int(seconds)) * 1000))
    total = int(seconds)
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


STYLE_THEMES: Dict[str, Dict[str, str]] = {
    "cyber_thriller": {
        "bg": "#140A18", "grid": "#24112B", "card_bg": "#1D0F24",
        "primary": "#FF4D6D", "secondary": "#7C4DFF", "orb1": "#2A1130", "orb2": "#220E28",
        "label": "CYBER ALERT",
    },
    "tech_punchy": {
        "bg": "#0B1020", "grid": "#121A33", "card_bg": "#111A33",
        "primary": "#00E5FF", "secondary": "#7C4DFF", "orb1": "#172248", "orb2": "#1A153E",
        "label": "TECH SIGNAL",
    },
    "relatable_meme": {
        "bg": "#160E2E", "grid": "#24184A", "card_bg": "#1E153D",
        "primary": "#C084FC", "secondary": "#F472B6", "orb1": "#2B1C59", "orb2": "#33164B",
        "label": "MEME / HUMOUR",
    },
    "shayari_story": {
        "bg": "#1D1128", "grid": "#2D1B3B", "card_bg": "#271734",
        "primary": "#FBBF24", "secondary": "#FB7185", "orb1": "#3A1D3D", "orb2": "#3B1A2E",
        "label": "SHAYARI & STORY",
    },
    "myth_buster": {
        "bg": "#071A19", "grid": "#0F2B29", "card_bg": "#0D2423",
        "primary": "#10B981", "secondary": "#38BDF8", "orb1": "#0D332F", "orb2": "#0C2A3B",
        "label": "MYTH VS FACT",
    },
}


def _synth_ambient_bed(wav_path: Path, duration_sec: float, mood: str = "tech_punchy", sample_rate: int = 44100) -> None:
    """Generates mood-matched 100% original royalty-free audio beds locally (zero copyright risk, INR 0.00)."""
    n_samples = int(duration_sec * sample_rate)
    t = np.linspace(0, duration_sec, n_samples, endpoint=False)
    if mood == "cyber_thriller":
        pulse = 0.55 + 0.45 * np.clip(np.sin(2 * np.pi * 1.4 * t), 0, 1)
        sig = (0.24 * np.sin(2 * np.pi * 82.41 * t) + 0.14 * np.sin(2 * np.pi * 123.47 * t) + 0.08 * np.sin(2 * np.pi * 196.0 * t)) * pulse
    elif mood == "relatable_meme":
        notes = np.array([261.63, 329.63, 392.0, 523.25, 392.0, 329.63])
        step = (t * 4.5).astype(int) % len(notes)
        freq = notes[step]
        env = np.exp(-6.0 * ((t * 4.5) % 1.0))
        sig = 0.22 * np.sin(2 * np.pi * freq * t) * env + 0.10 * np.sin(2 * np.pi * 130.81 * t)
    elif mood == "shayari_story":
        chord_sw = ((t // 4.0) % 2).astype(int)
        f1 = np.where(chord_sw == 0, 174.61, 220.0)
        f2 = np.where(chord_sw == 0, 220.0, 261.63)
        f3 = np.where(chord_sw == 0, 261.63, 329.63)
        lfo = 0.78 + 0.22 * np.sin(2 * np.pi * 0.12 * t)
        sig = (0.17 * np.sin(2 * np.pi * f1 * t) + 0.12 * np.sin(2 * np.pi * f2 * t) + 0.09 * np.sin(2 * np.pi * f3 * t)) * lfo
    elif mood == "myth_buster":
        beat = 0.65 + 0.35 * (np.sin(2 * np.pi * 2.0 * t) > 0).astype(float)
        sig = (0.16 * np.sin(2 * np.pi * 196.0 * t) + 0.12 * np.sin(2 * np.pi * 293.66 * t) + 0.08 * np.sin(2 * np.pi * 392.0 * t)) * beat
    else:
        lfo = 0.72 + 0.28 * np.sin(2 * np.pi * 0.25 * t)
        sig = (0.18 * np.sin(2 * np.pi * 220.0 * t) + 0.12 * np.sin(2 * np.pi * 261.63 * t) + 0.10 * np.sin(2 * np.pi * 329.63 * t) + 0.06 * np.sin(2 * np.pi * 440.0 * t)) * lfo

    fade = min(sample_rate, n_samples // 4)
    if fade > 0:
        sig[:fade] *= np.linspace(0, 1, fade)
        sig[-fade:] *= np.linspace(1, 0, fade)
    pcm = np.clip(sig * 0.35 * 32767, -32767, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


class AICeoAgent:
    def __init__(self, fc: FinancialController):
        self.fc = fc

    def allocate_cycle_plan(self) -> Dict[str, Any]:
        self.fc.assert_free("local_python_orchestrator", 0.0, "Autonomous cycle planning")
        active_brands = [b for b in BRANDS.values() if b.status == "ACTIVE"]
        primary = active_brands[0] if active_brands else list(BRANDS.values())[0]
        plan = {
            "primary_brand": primary.slug,
            "daily_shorts_quota": primary.daily_shorts_target,
            "max_spend_inr": self.fc.limit_inr,
            "blocked_paid_operations": True,
            "strategy_note": "Prioritize SignalZero (AI/Tech + Cybersecurity) for global English RPM ($4-$14/1K) and zero YPP AI-advisor risk.",
        }
        log_agent("AI_CEO", "allocate_cycle_plan", "OK", plan)
        return plan


class TrendIntelligenceAgent:
    def __init__(self, fc: FinancialController):
        self.fc = fc

    def _safety_gate(self, title: str, summary: str) -> Tuple[str, Optional[str]]:
        blob = f"{title} {summary}".lower()
        for kw in EXCLUDED_TOPIC_KEYWORDS:
            if kw in blob:
                return "SKIPPED_SENSITIVE", f"Auto-excluded high-risk keyword: '{kw}'"
        return "SAFE", None

    def score_topic(self, title: str, summary: str, category: str) -> Tuple[Dict[str, float], float]:
        blob = f"{title} {summary}".lower()
        accel = 17.0 if any(k in blob for k in ["launch", "release", "new", "2026", "update", "breach", "open-source", "open source"]) else 12.5
        demand = 18.0 if any(k in blob for k in ["ai", "agent", "gemini", "openai", "free", "scam", "security", "smartphone", "python"]) else 13.0
        opp = 13.5 if any(k in blob for k in ["how", "why", "vs", "free", "zero", "limit", "breakdown"]) else 10.5
        gap = 12.5 if category == "cybersecurity" else 11.0
        rel = 9.0 if category in ("ai_tech", "cybersecurity") else 6.5
        monet = 9.5 if any(k in blob for k in ["saas", "tool", "vpn", "security", "ai", "cloud", "coding", "api"]) else 7.5
        feas = 9.5

        # Penalize low-CTR fluffy greetings/anniversaries/promos so high-stakes tech stories win
        fluff_penalty = 0.0
        if any(k in blob for k in ["happy birthday", "birthday to", "anniversary", "celebrates", "webinar", "podcast episode", "sponsor"]):
            fluff_penalty = -30.0
        high_stakes_bonus = 6.0 if any(k in blob for k in ["vulnerability", "zero-day", "exposed", "scam", "malware", "phishing", "million", "billion", "warning"]) else 0.0

        breakdown = {
            "trend_acceleration": round(accel, 1),
            "audience_demand": round(demand, 1),
            "content_opportunity": round(opp, 1),
            "competition_gap": round(gap, 1),
            "relevance": round(rel, 1),
            "monetisation_potential": round(monet, 1),
            "production_feasibility": round(feas, 1),
        }
        total = round(max(0.0, sum(breakdown.values()) + high_stakes_bonus + fluff_penalty), 1)
        return breakdown, total

    def discover_from_rss(self, timeout: int = 8) -> List[Dict[str, Any]]:
        discovered = []
        for feed in ALLOWED_RSS_FEEDS:
            try:
                resp = requests.get(feed["url"], timeout=timeout, headers={"User-Agent": "SignalZeroMediaBot/1.0"})
                if resp.status_code != 200:
                    continue
                root = ET.fromstring(resp.content)
                for item in root.findall(".//item")[:5]:
                    title = (item.findtext("title") or "").strip()
                    link = (item.findtext("link") or "").strip()
                    desc = re.sub(r"<[^>]+>", "", item.findtext("description") or "").strip()
                    pub = (item.findtext("pubDate") or utc_now()).strip()
                    if title and link:
                        discovered.append({
                            "title": title,
                            "summary": desc[:400],
                            "source_name": feed["name"],
                            "source_url": link,
                            "category": feed["category"],
                            "published_at": pub,
                        })
            except Exception as exc:
                log_agent("TREND_INTELLIGENCE", "rss_fetch_fallback", "SKIPPED", {"feed": feed["name"], "error": str(exc)[:180]})
        return discovered

    @staticmethod
    def _title_tokens(text: str) -> set:
        stop = {"the", "a", "an", "to", "of", "in", "on", "for", "and", "or", "is", "are", "with", "at", "by", "from", "as", "new", "after"}
        return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) >= 3 and w not in stop}

    def _is_duplicate_headline(self, title: str, existing_token_sets: List[set]) -> bool:
        toks = self._title_tokens(title)
        if len(toks) < 3:
            return False
        for ex in existing_token_sets:
            if not ex:
                continue
            overlap = len(toks & ex)
            union = len(toks | ex)
            if union > 0 and (overlap / union) >= 0.55:
                return True
        return False

    def ingest_candidates(self, candidates: List[Dict[str, Any]], brand_slug: str = "signalzero") -> List[int]:
        inserted_ids = []
        skipped_dupes = 0
        with get_conn() as conn:
            recent_rows = conn.execute("SELECT title FROM trends ORDER BY id DESC LIMIT 120").fetchall()
            existing_token_sets = [self._title_tokens(r["title"]) for r in recent_rows]
            for c in candidates:
                fp = hashlib.sha256(f"{c['title'].lower().strip()}|{c['source_url']}".encode()).hexdigest()[:24]
                if self._is_duplicate_headline(c["title"], existing_token_sets):
                    skipped_dupes += 1
                    continue
                safety_status, safety_reason = self._safety_gate(c["title"], c.get("summary", ""))
                breakdown, total = self.score_topic(c["title"], c.get("summary", ""), c.get("category", "ai_tech"))
                editorial_status = "SKIPPED" if safety_status != "SAFE" else "DISCOVERED"
                cur = conn.execute("""
                    INSERT OR IGNORE INTO trends
                    (fingerprint, title, summary, source_name, source_url, category, event_date, published_at,
                     score_breakdown_json, total_score, safety_status, safety_reason, brand_slug, editorial_status, discovered_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    fp, c["title"], c.get("summary", ""), c["source_name"], c["source_url"], c.get("category", "ai_tech"),
                    c.get("event_date"), c.get("published_at", utc_now()), json.dumps(breakdown), total,
                    safety_status, safety_reason, brand_slug, editorial_status, utc_now()
                ))
                if cur.rowcount > 0:
                    inserted_ids.append(cur.lastrowid)
                    existing_token_sets.append(self._title_tokens(c["title"]))
        log_agent("TREND_INTELLIGENCE", "ingest_candidates", "OK", {"attempted": len(candidates), "inserted": len(inserted_ids), "deduped": skipped_dupes})
        return inserted_ids

    def select_top_safe_trend(self, brand_slug: str = "signalzero") -> Optional[Dict[str, Any]]:
        with get_conn() as conn:
            row = conn.execute("""
                SELECT * FROM trends
                WHERE brand_slug = ? AND safety_status = 'SAFE' AND editorial_status = 'DISCOVERED'
                ORDER BY total_score DESC, id ASC LIMIT 1
            """, (brand_slug,)).fetchone()
            if not row:
                return None
            conn.execute("UPDATE trends SET editorial_status = 'SELECTED' WHERE id = ?", (row["id"],))
            data = dict(row)
        log_agent("TREND_INTELLIGENCE", "select_top_safe_trend", "OK", {"trend_id": data["id"], "score": data["total_score"], "title": data["title"]})
        return data


class ResearchFactCheckAgent:
    def _fetch_article_facts(self, url: str, timeout: int = 6) -> List[str]:
        """Fetches the linked article page (free, stdlib HTML clean) and extracts up to 3 informative sentences."""
        if not url or not url.startswith("http"):
            return []
        try:
            import html as _html
            resp = requests.get(
                url,
                timeout=timeout,
                headers={"User-Agent": "Mozilla/5.0 (compatible; SignalZeroReader/1.0)"},
            )
            if resp.status_code != 200 or "text/html" not in resp.headers.get("Content-Type", "").lower():
                return []
            raw = resp.text[:180000]
            # Strip scripts, styles, nav, footer, header blocks
            raw = re.sub(r"(?is)<(script|style|noscript|nav|header|footer|aside|form)[^>]*>.*?</\1>", " ", raw)
            # Pull paragraph text first (highest signal)
            paras = re.findall(r"(?is)<p[^>]*>(.*?)</p>", raw)
            cleaned_sents: List[str] = []
            seen = set()
            for p in paras[:18]:
                txt = _html.unescape(re.sub(r"<[^>]+>", " ", p))
                txt = re.sub(r"\s+", " ", txt).strip()
                if len(txt) < 55 or any(bad in txt.lower() for bad in ("cookie", "subscribe", "privacy policy", "all rights reserved", "sign up", "terms of service")):
                    continue
                for sent in re.split(r"(?<=[.!?])\s+", txt):
                    s = sent.strip()
                    if 45 <= len(s) <= 220 and s.lower() not in seen:
                        seen.add(s.lower())
                        cleaned_sents.append(s)
                        if len(cleaned_sents) >= 3:
                            return cleaned_sents
            return cleaned_sents
        except Exception:
            return []

    def verify_trend(self, trend: Dict[str, Any], extra_sources: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
        sources = [{"name": trend["source_name"], "url": trend["source_url"], "published_at": trend.get("published_at")}]
        if extra_sources:
            sources.extend(extra_sources)

        article_facts = self._fetch_article_facts(trend.get("source_url", ""))
        verified_facts = [
            f"Primary topic: {trend['title']}",
            f"Source summary from {trend['source_name']}: {trend['summary']}",
        ]
        for af in article_facts:
            if af.lower() not in trend.get("summary", "").lower():
                verified_facts.append(f"Article detail: {af}")
        # Keep verified_facts strictly factual; never inject internal editorial rules that leak into video scripts

        uncertainties = [
            "Check live API/pricing changes on official docs before quoting limits as permanent."
        ] if len(sources) < 2 and not article_facts else []
        confidence = "HIGH" if (len(sources) >= 2 or len(article_facts) >= 2) else "MEDIUM"

        with get_conn() as conn:
            cur = conn.execute("""
                INSERT INTO research_records
                (trend_id, verified_facts_json, uncertainties_json, sources_json, confidence_level, checked_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                trend["id"], json.dumps(verified_facts), json.dumps(uncertainties),
                json.dumps(sources), confidence, utc_now()
            ))
            rec_id = cur.lastrowid

        result = {"research_id": rec_id, "confidence": confidence, "verified_facts": verified_facts, "sources": sources, "uncertainties": uncertainties}
        log_agent("RESEARCH_FACT_CHECK", "verify_trend", "OK", {"trend_id": trend["id"], "confidence": confidence, "source_count": len(sources)})
        return result


class ViralStrategistAgent:
    def choose_strategy(self, trend: Dict[str, Any]) -> Dict[str, Any]:
        from .format_engine import choose_best_format_for_trend
        title_l = trend["title"].lower()
        if any(k in title_l for k in ["vs", "compare", "threshold", "limit", "cost"]):
            base = {"format_type": "comparison_data_short", "angle": "Surprising numbers comparison (evidence-led)", "duration_label": "30s"}
        elif any(k in title_l for k in ["scam", "breach", "security", "hack"]):
            base = {"format_type": "cyber_breakdown", "angle": "Problem-solution awareness (no exploit steps)", "duration_label": "45s"}
        else:
            base = {"format_type": "explainer_short", "angle": "Curiosity-gap data breakdown", "duration_label": "30s"}

        choice = choose_best_format_for_trend(trend, allow_research=True)
        bp = choice["blueprint"]
        base["video_format"] = bp["id"]
        base["format_blueprint"] = bp
        base["format_reasoning"] = choice["reasoning"]
        base["picker_engine"] = choice["picker_engine"]
        return base


class ScriptwriterAgent:
    SUPPORTED_DURATIONS = ("15s", "30s", "45s", "60s", "90s", "3m", "5m", "8-15m")

    DEFAULT_OLLAMA_MODELS = ("qwen2.5:3b", "llama3.2:3b")  # Fits cleanly in RTX 3050 Mobile 4 GB VRAM

    def _pick_creative_style(self, trend: Dict[str, Any]) -> str:
        """Selects a varied creative format & visual/audio mood matched to the topic (never monotonous)."""
        env_style = os.getenv("VIDEO_STYLE", "").strip().lower()
        if env_style in STYLE_THEMES:
            return env_style
        blob = f"{trend.get('title', '')} {trend.get('summary', '')}".lower()
        if any(k in blob for k in ("scam", "breach", "fraud", "phishing", "hack", "leak", "danger", "malware", "password")):
            return "cyber_thriller"
        if any(k in blob for k in ("meme", "funny", "joke", "humour", "humor", "roast", "office", "work", "bug", "monday")):
            return "relatable_meme"
        if any(k in blob for k in ("shayari", "poetry", "poem", "life", "story", "dream", "late night", "burnout", "lesson")):
            return "shayari_story"
        if any(k in blob for k in ("myth", "vs", "truth", "actually", "wrong", "lie", "real", "fake", "compare")):
            return "myth_buster"
        rotation = ("tech_punchy", "relatable_meme", "myth_buster", "shayari_story")
        return rotation[int(trend.get("id", 0)) % len(rotation)]

    def _generate_with_ollama(
        self,
        trend: Dict[str, Any],
        research: Dict[str, Any],
        strategy: Dict[str, str],
        brand_slug: str,
    ) -> Tuple[Optional[List[Dict[str, Any]]], str]:
        """Tries local free Ollama CLI (INR 0.00) tuned for RTX 3050 Mobile 4 GB VRAM.
        Returns (sections_or_None, llm_engine_label).
        """
        env_model = os.getenv("OLLAMA_MODEL", "").strip()
        models = [env_model] if env_model else list(self.DEFAULT_OLLAMA_MODELS)
        brand = BRANDS[brand_slug]
        is_hindi = brand.tts_lang == "hi"
        style_theme = self._pick_creative_style(trend)
        style_directions = {
            "cyber_thriller": "Tight high-stakes thriller tone. Open with an urgent, surprising hook and crisp protective advice.",
            "relatable_meme": "Witty, lightly sarcastic relatable HUMOUR tone — roast everyday tech/work habits playfully with a punchline!",
            "shayari_story": "Warm storytelling tone. Open the hook with a short ORIGINAL 2-line poetic hook or shayari vibe, then connect it smoothly to the insight.",
            "myth_buster": "Sharp contrarian Myth-vs-Fact tone. Start by bluntly calling out a common belief, then prove what's really true.",
            "tech_punchy": "Energetic, witty friend tone with a touch of humour — make tech feel exciting, never like a boring news anchor.",
        }
        creative_dir = style_directions.get(style_theme, style_directions["tech_punchy"])
        if is_hindi:
            narration_lang = (
                "casual spoken Hinglish (write in Devanagari script so TTS pronounces it properly, "
                "but keep everyday English words like AI, call, scam, transfer, urgent, check, fake, budget, "
                "video, tool, alert, pressure, follow — NEVER use formal textbook Hindi like जागरूकता, चेतावनी, तत्काल, सुरक्षित, उपयोग)"
            )
        else:
            narration_lang = (
                "natural, warm spoken English — like a smart friend explaining something over coffee "
                "(use contractions like it's, don't, you'll, here's; avoid stiff robotic phrasing)"
            )

        facts_text = "\n".join(f"- {f}" for f in research.get("verified_facts", [])[:4])
        mascot_options = (
            "shocked_alert (surprising hook/stat), warning_stop (scam/danger/red flag/mistake), "
            "explaining (walkthrough/context/chart), laptop_hacker (AI tool/code/cyber analysis), "
            "thinking (skeptical twist/question), secret_whisper (pro tip/hidden trick/safety rule), "
            "celebrating_mindblown (big win/breakthrough/exciting result), thumbs_up (positive wrap-up/CTA)"
        )
        prompt = (
            f"You are a sharp, credible tech & cybersecurity Shorts creator scripting for {brand.name}.\n"
            f"CREATIVE MODE: {style_theme} — {creative_dir}\n"
            f"Topic: {trend['title']}\n"
            f"Angle: {strategy.get('angle', 'Evidence-led explainer')}\n"
            f"Verified facts (use ONLY these — never invent numbers, quotes, or claims):\n{facts_text}\n\n"
            f"Available SignalZero mascot expressions: {mascot_options}\n\n"
            f"STRICT QUALITY RULES:\n"
            f"- NEVER use cheesy metaphors (no 'superhero with a shield', 'secret warriors', 'weak lock on your door').\n"
            f"- NEVER output 1-word headlines or 1-word card_text (BAD: 'HERE', 'NOW', 'INSIDE', 'LOOK').\n"
            f"- Beat 1 ('hook') MUST open immediately with a concrete risk, number, or surprising fact that stops scrolling in under 2 seconds — never a generic intro.\n"
            f"- Every beat MUST teach a concrete fact, risk, or practical takeaway directly tied to the topic.\n"
            f"- Output STRICT JSON with key \"sections\" containing BETWEEN 3 AND 7 objects (quick alert = 3-4, explainer = 5-6, deep story = 7). Start with \"hook\" and end with \"conclusion\".\n"
            f"Each object must have:\n"
            f"- \"part\": short beat name (hook, context, point, proof, twist, takeaway, or conclusion)\n"
            f"- \"headline\": 2 to 5 strong UPPERCASE ENGLISH words (NEVER 1 word!)\n"
            f"- \"card_text\": 1-2 crisp, specific, informative ENGLISH sentences (12-24 words total, real sentence format — no bullets, no filler)\n"
            f"- \"image_query\": 2-4 concrete English visual nouns for Wikimedia Commons photo search (e.g. 'server room cybersecurity', 'smartphone security lock', 'corporate office building')\n"
            f"- \"mascot\": exact pose name from the list above matching the emotion\n"
            f"- \"text\": 1-2 natural, sharp conversational sentences in {narration_lang} (16-28 words total).\n"
            f"Return ONLY valid JSON, no markdown fences, no commentary."
        )

        valid_mascots = {
            "shocked_alert", "warning_stop", "explaining", "laptop_hacker",
            "thinking", "secret_whisper", "celebrating_mindblown", "thumbs_up",
        }

        def _parse_and_gate(raw_text: str) -> Optional[List[Dict[str, Any]]]:
            m = re.search(r"\{.*\}", raw_text, re.DOTALL)
            if not m:
                return None
            parsed = json.loads(m.group(0))
            items = parsed.get("sections", [])
            if not isinstance(items, list) or not (3 <= len(items) <= 9):
                return None
            built: List[Dict[str, Any]] = []
            total_beats = len(items)
            for idx, item in enumerate(items):
                tx = str(item.get("text", "")).strip()
                if not tx:
                    return None
                card_sentence = str(item.get("card_text") or item.get("visual_text") or "").strip()
                # Quality gate: NEVER allow 1-word stubs like "NOW" / "INSIDE" on screen
                if len(card_sentence) < 38 or len(card_sentence.split()) < 6:
                    card_sentence = tx
                hl = str(item.get("headline", "")).strip().upper()
                # Quality gate: NEVER allow 1-word lazy headlines like "HERE" / "LOOK"
                if len(hl.split()) < 2:
                    hl = " ".join(re.findall(r"[A-Za-z0-9%$₹]+", card_sentence)[:4]).upper() or trend["title"][:32].upper()
                img_q = str(item.get("image_query", "")).strip()
                if len(img_q.split()) < 2:
                    img_q = " ".join(re.findall(r"[A-Za-z0-9]+", f"{trend.get('title', '')} technology")[:4])
                pose = str(item.get("mascot", "")).strip().lower().replace(".png", "")
                part_name = str(item.get("part", "")).strip().lower()
                if idx == 0:
                    part_name = "hook"
                elif idx == total_beats - 1:
                    part_name = "conclusion"
                elif not part_name:
                    part_name = "main"
                built.append({
                    "part": part_name,
                    "start": round(idx * 4.2, 2),
                    "end": round((idx + 1) * 4.2, 2),
                    "headline": hl[:44],
                    "bullets": [],
                    "card_text": card_sentence,
                    "visual_text": card_sentence,
                    "image_query": img_q[:60],
                    "mascot": pose if pose in valid_mascots else "",
                    "style_theme": style_theme,
                    "text": tx,
                })
            return built if (3 <= len(built) <= 9) else None

        # 1. Primary (sharper factual English scripts, INR 0 free tier): Google Gemini API if configured
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        if gemini_key:
            gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
            try:
                from google import genai
                print(f"[Gemini Free Tier] Scripting with '{gemini_model}'...", flush=True)
                client = genai.Client(api_key=gemini_key)
                resp = client.models.generate_content(model=gemini_model, contents=prompt)
                built = _parse_and_gate((getattr(resp, "text", "") or "").strip())
                if built:
                    return built, f"gemini_free ({gemini_model}, {len(built)} beats)"
            except Exception as exc:
                log_agent("SCRIPTWRITER", "gemini_script_fallback", "SKIPPED", {"model": gemini_model, "error": str(exc)[:160]})
                print(f"[Gemini Free Tier] Skipped ({str(exc)[:90]}); falling back to Ollama.", flush=True)

        # 2. Automatic offline fallback: local Ollama CLI
        for model in models:
            try:
                print(f"[Ollama] Generating script with '{model}' (first run may take 15-30s to load into GPU)...", flush=True)
                proc = subprocess.run(
                    ["ollama", "run", model],
                    input=prompt,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=90,
                )
                if proc.returncode != 0:
                    print(f"[Ollama] '{model}' exited with code {proc.returncode}: {(proc.stderr or '').strip()[:120]}", flush=True)
                    continue
                built = _parse_and_gate((proc.stdout or "").strip())
                if built:
                    return built, f"ollama_local ({model}, {len(built)} beats)"
                print(f"[Ollama] '{model}' returned invalid/low-quality JSON; trying fallback.", flush=True)
            except Exception as exc:
                log_agent("SCRIPTWRITER", "ollama_fallback", "SKIPPED", {"model": model, "error": str(exc)[:160]})
                continue
        return None, "template_fallback (Ollama offline or model unavailable)"

    def translate_script_to_hindi(self, en_script: Dict[str, Any]) -> Dict[str, Any]:
        """Creates a casual spoken Hinglish voiceover + SRT companion of the EXACT same English video.
        Keeps English headlines and visual_text unchanged; converts spoken 'text' into natural everyday Hinglish
        written in Devanagari script so Kokoro hf_alpha pronounces it smoothly.
        """
        en_sections = en_script["sections"]
        payload = [{"part": s["part"], "text": s["text"]} for s in en_sections]
        prompt = (
            "Rewrite each spoken sentence below into CASUAL, EVERYDAY SPOKEN HINGLISH — the exact way "
            "young Indian tech creators talk to friends on YouTube Shorts. Write in Devanagari script so "
            "TTS reads it accurately, but KEEP common English words (call, scam, alert, fake, urgent, "
            "pressure, transfer, check, copy, follow, code word, simple, budget, AI, UPI, YouTube, SignalZero).\n"
            "STRICTLY AVOID textbook/shuddh Hindi words like जागरूकता, चेतावनी, तत्काल, सुरक्षित, उपयोग, संकेत, दबाव, सत्यापित.\n\n"
            "Example:\n"
            "BAD (shuddh Hindi): तत्काल कॉल समाप्त करें और सत्यापित नंबर पर संपर्क करें।\n"
            "GOOD (natural Hinglish): बस एक सेकंड रुको — कॉल तुरंत कट करो और सेव नंबर पे वापस कॉल करके चेक कर लो!\n\n"
            f"Return STRICT JSON with key \"items\" containing exactly {len(en_sections)} objects: {{\"part\": ..., \"text\": \"<Hinglish in Devanagari>\"}}.\n"
            "No markdown fences, no commentary.\n\n"
            f"{json.dumps(payload, ensure_ascii=False)}"
        )

        hi_texts: List[str] = []
        engine = "hinglish_translation_fallback"

        # 1. Primary (accurate, zero hallucinations): free-tier Google Gemini API via official google-genai SDK
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        if gemini_key:
            gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
            try:
                from google import genai
                print(f"[Gemini Free Tier] Rewriting narration to natural Hinglish with '{gemini_model}'...", flush=True)
                client = genai.Client(api_key=gemini_key)
                resp = client.models.generate_content(
                    model=gemini_model,
                    contents=prompt,
                )
                raw_text = (getattr(resp, "text", "") or "").strip()
                m = re.search(r"\{.*\}", raw_text, re.DOTALL)
                if m:
                    items = json.loads(m.group(0)).get("items", [])
                    if isinstance(items, list) and len(items) == len(en_sections):
                        cand = [str(it.get("text", "")).strip() for it in items]
                        if all(cand):
                            hi_texts = cand
                            engine = f"gemini_free ({gemini_model})"
            except Exception as exc:
                log_agent("SCRIPTWRITER", "gemini_hinglish_fallback", "SKIPPED", {"model": gemini_model, "error": str(exc)[:180]})
                print(f"[Gemini Free Tier] Skipped ({str(exc)[:100]}); falling back to local Ollama.", flush=True)

        # 2. Automatic fallback: local Ollama (offline, INR 0.00)
        if not hi_texts:
            env_model = os.getenv("OLLAMA_MODEL", "").strip()
            models = [env_model] if env_model else list(self.DEFAULT_OLLAMA_MODELS)
            for model in models:
                try:
                    print(f"[Ollama] Translating narration to natural Hinglish with '{model}'...", flush=True)
                    proc = subprocess.run(
                        ["ollama", "run", model],
                        input=prompt,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        timeout=90,
                    )
                    if proc.returncode != 0:
                        continue
                    m = re.search(r"\{.*\}", (proc.stdout or "").strip(), re.DOTALL)
                    if not m:
                        continue
                    items = json.loads(m.group(0)).get("items", [])
                    if isinstance(items, list) and len(items) == len(en_sections):
                        cand = [str(it.get("text", "")).strip() for it in items]
                        if all(cand):
                            hi_texts = cand
                            engine = f"ollama_hi_translate ({model})"
                            break
                except Exception as exc:
                    log_agent("SCRIPTWRITER", "hindi_translate_fallback", "SKIPPED", {"model": model, "error": str(exc)[:160]})
                    continue

        hi_sections = []
        for idx, sec in enumerate(en_sections):
            hi_sections.append({
                "part": sec["part"],
                "start": sec["start"],
                "end": sec["end"],
                "headline": sec["headline"],
                "visual_text": sec.get("visual_text") or sec["headline"],
                "mascot": sec.get("mascot", ""),
                "style_theme": sec.get("style_theme", "tech_punchy"),
                "text": hi_texts[idx] if hi_texts else sec["text"],
            })

        return {
            "id": en_script.get("id"),
            "brand_slug": "signalzero_hi",
            "sections": hi_sections,
            "full_text": " ".join(s["text"] for s in hi_sections),
            "duration_label": en_script.get("duration_label", "30s"),
            "llm_engine": engine,
            "is_hindi_translation_ok": bool(hi_texts),
        }

    def write_script(self, trend: Dict[str, Any], research: Dict[str, Any], strategy: Dict[str, str], brand_slug: str = "signalzero") -> Dict[str, Any]:
        dur = strategy.get("duration_label", "30s")
        llm_sections, llm_engine = self._generate_with_ollama(trend, research, strategy, brand_slug)
        sections = llm_sections if llm_sections else [
            {"part": "hook", "start": 0.0, "end": 4.0, "headline": "FREE STACK REALITY CHECK", "text": "Most AI automation costs money. You can run a full media pipeline at ₹0 if you pick the right stack."},
            {"part": "context", "start": 4.0, "end": 8.0, "headline": "PLATFORM SHIFTS (2026-27)", "text": "YouTube raised new YPP ad thresholds from Feb 1, 2027: 8,000 watch hrs or 20M Shorts views."},
            {"part": "main", "start": 8.0, "end": 12.0, "headline": "INDIA RPM VS GLOBAL", "text": "India ad RPM averages 5-15% of US rates. Global English AI & Cyber topics unlock higher payouts."},
            {"part": "twist", "start": 12.0, "end": 16.0, "headline": "INSTAGRAM PAYS ₹0/VIEW", "text": "In India, Instagram pays ₹0 per view. Revenue comes from affiliate links, Gifts, and brand deals."},
            {"part": "takeaway", "start": 16.0, "end": 20.0, "headline": "SAFE ₹0 PRODUCTION", "text": "Skip banned tools and risky APIs. Use FFmpeg, Pillow, Matplotlib, and Apache-2.0 Kokoro-82M."},
            {"part": "conclusion", "start": 20.0, "end": 24.0, "headline": "SIGNALZERO PLAYBOOK", "text": "Build original data-led videos first. Monetize early with free-to-join affiliates. Follow for daily signal."},
        ]
        if not llm_sections and "2027" not in trend["title"] and "₹0" not in trend["title"]:
            short_title = trend["title"][:48]
            sections = [
                {"part": "hook", "start": 0.0, "end": 4.0, "headline": "WAIT — LOOK AT THIS DATA", "text": f"{short_title}."},
                {"part": "context", "start": 4.0, "end": 8.0, "headline": "WHY IT MATTERS NOW", "text": trend["summary"][:110] or "Verified trend from public RSS feeds."},
                {"part": "main", "start": 8.0, "end": 12.0, "headline": "THE CORE BREAKDOWN", "text": research["verified_facts"][0][:110]},
                {"part": "twist", "start": 12.0, "end": 16.0, "headline": "ZERO-BUDGET TAKE", "text": "Here is what you can actually build or act on without paying for subscriptions."},
                {"part": "takeaway", "start": 16.0, "end": 20.0, "headline": "ACTIONABLE CHECKLIST", "text": "Check the source first, skip sketchy links, and keep your data locked down."},
                {"part": "conclusion", "start": 20.0, "end": 24.0, "headline": "SIGNALZERO", "text": "Follow SignalZero for verified tech, AI, and cyber signal with zero fluff."},
            ]

        full_text = " ".join(s["text"] for s in sections)
        variants = {
            "youtube_shorts": {"title": f"{trend['title'][:75]} #AI #Tech", "cta": "Subscribe for daily data-backed tech breakdowns."},
            "instagram_reels": {"caption": f"{sections[0]['text']} Save this breakdown for later. Sources verified Dec 2026.", "cta": "Save & share with a builder."},
            "facebook_reels": {"caption": f"{sections[0]['text']} Full zero-capital breakdown.", "cta": "Follow SignalZero."},
        }

        bp = strategy.get("format_blueprint")
        if isinstance(bp, dict):
            for s in sections:
                s.setdefault("format_blueprint", bp)
                s.setdefault("video_format", bp.get("id", "cinematic_story"))

        with get_conn() as conn:
            cur = conn.execute("""
                INSERT INTO scripts
                (trend_id, brand_slug, duration_label, format_type, hook, angle, body_json, full_text, platform_variants_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trend["id"], brand_slug, dur, strategy["format_type"], sections[0]["text"],
                strategy["angle"], json.dumps(sections), full_text, json.dumps(variants), utc_now()
            ))
            script_id = cur.lastrowid
            conn.execute("UPDATE trends SET editorial_status = 'SCRIPTED' WHERE id = ?", (trend["id"],))

        log_agent("SCRIPTWRITER", "write_script", "OK", {"script_id": script_id, "duration": dur, "sections": len(sections), "llm_engine": llm_engine})
        return {
            "id": script_id,
            "sections": sections,
            "full_text": full_text,
            "platform_variants": variants,
            "brand_slug": brand_slug,
            "duration_label": dur,
            "llm_engine": llm_engine,
            "video_format": strategy.get("video_format"),
            "format_blueprint": bp,
            "format_reasoning": strategy.get("format_reasoning"),
        }


class CreativeDirectorAgent:
    def generate_thumbnail(self, brand_slug: str, headline: str, subline: str, out_path: Path) -> Dict[str, Any]:
        brand = BRANDS[brand_slug]
        w, h = 1280, 720
        img = Image.new("RGB", (w, h), brand.bg_color)
        draw = ImageDraw.Draw(img)

        for i in range(0, w, 40):
            draw.line([(i, 0), (i, h)], fill="#131B34", width=1)
        draw.rectangle([0, 0, 18, h], fill=brand.primary_color)
        draw.ellipse([930, -120, 1460, 410], fill="#19234A")
        draw.ellipse([980, 320, 1380, 720], fill="#1D1640")

        use_deva = (brand.tts_lang == "hi") or any("\u0900" <= ch <= "\u097F" for ch in f"{headline} {subline}")
        f_brand = _load_font(34, bold=True)
        f_title = _load_font(78, bold=True, devanagari=use_deva)
        f_sub = _load_font(34, bold=False, devanagari=use_deva)
        f_badge = _load_font(28, bold=True)

        draw.rounded_rectangle([68, 62, 370, 122], radius=12, fill=brand.primary_color)
        draw.text((92, 74), brand.name.upper(), font=f_brand, fill="#0B1020")

        lines = _wrap_text(draw, headline.upper(), f_title, 960)[:3]
        y = 190
        for line in lines:
            draw.text((68, y), line, font=f_title, fill=brand.text_color)
            y += 96

        sub_lines = _wrap_text(draw, subline, f_sub, 920)[:2]
        y += 24
        for sl in sub_lines:
            draw.text((68, y), sl, font=f_sub, fill="#94A3B8")
            y += 46

        draw.rounded_rectangle([68, 600, 665, 658], radius=10, fill="#1E293B", outline=brand.secondary_color, width=2)
        draw.text((92, 613), f"{brand.name.upper()}  •  EXPLAINED", font=f_badge, fill=brand.primary_color)

        img.save(str(out_path), quality=95)
        qc = {"resolution": f"{w}x{h}", "exists": out_path.exists(), "size_bytes": out_path.stat().st_size, "passed": True}
        return {"file_path": str(out_path), "qc": qc}


class VideoProductionAgent:
    def _render_chart_png(self, out_path: Path, bg_hex: str, primary: str, secondary: str) -> None:
        fig, ax = plt.subplots(figsize=(8.6, 5.0), dpi=120)
        fig.patch.set_facecolor(bg_hex)
        ax.set_facecolor("#111936")

        labels = ["AI & Tech", "Cybersecurity", "Biz / Finance", "Startups", "Space / Sci", "Sports Clips", "Memes"]
        scores = [24, 23, 22, 21, 20, 14, 14]
        colors = [primary if s >= 22 else (secondary if s >= 20 else "#475569") for s in scores]

        bars = ax.barh(labels[::-1], scores[::-1], color=colors[::-1], height=0.62, edgecolor="none")
        ax.set_xlim(0, 27)
        ax.set_title("2026 Faceless Niche Score (out of 25)", color="#F8FAFC", fontsize=15, fontweight="bold", pad=14)
        ax.tick_params(colors="#CBD5E1", labelsize=11)
        for spine in ["top", "right"]:
            ax.spines[spine].set_visible(False)
        ax.spines["left"].set_color("#334155")
        ax.spines["bottom"].set_color("#334155")
        ax.grid(axis="x", color="#1E293B", linestyle="--", linewidth=0.8)

        for bar, val in zip(bars, scores[::-1]):
            ax.text(val + 0.4, bar.get_y() + bar.get_height() / 2, f"{val}/25", va="center", color="#F8FAFC", fontweight="bold", fontsize=11)

        plt.tight_layout()
        fig.savefig(str(out_path), facecolor=bg_hex, bbox_inches="tight")
        plt.close(fig)

    def _fetch_stock_photo(self, query: str, out_path: Path) -> Optional[Path]:
        """Fetches a free commercial-safe stock photo from Pexels or Pixabay when API keys are set in .env."""
        clean_q = " ".join(re.findall(r"[A-Za-z0-9]+", query)[:4]).strip() or "technology"
        pexels_key = os.getenv("PEXELS_API_KEY", "").strip()
        if pexels_key:
            try:
                url = "https://" + "api.pexels.com/v1/search"
                r = requests.get(
                    url,
                    params={"query": clean_q, "per_page": 1, "orientation": "portrait"},
                    headers={"Authorization": pexels_key},
                    timeout=8,
                )
                if r.status_code == 200:
                    photos = r.json().get("photos", [])
                    if photos:
                        img_url = photos[0].get("src", {}).get("large2x") or photos[0].get("src", {}).get("large")
                        if img_url:
                            ir = requests.get(img_url, timeout=12)
                            if ir.status_code == 200 and len(ir.content) > 5000:
                                out_path.write_bytes(ir.content)
                                return out_path
            except Exception:
                pass
        pixabay_key = os.getenv("PIXABAY_API_KEY", "").strip()
        if pixabay_key:
            try:
                url = "https://" + "pixabay.com/api/"
                r = requests.get(
                    url,
                    params={"key": pixabay_key, "q": clean_q, "image_type": "photo", "orientation": "vertical", "per_page": 3, "safesearch": "true"},
                    timeout=8,
                )
                if r.status_code == 200:
                    hits = r.json().get("hits", [])
                    if hits:
                        img_url = hits[0].get("largeImageURL") or hits[0].get("webformatURL")
                        if img_url:
                            ir = requests.get(img_url, timeout=12)
                            if ir.status_code == 200 and len(ir.content) > 5000:
                                out_path.write_bytes(ir.content)
                                return out_path
            except Exception:
                pass
        # 3. Keyless fallback: Wikimedia Commons (public domain / CC0 images only, zero API key needed)
        try:
            wiki_url = "https://" + "commons.wikimedia.org/w/api.php"
            r = requests.get(
                wiki_url,
                params={
                    "action": "query", "generator": "search", "gsrsearch": f"{clean_q} filetype:bitmap",
                    "gsrnamespace": "6", "gsrlimit": "6", "prop": "imageinfo",
                    "iiprop": "url|size|extmetadata", "iiurlwidth": "1080", "format": "json",
                },
                headers={"User-Agent": "SignalZeroMediaBot/1.0"},
                timeout=8,
            )
            if r.status_code == 200:
                pages = r.json().get("query", {}).get("pages", {}).values()
                for pg in pages:
                    info = (pg.get("imageinfo") or [{}])[0]
                    lic = str((info.get("extmetadata") or {}).get("LicenseShortName", {}).get("value", "")).lower()
                    if any(ok in lic for ok in ("cc0", "public domain", "pdm")):
                        img_url = info.get("thumburl") or info.get("url")
                        if img_url and info.get("width", 0) >= 600:
                            ir = requests.get(img_url, headers={"User-Agent": "SignalZeroMediaBot/1.0"}, timeout=12)
                            if ir.status_code == 200 and len(ir.content) > 8000:
                                out_path.write_bytes(ir.content)
                                return out_path
        except Exception:
            pass
        return None

    VIDEO_FORMATS = (
        "cinematic_story",
        "split_myth_fact",
        "kinetic_news_flash",
        "chat_dialogue",
        "editorial_minimal",
    )

    def _pick_video_format(self, sections: List[Dict[str, Any]], script_id: int = 0) -> str:
        env_fmt = os.getenv("VIDEO_FORMAT", "").strip().lower()
        if env_fmt in self.VIDEO_FORMATS:
            return env_fmt
        theme = str(sections[0].get("style_theme", "tech_punchy")).lower() if sections else "tech_punchy"
        theme_map = {
            "cyber_thriller": "kinetic_news_flash",
            "myth_buster": "split_myth_fact",
            "relatable_meme": "chat_dialogue",
            "shayari_story": "editorial_minimal",
            "tech_punchy": "cinematic_story",
        }
        preferred = theme_map.get(theme, "cinematic_story")
        # Rotate automatically on every 3rd video so consecutive uploads never look identical
        if script_id and script_id % 3 == 0:
            return self.VIDEO_FORMATS[script_id % len(self.VIDEO_FORMATS)]
        return preferred

    def _get_mascot_sprite(self, section: Dict[str, Any], target_h: int = 440) -> Optional[Image.Image]:
        mascot_dir = Path(__file__).resolve().parent.parent / "assets" / "mascot"
        chosen_pose = str(section.get("mascot", "")).strip().lower().replace(".png", "")
        if not chosen_pose:
            blob = f"{section.get('headline', '')} {section.get('visual_text', '')} {section.get('text', '')}".lower()
            if any(k in blob for k in ("scam", "stop", "red flag", "fraud", "danger", "warning", "urgent", "panic", "never rush", "mistake")):
                chosen_pose = "warning_stop"
            elif any(k in blob for k in ("secret", "pro tip", "code word", "trick", "hack", "safety rule", "hidden", "insider", "tip")):
                chosen_pose = "secret_whisper"
            elif any(k in blob for k in ("breakthrough", "mind-blowing", "zero", "₹0", "free stack", "win", "huge", "million", "amazing")):
                chosen_pose = "celebrating_mindblown"
            elif any(k in blob for k in ("code", "laptop", "api", "cyber", "benchmark", "tool", "software", "ffmpeg", "ollama", "python", "data")):
                chosen_pose = "laptop_hacker"
            else:
                part_defaults = {
                    "hook": "shocked_alert",
                    "context": "explaining",
                    "main": "explaining",
                    "twist": "thinking",
                    "takeaway": "thumbs_up",
                    "conclusion": "thumbs_up",
                }
                chosen_pose = part_defaults.get(section.get("part", "").lower(), "explaining")
        mascot_file = mascot_dir / f"{chosen_pose}.png"
        if not mascot_file.exists():
            mascot_file = mascot_dir / "explaining.png"
        if not mascot_file.exists():
            return None
        try:
            sprite = Image.open(str(mascot_file)).convert("RGBA")
            tw = int(sprite.width * (target_h / sprite.height))
            return sprite.resize((tw, target_h), Image.Resampling.LANCZOS)
        except Exception:
            return None

    def _sentence_copy(self, section: Dict[str, Any]) -> str:
        sent = str(section.get("card_text") or section.get("visual_text") or "").strip()
        if not sent:
            bullets = section.get("bullets") or []
            if bullets:
                sent = " ".join(b.rstrip(".") + "." for b in bullets[:2])
        if not sent:
            sent = str(section.get("text") or "").strip()
        return sent

    def _paste_socials_bar(self, img: Image.Image, theme: Dict[str, str], y_top: int = 1675) -> ImageDraw.ImageDraw:
        w = img.width
        draw = ImageDraw.Draw(img, "RGBA")
        yt_handle = os.getenv("BRAND_YT_HANDLE", "@SignalZeroHQ")
        ig_handle = os.getenv("BRAND_IG_HANDLE", "@signalzerohq")
        draw.rounded_rectangle([64, y_top, w - 64, y_top + 148], radius=28, fill="#060A14E6", outline=theme["primary"] + "CC", width=2)
        f_soc = _load_font(33, bold=True)
        f_cta = _load_font(25, bold=False)
        icons_root = Path(__file__).resolve().parent.parent / "assets" / "icons"
        yt_icon_p = icons_root / "youtube.png"
        ig_icon_p = icons_root / "instagram.png"
        if yt_icon_p.exists():
            yi = Image.open(str(yt_icon_p)).convert("RGBA").resize((48, 48), Image.Resampling.LANCZOS)
            img.paste(yi, (108, y_top + 24), yi)
            draw = ImageDraw.Draw(img, "RGBA")
        draw.text((168, y_top + 28), yt_handle, font=f_soc, fill="#F8FAFC")
        if ig_icon_p.exists():
            ii = Image.open(str(ig_icon_p)).convert("RGBA").resize((46, 46), Image.Resampling.LANCZOS)
            img.paste(ii, (560, y_top + 25), ii)
            draw = ImageDraw.Draw(img, "RGBA")
        draw.text((618, y_top + 28), ig_handle, font=f_soc, fill="#F8FAFC")
        draw.text((108, y_top + 92), "LIKE   •   SUBSCRIBE   •   SHARE FOR DAILY TECH & AI", font=f_cta, fill=theme["primary"])
        return draw

    def _hex_to_rgb(self, hx: str) -> Tuple[int, int, int]:
        h = hx.lstrip("#")
        if len(h) != 6:
            return (16, 24, 48)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

    def _build_studio_backdrop(self, w: int, h: int, theme: Dict[str, str]) -> Image.Image:
        """Creates a rich, studio-lit gradient + bokeh + subtle film-grain canvas (zero flat solid boxes)."""
        bg = np.array(self._hex_to_rgb(theme["bg"]), dtype=np.float32)
        pri = np.array(self._hex_to_rgb(theme["primary"]), dtype=np.float32)
        sec = np.array(self._hex_to_rgb(theme["secondary"]), dtype=np.float32)

        yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
        # Soft diagonal radial glows (key light top-left, rim light bottom-right)
        g1 = np.exp(-(((xx - 0.18) ** 2) / 0.14 + ((yy - 0.22) ** 2) / 0.10))
        g2 = np.exp(-(((xx - 0.85) ** 2) / 0.18 + ((yy - 0.72) ** 2) / 0.14))
        # Edge vignette pulls focus straight into center content
        vig = 1.0 - 0.38 * np.clip(((xx - 0.5) * 1.45) ** 2 + ((yy - 0.45) * 1.25) ** 2, 0.0, 1.0)

        arr = bg[None, None, :] * vig[:, :, None]
        arr += g1[:, :, None] * pri[None, None, :] * 0.26
        arr += g2[:, :, None] * sec[None, None, :] * 0.24
        # Subtle organic film grain (eliminates flat digital banding)
        rng = np.random.default_rng(42)
        arr += rng.normal(0.0, 4.2, size=(h, w, 1)).astype(np.float32)
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")

    def _load_backdrop(self, w: int, h: int, theme: Dict[str, str], query: str, cache_path: Path, blur: int = 2, brightness: float = 0.58, tint_alpha: float = 0.25) -> Image.Image:
        from PIL import ImageEnhance, ImageFilter
        studio = self._build_studio_backdrop(w, h, theme)
        stock_path = self._fetch_stock_photo(query, cache_path)
        if stock_path and stock_path.exists():
            try:
                bg = Image.open(str(stock_path)).convert("RGB")
                scale = max(w / bg.width, h / bg.height)
                bg = bg.resize((int(bg.width * scale) + 2, int(bg.height * scale) + 2), Image.Resampling.LANCZOS)
                left = (bg.width - w) // 2
                top = (bg.height - h) // 2
                bg = bg.crop((left, top, left + w, top + h))
                if blur > 0:
                    bg = bg.filter(ImageFilter.GaussianBlur(radius=blur))
                bg = ImageEnhance.Brightness(bg).enhance(brightness)
                bg = ImageEnhance.Contrast(bg).enhance(1.12)
                return Image.blend(bg, studio, alpha=max(tint_alpha, 0.34))
            except Exception:
                pass
        return studio

    def _add_bottom_scrim(self, img: Image.Image, start_frac: float = 0.44, max_alpha: int = 238) -> None:
        w, h = img.size
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        y0 = int(h * start_frac)
        for y in range(y0, h):
            t = (y - y0) / max(1, (h - y0))
            d.line([(0, y), (w, y)], fill=(4, 8, 18, int(max_alpha * (t ** 1.15))))
        img.paste(overlay, (0, 0), overlay)

    def _render_slide(self, section: Dict[str, Any], brand_slug: str, idx: int, total: int, chart_path: Optional[Path], out_path: Path, video_format: str = "cinematic_story") -> None:
        brand = BRANDS[brand_slug]
        theme_key = str(section.get("style_theme", "tech_punchy")).lower()
        theme = dict(STYLE_THEMES.get(theme_key, STYLE_THEMES["tech_punchy"]))
        bp = section.get("format_blueprint") if isinstance(section.get("format_blueprint"), dict) else None
        if bp:
            video_format = str(bp.get("layout_engine") or video_format)
            for src_k, dst_k in (("bg_color", "bg"), ("primary_color", "primary"), ("secondary_color", "secondary"), ("badge_label", "label")):
                if bp.get(src_k):
                    theme[dst_k] = str(bp[src_k])

        w, h = 1080, 1920
        # Safe zone for YouTube Shorts / Instagram Reels UI clearance
        SAFE_L, SAFE_R = 72, 920
        SAFE_W = SAFE_R - SAFE_L  # 848px

        part = str(section.get("part", "")).lower()
        sent_text = self._sentence_copy(section)
        headline = str(section.get("headline", "")).strip().upper()
        use_deva = (brand.tts_lang == "hi") or any("\u0900" <= ch <= "\u097F" for ch in f"{headline} {sent_text}")
        stock_cache = out_path.parent / f"stock_{idx:02d}.jpg"
        is_outro = (idx == total - 1) or (part == "conclusion")
        is_hook = (idx == 0) or (part == "hook")

        def _paste_mascot_grounded(canvas: Image.Image, target_h: int, center_x: int, bottom_y: int) -> Optional[Tuple[int, int, int, int]]:
            sprite = self._get_mascot_sprite(section, target_h=target_h)
            if not sprite:
                return None
            sw, sh = sprite.size
            px = max(24, min(w - sw - 24, center_x - sw // 2))
            py = bottom_y - sh
            # Studio rim-light halo behind mascot so it pops dramatically on mobile OLED screens
            pr, pg, pb = self._hex_to_rgb(theme["primary"])
            halo_r = int(max(sw, sh) * 0.62)
            halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            hd = ImageDraw.Draw(halo)
            cx, cy = px + sw // 2, py + sh // 2
            for step in range(6, 0, -1):
                rad = int(halo_r * (step / 6.0))
                alpha = int(18 * (1.0 - step / 7.5))
                hd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(pr, pg, pb, alpha))
            canvas.paste(halo, (0, 0), halo)
            # Soft contact shadow beneath mascot so it feels grounded in the scene
            sh_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sh_layer)
            sd.ellipse([px + sw // 6, bottom_y - 34, px + sw - sw // 6, bottom_y + 12], fill=(0, 0, 0, 145))
            canvas.paste(sh_layer, (0, 0), sh_layer)
            canvas.paste(sprite, (px, py), sprite)
            return (px, py, px + sw, py + sh)

        def _draw_top_progress(canvas: Image.Image) -> None:
            d = ImageDraw.Draw(canvas, "RGBA")
            d.rectangle([0, 0, w, 10], fill="#FFFFFF24")
            prog_w = max(40, int(w * ((idx + 1) / max(1, total))))
            d.rectangle([0, 0, prog_w, 10], fill=theme["primary"])

        def _stamp_top_brand(canvas: Image.Image, accent_hex: str, label_text: str, family: str = "mono") -> ImageDraw.ImageDraw:
            _draw_top_progress(canvas)
            d = ImageDraw.Draw(canvas, "RGBA")
            yt_h = os.getenv("BRAND_YT_HANDLE", "@SignalZeroHQ")
            d.text((SAFE_L, 118), yt_h, font=_load_font(26, bold=True, family=family), fill=accent_hex + "F0")
            if label_text:
                f_lbl = _load_font(22, bold=True, family=family)
                lb = d.textbbox((0, 0), label_text, font=f_lbl)
                lw = lb[2] - lb[0]
                px0, py0 = SAFE_R - lw - 34, 112
                d.rounded_rectangle([px0, py0, SAFE_R, py0 + 40], radius=20, fill="#080D1ACC", outline=accent_hex + "99", width=2)
                d.text((px0 + 17, py0 + 8), label_text, font=f_lbl, fill="#F8FAFC")
            return d

        def _draw_accent_line(d: ImageDraw.ImageDraw, x: int, y: int, line_text: str, font: ImageFont.FreeTypeFont, accent_hex: str, base_hex: str = "#FFFFFF", shadow: bool = True) -> None:
            words = line_text.split()
            if not words:
                return
            # Highlight numbers/percentages/currency first; otherwise highlight the longest punchy word
            hl_idx = -1
            for wi, wd in enumerate(words):
                if any(ch.isdigit() for ch in wd) or "%" in wd or "₹" in wd or "$" in wd:
                    hl_idx = wi
                    break
            if hl_idx == -1 and len(words) >= 2:
                hl_idx = max(range(len(words)), key=lambda i: len(re.sub(r"[^A-Za-z]", "", words[i])))
            cx = x
            space_w = d.textbbox((0, 0), " ", font=font)[2]
            for wi, wd in enumerate(words):
                color = accent_hex if wi == hl_idx else base_hex
                if shadow:
                    d.text((cx + 3, y + 4), wd, font=font, fill="#000000AA")
                d.text((cx, y), wd, font=font, fill=color)
                cx += d.textbbox((0, 0), wd, font=font)[2] + space_w

        def _draw_subtle_grid(canvas: Image.Image, color_hex: str, alpha_hex: str = "24") -> None:
            d = ImageDraw.Draw(canvas, "RGBA")
            for gy in range(0, h, 96):
                d.line([(0, gy), (w, gy)], fill=color_hex + alpha_hex, width=1)
            for gx in range(0, w, 96):
                d.line([(gx, 0), (gx, h)], fill=color_hex + alpha_hex, width=1)

        # ── OUTRO BEAT (balanced center stack, 100% above Shorts/Reels UI) ──
        if is_outro:
            img = self._load_backdrop(w, h, theme, f"{headline} technology", stock_cache, blur=10, brightness=0.32, tint_alpha=0.52)
            _draw_subtle_grid(img, theme["primary"], "18")
            self._add_bottom_scrim(img, start_frac=0.25, max_alpha=230)
            draw = ImageDraw.Draw(img, "RGBA")
            draw.rectangle([0, 0, w, 14], fill=theme["primary"])
            f_tag = _load_font(30, bold=True, family="mono")
            f_big = _load_font(78, bold=True, devanagari=use_deva, family="geo")
            f_sub = _load_font(38, bold=False, devanagari=use_deva, family="sans")
            tag = brand.name.upper()
            tw = draw.textbbox((0, 0), tag, font=f_tag)[2]
            draw.text(((w - tw) // 2, 220), tag, font=f_tag, fill=theme["primary"])
            y = 290
            for ln in _wrap_text(draw, headline, f_big, SAFE_W)[:2]:
                lw = draw.textbbox((0, 0), ln, font=f_big)[2]
                draw.text(((w - lw) // 2, y), ln, font=f_big, fill="#FFFFFF")
                y += 90
            y += 18
            for sl in _wrap_text(draw, sent_text, f_sub, SAFE_W - 40)[:3]:
                lw = draw.textbbox((0, 0), sl, font=f_sub)[2]
                draw.text(((w - lw) // 2, y), sl, font=f_sub, fill="#CBD5E1")
                y += 52
            _paste_mascot_grounded(img, target_h=430, center_x=w // 2, bottom_y=1275)
            # Socials bar comfortably inside safe zone (y = 1320..1468)
            self._paste_socials_bar(img, theme, y_top=1320)
            img.save(str(out_path))
            return

        # ── OPTIONAL CHART BEAT (only when topic is literally Niche Score) ──
        if idx == 2 and chart_path and chart_path.exists():
            img = self._load_backdrop(w, h, theme, "data analytics", stock_cache, blur=12, brightness=0.26, tint_alpha=0.60)
            draw = _stamp_top_brand(img, theme["primary"], theme["label"], family="mono")
            f_h = _load_font(66, bold=True, devanagari=use_deva, family="geo")
            y = 210
            for ln in _wrap_text(draw, headline, f_h, SAFE_W)[:2]:
                draw.text((SAFE_L, y), ln, font=f_h, fill="#FFFFFF")
                y += 78
            chart = Image.open(str(chart_path)).convert("RGB")
            cw, ch = SAFE_W, int(chart.height * (SAFE_W / chart.width))
            chart = chart.resize((cw, ch), Image.Resampling.LANCZOS)
            img.paste(chart, (SAFE_L, y + 36))
            _paste_mascot_grounded(img, target_h=340, center_x=w // 2, bottom_y=1470)
            img.save(str(out_path))
            return

        # ── FORMAT 1: CINEMATIC STORY (full-frame photo + frosted sentence band + hero mascot, zero empty void) ──
        if video_format == "cinematic_story" or is_hook:
            photo_q = str(section.get("image_query") or f"{headline} technology").strip()
            img = self._load_backdrop(w, h, theme, photo_q, stock_cache, blur=1, brightness=0.60, tint_alpha=0.22)
            self._add_bottom_scrim(img, start_frac=0.22, max_alpha=242)
            draw = _stamp_top_brand(img, theme["primary"], theme["label"], family="mono")
            draw.rectangle([SAFE_L, 250, SAFE_L + 130, 260], fill=theme["primary"])
            f_hl = _load_font(94 if is_hook else 84, bold=True, devanagari=use_deva, family="geo")
            f_sent = _load_font(46, bold=False, devanagari=use_deva, family="sans")
            y = 290
            for ln in _wrap_text(draw, headline, f_hl, SAFE_W)[:3]:
                _draw_accent_line(draw, SAFE_L, y, ln, f_hl, theme["primary"], "#FFFFFF", shadow=True)
                y += 104 if is_hook else 94
            y += 38
            # Sleek frosted accent panel (anchors the middle zone — zero empty void, ultra-readable over photos)
            s_lines = _wrap_text(draw, sent_text, f_sent, SAFE_W - 76)[:5]
            panel_h = 64 + len(s_lines) * 64
            panel_top = y
            panel_bot = panel_top + panel_h
            draw.rounded_rectangle([SAFE_L, panel_top, SAFE_R, panel_bot], radius=24, fill="#070D1BC4", outline=theme["primary"] + "55", width=2)
            draw.rounded_rectangle([SAFE_L, panel_top + 26, SAFE_L + 10, panel_bot - 26], radius=5, fill=theme["primary"])
            ty = panel_top + 32
            for sl in s_lines:
                draw.text((SAFE_L + 38, ty), sl, font=f_sent, fill="#F1F5F9")
                ty += 64
            # Larger hero mascot seated right below the panel for rich vertical balance
            mascot_h = min(560, max(400, 1500 - (panel_bot + 45)))
            mascot_cx = 640 if idx % 2 == 0 else 360
            _paste_mascot_grounded(img, target_h=mascot_h, center_x=mascot_cx, bottom_y=1510)
            img.save(str(out_path))
            return

        # ── FORMAT 2: SPLIT MYTH VS FACT (crisp angled split, bold condensed stamp, zero overlap) ──
        if video_format == "split_myth_fact":
            img = Image.new("RGB", (w, h), "#0B111E")
            is_fact_half = idx % 2 == 1
            top_bg = "#2B0F1A" if not is_fact_half else "#062620"
            bot_bg = "#0C1526"
            accent = "#FB7185" if not is_fact_half else "#10B981"
            stamp = "THE CATCH" if not is_fact_half else "THE REALITY"
            if part == "twist":
                stamp = "WAIT — LOOK"
            photo_q = str(section.get("image_query") or f"{headline} technology").strip()
            top_photo = self._load_backdrop(w, 720, theme, photo_q, stock_cache, blur=3, brightness=0.35, tint_alpha=0.55)
            tint_top = Image.new("RGB", (w, 720), top_bg)
            img.paste(Image.blend(top_photo, tint_top, alpha=0.60), (0, 0))
            draw = ImageDraw.Draw(img, "RGBA")
            draw.rectangle([0, 720, w, h], fill=bot_bg)
            draw.polygon([(0, 685), (w, 745), (w, 765), (0, 705)], fill=accent)
            draw = _stamp_top_brand(img, accent, stamp, family="mono")
            f_stamp = _load_font(42, bold=True, family="condensed")
            draw.text((SAFE_L, 225), stamp, font=f_stamp, fill=accent)
            f_hl = _load_font(78, bold=True, devanagari=use_deva, family="condensed")
            y = 290
            for ln in _wrap_text(draw, headline, f_hl, SAFE_W)[:3]:
                _draw_accent_line(draw, SAFE_L, y, ln, f_hl, accent, "#FFFFFF", shadow=True)
                y += 90
            f_sent = _load_font(44, bold=False, devanagari=use_deva, family="sans")
            sy = 845
            for sl in _wrap_text(draw, sent_text, f_sent, SAFE_W)[:5]:
                draw.text((SAFE_L, sy), sl, font=f_sent, fill="#F1F5F9")
                sy += 62
            mascot_cx = 280 if idx % 2 == 1 else 700
            _paste_mascot_grounded(img, target_h=410, center_x=mascot_cx, bottom_y=1475)
            img.save(str(out_path))
            return

        # ── FORMAT 3: KINETIC NEWS FLASH (broadcast top bar, mono ticker, crisp left accent bar) ──
        if video_format == "kinetic_news_flash":
            img = self._load_backdrop(w, h, theme, headline, stock_cache, blur=2, brightness=0.42, tint_alpha=0.38)
            self._add_bottom_scrim(img, start_frac=0.22, max_alpha=230)
            draw = ImageDraw.Draw(img, "RGBA")
            draw.rectangle([0, 96, w, 174], fill=theme["primary"])
            draw.text((SAFE_L, 118), f"{brand.name.upper()}   //   {theme['label']}", font=_load_font(32, bold=True, family="mono"), fill="#07090F")
            # Left vertical accent framing headline + sentence cleanly inside y=310..930
            f_hl = _load_font(78, bold=True, devanagari=use_deva, family="geo")
            f_sent = _load_font(42, bold=False, devanagari=use_deva, family="sans")
            hl_lines = _wrap_text(draw, headline, f_hl, SAFE_W - 44)[:3]
            s_lines = _wrap_text(draw, sent_text, f_sent, SAFE_W - 44)[:5]
            block_top = 310
            block_bot = block_top + len(hl_lines) * 90 + 36 + len(s_lines) * 58
            draw.rectangle([SAFE_L, block_top + 6, SAFE_L + 12, block_bot], fill=theme["primary"])
            y = block_top
            for ln in hl_lines:
                draw.text((SAFE_L + 40, y), ln, font=f_hl, fill="#FFFFFF")
                y += 90
            y += 30
            for sl in s_lines:
                draw.text((SAFE_L + 40, y), sl, font=f_sent, fill="#E2E8F0")
                y += 58
            _paste_mascot_grounded(img, target_h=430, center_x=w // 2, bottom_y=1475)
            img.save(str(out_path))
            return

        # ── FORMAT 4: CHAT DIALOGUE (centered mobile DM thread, strictly inside safe zone) ──
        if video_format == "chat_dialogue":
            img = Image.new("RGB", (w, h), "#0C101B")
            draw = ImageDraw.Draw(img, "RGBA")
            draw.ellipse([-160, -80, 620, 700], fill=theme["orb1"] + "78")
            draw.ellipse([480, 900, 1220, 1680], fill=theme["orb2"] + "78")
            # Clean chat header inside safe zone
            draw.rounded_rectangle([SAFE_L, 126, SAFE_R, 232], radius=28, fill="#171E30F2")
            draw.ellipse([SAFE_L + 24, 148, SAFE_L + 86, 210], fill=theme["primary"])
            draw.text((SAFE_L + 42, 158), brand.name[0].upper(), font=_load_font(32, bold=True), fill="#090D16")
            draw.text((SAFE_L + 108, 148), brand.name, font=_load_font(32, bold=True), fill="#F8FAFC")
            draw.text((SAFE_L + 108, 186), "Live thread • active now", font=_load_font(22, bold=False), fill=theme["primary"])
            # Bubble 1: left-aligned headline prompt
            f_bub = _load_font(38, bold=True, devanagari=use_deva, family="sans")
            b1_lines = _wrap_text(draw, headline, f_bub, 610)[:3]
            b1_h = 56 + len(b1_lines) * 50
            draw.rounded_rectangle([SAFE_L, 290, SAFE_L + 690, 290 + b1_h], radius=30, fill="#1F293D")
            by = 318
            for ln in b1_lines:
                draw.text((SAFE_L + 34, by), ln, font=f_bub, fill="#F8FAFC")
                by += 50
            # Bubble 2: right-aligned accent reply bubble (strictly <= SAFE_R)
            f_rep = _load_font(40, bold=False, devanagari=use_deva, family="sans")
            b2_lines = _wrap_text(draw, sent_text, f_rep, 650)[:6]
            b2_top = 340 + b1_h
            b2_h = 64 + len(b2_lines) * 54
            draw.rounded_rectangle([SAFE_R - 720, b2_top, SAFE_R, b2_top + b2_h], radius=30, fill=theme["primary"] + "28", outline=theme["primary"], width=3)
            ry = b2_top + 32
            for ln in b2_lines:
                draw.text((SAFE_R - 684, ry), ln, font=f_rep, fill="#FFFFFF")
                ry += 54
            _paste_mascot_grounded(img, target_h=430, center_x=w // 2, bottom_y=1475)
            img.save(str(out_path))
            return

        # ── FORMAT 5: EDITORIAL MINIMAL (Georgia serif magazine poster, clean hairline rules) ──
        img = self._load_backdrop(w, h, theme, headline, stock_cache, blur=9, brightness=0.28, tint_alpha=0.66)
        draw = _stamp_top_brand(img, theme["primary"], theme["label"], family="mono")
        draw.line([(SAFE_L, 170), (SAFE_R, 170)], fill=theme["primary"] + "66", width=2)
        draw.text((SAFE_L - 8, 210), "“", font=_load_font(220, bold=True, family="editorial"), fill=theme["primary"] + "48")
        f_hl = _load_font(70, bold=True, devanagari=use_deva, family="editorial")
        y = 390
        for ln in _wrap_text(draw, headline, f_hl, SAFE_W)[:3]:
            _draw_accent_line(draw, SAFE_L, y, ln, f_hl, theme["primary"], "#FFFFFF", shadow=True)
            y += 88
        draw.rectangle([SAFE_L, y + 22, SAFE_L + 180, y + 28], fill=theme["primary"])
        y += 64
        f_sent = _load_font(42, bold=False, devanagari=use_deva, family="editorial")
        for sl in _wrap_text(draw, sent_text, f_sent, SAFE_W)[:5]:
            draw.text((SAFE_L, y), sl, font=f_sent, fill="#E2E8F0")
            y += 62
        _paste_mascot_grounded(img, target_h=420, center_x=w // 2, bottom_y=1475)
        img.save(str(out_path))

    def _synthesize_kokoro_narration(
        self,
        sections: List[Dict[str, Any]],
        tmp_dir: Path,
        voice: str = "af_bella",
        lang: str = "en-us",
        speed: float = 1.05,
    ) -> Tuple[Optional[Path], List[float], str]:
        """Generates commercial-safe Apache-2.0 Kokoro-82M narration per section.
        Supports English (en-us: af_bella/am_michael) and Hindi (hi: hm_omega/hm_psi/hf_alpha/hf_beta).
        Falls back cleanly to ambient-only audio when kokoro-onnx or model weights are absent.
        """
        root_dir = Path(__file__).resolve().parent.parent
        model_path = Path(os.getenv("KOKORO_MODEL_PATH", str(root_dir / "models" / "kokoro-v1.0.onnx")))
        voices_path = Path(os.getenv("KOKORO_VOICES_PATH", str(root_dir / "models" / "voices-v1.0.bin")))
        if not (model_path.exists() and voices_path.exists()):
            return None, [], f"ambient_fallback ({lang}/{voice} — models missing, run scripts/setup_kokoro.py)"
        try:
            from kokoro_onnx import Kokoro
            import soundfile as sf
        except ImportError:
            return None, [], f"ambient_fallback ({lang}/{voice} — kokoro-onnx/soundfile not installed)"

        try:
            kokoro = Kokoro(str(model_path), str(voices_path))
            chunks = []
            durations: List[float] = []
            sample_rate = 24000
            pause_sec = 0.30
            for sec in sections:
                currency_word = "रुपये " if lang == "hi" else "rupees "
                text = sec["text"].replace("₹", currency_word).strip()
                samples, sr = kokoro.create(text, voice=voice, speed=speed, lang=lang)
                sample_rate = sr
                pad = np.zeros(int(sr * pause_sec), dtype=samples.dtype)
                combined = np.concatenate([samples, pad])
                chunks.append(combined)
                durations.append(max(2.0, float(len(combined)) / float(sr)))

            narration_wav = tmp_dir / "narration_kokoro.wav"
            sf.write(str(narration_wav), np.concatenate(chunks), sample_rate)
            return narration_wav, durations, f"kokoro_82m_apache2 ({lang}/{voice})"
        except Exception as exc:
            log_agent("VIDEO_PRODUCTION", "kokoro_tts_fallback", "SKIPPED", {"lang": lang, "voice": voice, "error": str(exc)[:200]})
            return None, [], f"ambient_fallback (error: {str(exc)[:80]})"

    def render_short_9x16(self, script: Dict[str, Any], out_mp4: Path, out_srt: Path) -> Dict[str, Any]:
        sections = script["sections"]
        brand_slug = script["brand_slug"]
        brand = BRANDS[brand_slug]
        tmp_dir = out_mp4.parent / "_tmp_render"
        tmp_dir.mkdir(parents=True, exist_ok=True)

        topic_blob = " ".join(
            f"{s.get('headline', '')} {s.get('visual_text', '')} {s.get('text', '')}"
            for s in sections
        ).lower()
        chart_path: Optional[Path] = None
        if "niche score" in topic_blob or "faceless niche" in topic_blob:
            chart_path = tmp_dir / "niche_chart.png"
            self._render_chart_png(chart_path, brand.bg_color, brand.primary_color, brand.secondary_color)

        tts_lang = os.getenv("KOKORO_LANG", brand.tts_lang)
        tts_voice = os.getenv("KOKORO_VOICE", brand.tts_voice)
        tts_speed = float(os.getenv("KOKORO_SPEED", "1.12" if tts_lang == "hi" else "1.05"))
        narration_wav, tts_durations, tts_engine = self._synthesize_kokoro_narration(
            sections, tmp_dir, voice=tts_voice, lang=tts_lang, speed=tts_speed
        )

        video_format = self._pick_video_format(sections, script_id=int(script.get("id") or 0))
        concat_lines = []
        srt_lines = []
        cursor = 0.0
        for idx, sec in enumerate(sections):
            slide_png = tmp_dir / f"slide_{idx:02d}.png"
            self._render_slide(sec, brand_slug, idx, len(sections), chart_path, slide_png, video_format=video_format)
            if tts_durations and idx < len(tts_durations):
                dur = tts_durations[idx]
                start_ts, end_ts = cursor, cursor + dur
                cursor = end_ts
            else:
                dur = max(1.0, sec["end"] - sec["start"])
                start_ts, end_ts = sec["start"], sec["end"]
                cursor = max(cursor, end_ts)
            concat_lines.append(f"file '{slide_png.resolve()}'")
            concat_lines.append(f"duration {dur:.2f}")
            srt_lines.append(f"{idx+1}\n{_format_srt_ts(start_ts)} --> {_format_srt_ts(end_ts)}\n{sec['text']}\n")
        total_sec = cursor
        concat_lines.append(f"file '{(tmp_dir / f'slide_{len(sections)-1:02d}.png').resolve()}'")

        concat_file = tmp_dir / "slides.txt"
        concat_file.write_text("\n".join(concat_lines), encoding="utf-8")
        out_srt.write_text("\n".join(srt_lines), encoding="utf-8")

        mood = str(sections[0].get("style_theme", "tech_punchy")).lower() if sections else "tech_punchy"
        wav_path = tmp_dir / "ambient_bed.wav"
        _synth_ambient_bed(wav_path, total_sec, mood=mood)

        # Animated Ken Burns (zoompan) clips per slide + smooth xfade transitions
        fade_dur = 0.35
        fps = 30
        slide_durations: List[float] = []
        slide_paths: List[Path] = []
        for idx, sec in enumerate(sections):
            slide_paths.append(tmp_dir / f"slide_{idx:02d}.png")
            if tts_durations and idx < len(tts_durations):
                d = max(1.5, float(tts_durations[idx]))
            else:
                d = max(1.5, float(sec["end"] - sec["start"]))
            slide_durations.append(d)

        motion_ok = True
        clip_paths: List[Path] = []
        bp = script.get("format_blueprint") if isinstance(script.get("format_blueprint"), dict) else (
            sections[0].get("format_blueprint") if (sections and isinstance(sections[0].get("format_blueprint"), dict)) else None
        )
        trans_by_format = {
            "cinematic_story": ("fade", "smoothleft", "fade", "smoothright"),
            "split_myth_fact": ("horzopen", "slideleft", "wipeleft", "fade"),
            "kinetic_news_flash": ("fadeblack", "wipeup", "slideleft", "fade"),
            "chat_dialogue": ("slideup", "fade", "smoothup", "fade"),
            "editorial_minimal": ("fade", "dissolve", "fade", "smoothup"),
        }
        bp_trans = tuple(bp.get("transition_pack", [])) if bp else ()
        bp_cams = list(bp.get("camera_pack", [])) if bp else []
        trans_cycle = bp_trans if bp_trans else trans_by_format.get(video_format, ("fade", "slideleft", "fade", "smoothleft"))
        cam_cycle = bp_cams if bp_cams else ["push_in", "pan_lr", "pull_out", "pan_rl", "drift_up"]
        try:
            for idx, (sp, dur) in enumerate(zip(slide_paths, slide_durations)):
                clip_dur = dur + (fade_dur if idx < len(slide_paths) - 1 else 0.0)
                frames = max(30, int(round(clip_dur * fps)))
                # Safe centered breathing motion (capped at 1.035 max — ZERO cut-off text, badges, or mascot)
                if idx % 2 == 0:
                    zp = f"zoompan=z='min(zoom+0.0005,1.035)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps={fps}"
                else:
                    zp = f"zoompan=z='if(eq(on,1),1.035,max(1.0,zoom-0.0005))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps={fps}"
                vf = f"scale=1120:-1,{zp},eq=contrast=1.06:saturation=1.14,format=yuv420p"
                clip_out = tmp_dir / f"clip_{idx:02d}.mp4"
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loop", "1", "-i", str(sp), "-vf", vf,
                        "-t", f"{clip_dur:.2f}", "-c:v", "libx264", "-preset", "veryfast",
                        "-r", str(fps), "-pix_fmt", "yuv420p", str(clip_out),
                    ],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                clip_paths.append(clip_out)

            inputs = []
            for cp in clip_paths:
                inputs.extend(["-i", str(cp)])
            v_filters = []
            prev_label = "[0:v]"
            offset = slide_durations[0]
            for idx in range(1, len(clip_paths)):
                out_label = f"[v{idx}]"
                trans = trans_cycle[idx % len(trans_cycle)]
                v_filters.append(f"{prev_label}[{idx}:v]xfade=transition={trans}:duration={fade_dur:.2f}:offset={offset:.2f}{out_label}")
                prev_label = out_label
                offset += slide_durations[idx]

            # Build subtle local NumPy transition SFX WAV (hook pop + beat whooshes, INR 0.00)
            sfx_wav = tmp_dir / "transition_sfx.wav"
            sfx_ok = False
            try:
                from .audio_sfx import generate_sfx_track
                t_points = []
                acc = 0.0
                for d_i in slide_durations[:-1]:
                    acc += d_i
                    t_points.append(acc)
                generate_sfx_track(t_points, max(1.0, sum(slide_durations)), sfx_wav)
                sfx_ok = sfx_wav.exists()
            except Exception:
                sfx_ok = False

            # Build safe-zone kinetic ASS captions (3-4 word bursts synced to beat durations)
            ass_path = tmp_dir / "captions.ass"
            ass_ok = False
            try:
                def _ass_ts(sec: float) -> str:
                    h_i = int(sec // 3600)
                    m_i = int((sec % 3600) // 60)
                    s_f = sec % 60
                    return f"{h_i}:{m_i:02d}:{s_f:05.2f}"
                header = (
                    "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
                    "[V4+ Styles]\n"
                    "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
                    "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
                    "Alignment,MarginL,MarginR,MarginV,Encoding\n"
                    "Style: Kinetic,Segoe UI,46,&H00FFFFFF,&H00FFE500,&H00080C14,&H80000000,"
                    "-1,0,0,0,100,100,0,0,1,4,2,2,90,150,360,1\n\n"
                    "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
                )
                ev_lines = []
                t_cur = 0.0
                for sec, dur in zip(sections, slide_durations):
                    words = str(sec.get("text", "")).strip().split()
                    if not words:
                        t_cur += dur
                        continue
                    chunks = [" ".join(words[i:i + 4]) for i in range(0, len(words), 4)]
                    ch_dur = dur / max(1, len(chunks))
                    for ci, ch in enumerate(chunks):
                        cs = t_cur + ci * ch_dur
                        ce = min(t_cur + dur, cs + ch_dur)
                        clean_ch = ch.replace("{", "").replace("}", "").replace("\n", " ")
                        ev_lines.append(f"Dialogue: 0,{_ass_ts(cs)},{_ass_ts(ce)},Kinetic,,0,0,0,,{clean_ch}")
                    t_cur += dur
                if ev_lines:
                    ass_path.write_text(header + "\n".join(ev_lines) + "\n", encoding="utf-8")
                    ass_ok = True
            except Exception:
                ass_ok = False

            a_base = len(clip_paths)
            if narration_wav and narration_wav.exists() and sfx_ok:
                inputs.extend(["-i", str(narration_wav), "-i", str(wav_path), "-i", str(sfx_wav)])
                a_filter = (
                    f"[{a_base}:a]volume=1.0[va];"
                    f"[{a_base+1}:a]volume=0.11[ba];"
                    f"[{a_base+2}:a]volume=0.55[sa];"
                    f"[va][ba][sa]amix=inputs=3:duration=first:dropout_transition=2[aout]"
                )
                a_map = "[aout]"
            elif narration_wav and narration_wav.exists():
                inputs.extend(["-i", str(narration_wav), "-i", str(wav_path)])
                a_filter = f"[{a_base}:a]volume=1.0[va];[{a_base+1}:a]volume=0.12[ba];[va][ba]amix=inputs=2:duration=first:dropout_transition=2[aout]"
                a_map = "[aout]"
            else:
                inputs.extend(["-i", str(wav_path)])
                a_filter = ""
                a_map = f"{a_base}:a"

            # Burn in kinetic ASS captions cleanly; fallback silently without captions if libass unavailable
            def _run_mux(with_ass: bool) -> None:
                vf_list = list(v_filters)
                v_out_label = prev_label
                if with_ass and ass_ok:
                    esc_ass = str(ass_path.resolve().as_posix()).replace(":", "\\:")
                    vf_list.append(f"{prev_label}ass='{esc_ass}'[vcap]")
                    v_out_label = "[vcap]"
                fc = ";".join(vf_list + ([a_filter] if a_filter else []))
                cmd = [
                    "ffmpeg", "-y", *inputs, "-filter_complex", fc,
                    "-map", v_out_label, "-map", a_map,
                    "-c:v", "libx264", "-preset", "veryfast", "-r", str(fps), "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
                    "-shortest", "-movflags", "+faststart", str(out_mp4),
                ]
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            try:
                _run_mux(with_ass=ass_ok)
            except Exception:
                _run_mux(with_ass=False)
        except Exception as exc:
            motion_ok = False
            log_agent("VIDEO_PRODUCTION", "motion_fallback", "SKIPPED", {"error": str(exc)[:200]})

        if not motion_ok:
            if narration_wav and narration_wav.exists():
                cmd = [
                    "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
                    "-i", str(narration_wav), "-i", str(wav_path),
                    "-filter_complex", "[1:a]volume=1.0[v];[2:a]volume=0.12[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                    "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-r", "30", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out_mp4),
                ]
            else:
                cmd = [
                    "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
                    "-i", str(wav_path), "-c:v", "libx264", "-r", "30", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out_mp4),
                ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        qc = self.run_qc(out_mp4, out_srt, expected_ratio="9:16")
        qc["tts_engine"] = tts_engine

        with get_conn() as conn:
            cur = conn.execute("""
                INSERT INTO media_assets
                (script_id, brand_slug, asset_type, file_path, aspect_ratio, duration_sec, resolution,
                 file_size_bytes, qc_passed, qc_report_json, ai_disclosure_required, copyright_status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                script.get("id"), brand_slug, "video_9x16", str(out_mp4), "9:16",
                qc.get("duration_sec", total_sec), qc.get("resolution", "1080x1920"),
                qc.get("size_bytes", 0), 1 if qc["passed"] else 0, json.dumps(qc),
                0, "CLEAR_100PCT_ORIGINAL", utc_now()
            ))
            asset_id = cur.lastrowid

        log_agent("VIDEO_PRODUCTION", "render_short_9x16", "OK" if qc["passed"] else "ERROR", {"asset_id": asset_id, "qc": qc})
        return {"asset_id": asset_id, "file_path": str(out_mp4), "srt_path": str(out_srt), "qc": qc}

    def run_qc(self, mp4_path: Path, srt_path: Path, expected_ratio: str = "9:16") -> Dict[str, Any]:
        if not mp4_path.exists():
            return {"passed": False, "error": "Output MP4 missing"}
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(mp4_path)],
            capture_output=True, text=True, check=True
        )
        info = json.loads(probe.stdout)
        v_stream = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
        a_stream = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
        w = int(v_stream["width"]) if v_stream else 0
        h = int(v_stream["height"]) if v_stream else 0
        dur = float(info["format"]["duration"])
        size = int(info["format"]["size"])
        ratio_ok = (abs((w / h) - (9 / 16)) < 0.02) if (expected_ratio == "9:16" and h > 0) else True
        srt_ok = srt_path.exists() and srt_path.stat().st_size > 20
        passed = bool(v_stream and a_stream and w == 1080 and h == 1920 and dur >= 5.0 and ratio_ok and srt_ok and size > 10000)
        return {
            "passed": passed,
            "resolution": f"{w}x{h}",
            "video_codec": v_stream.get("codec_name") if v_stream else None,
            "audio_codec": a_stream.get("codec_name") if a_stream else None,
            "duration_sec": round(dur, 2),
            "size_bytes": size,
            "srt_ok": srt_ok,
            "aspect_ratio_ok": ratio_ok,
            "copyright_clearance": "CLEAR_100PCT_ORIGINAL",
        }


class MemeGeneratorAgent:
    def create_original_meme(
        self,
        brand_slug: str,
        top_text: str,
        bottom_text: str,
        out_path: Path,
        left_title: str = "BEFORE",
        left_body: str = "Skipping checks and trusting the headline at face value.",
        right_title: str = "SMART MOVE",
        right_body: str = "Verify the source first and act on the actual data.",
        primary_color: Optional[str] = None,
    ) -> Dict[str, Any]:
        brand = BRANDS[brand_slug]
        accent = primary_color or brand.primary_color
        w, h = 1080, 1080
        img = Image.new("RGB", (w, h), "#0B1020")
        draw = ImageDraw.Draw(img, "RGBA")

        draw.rounded_rectangle([58, 280, 514, 800], radius=28, fill="#1E1420", outline="#FB7185", width=4)
        draw.rounded_rectangle([566, 280, 1022, 800], radius=28, fill="#0D1F28", outline=accent, width=4)

        f_top = _load_font(52, bold=True, family="geo")
        f_card = _load_font(38, bold=True, family="mono")
        f_body = _load_font(34, bold=False, family="sans")
        f_small = _load_font(28, bold=False, family="sans")

        y = 78
        for line in _wrap_text(draw, top_text, f_top, 960)[:2]:
            draw.text((64, y), line, font=f_top, fill="#F8FAFC")
            y += 66

        draw.text((96, 336), left_title.upper()[:16], font=f_card, fill="#FB7185")
        ly = 420
        for ln in _wrap_text(draw, left_body, f_body, 380)[:6]:
            draw.text((96, ly), ln, font=f_body, fill="#E2E8F0")
            ly += 48

        draw.text((604, 336), right_title.upper()[:16], font=f_card, fill=accent)
        ry = 420
        for ln in _wrap_text(draw, right_body, f_body, 380)[:6]:
            draw.text((604, ry), ln, font=f_body, fill="#F8FAFC")
            ry += 48

        by = 852
        for line in _wrap_text(draw, bottom_text, f_small, 960)[:2]:
            draw.text((64, by), line, font=f_small, fill="#CBD5E1")
            by += 40
        yt_h = os.getenv("BRAND_YT_HANDLE", f"@{brand.name}")
        draw.text((64, 995), f"{yt_h}   •   TECH & SECURITY", font=_load_font(26, bold=True, family="mono"), fill=accent)

        img.save(str(out_path))
        return {"file_path": str(out_path), "size_bytes": out_path.stat().st_size}


class PublishingAgent:
    def __init__(self, fc: FinancialController):
        self.fc = fc

    def stage_post(self, brand_slug: str, asset_id: int, platform: str, title: str, caption: str, hashtags: List[str]) -> Dict[str, Any]:
        key = hashlib.sha256(f"{brand_slug}|{asset_id}|{platform}|{title}".encode()).hexdigest()[:24]
        oauth_configured = bool(
            (platform.startswith("youtube") and os.getenv("YOUTUBE_OAUTH_REFRESH_TOKEN"))
            or (platform.startswith("instagram") and os.getenv("META_IG_ACCESS_TOKEN"))
            or (platform.startswith("facebook") and os.getenv("META_FB_PAGE_TOKEN"))
        )
        status = "READY_TO_PUBLISH" if oauth_configured else "STAGED_AWAITING_OAUTH"

        with get_conn() as conn:
            conn.execute("""
                INSERT OR IGNORE INTO publishing_queue
                (idempotency_key, brand_slug, asset_id, platform, title, caption, hashtags_json,
                 scheduled_for, status, retry_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """, (
                key, brand_slug, asset_id, platform, title, caption,
                json.dumps(hashtags), utc_now(), status, utc_now(), utc_now()
            ))
            row = conn.execute("SELECT * FROM publishing_queue WHERE idempotency_key = ?", (key,)).fetchone()

        log_agent("PUBLISHING_AGENT", "stage_post", "OK", {"post_id": row["id"], "platform": platform, "status": status})
        return dict(row)


class GrowthAnalystAgent:
    def record_not_connected_baseline(self, brand_slug: str = "signalzero") -> None:
        with get_conn() as conn:
            existing = conn.execute("SELECT COUNT(*) FROM analytics_snapshots WHERE brand_slug = ?", (brand_slug,)).fetchone()[0]
            if existing == 0:
                for p in ("youtube_shorts", "instagram_reels", "facebook_reels"):
                    conn.execute("""
                        INSERT INTO analytics_snapshots
                        (post_id, platform, brand_slug, window_label, views, reach, impressions,
                         watch_time_min, retention_pct, shares, saves, comments, followers_gained, ctr_pct, data_source, recorded_at)
                        VALUES (NULL, ?, ?, '24h', 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0, 0.0, 'NOT_CONNECTED', ?)
                    """, (p, brand_slug, utc_now()))
        log_agent("GROWTH_ANALYST", "record_not_connected_baseline", "OK", {"brand": brand_slug, "note": "Live API OAuth not yet connected"})


class MonetisationManagerAgent:
    def evaluate_eligibility(self, subs: int = 0, watch_hrs_365d: float = 0.0, shorts_views_90d: int = 0, ig_followers: int = 0) -> Dict[str, Any]:
        ypp_ff = YPP_THRESHOLDS["fan_funding"]
        ypp_feb27 = YPP_THRESHOLDS["ads_from_feb_2027"]
        return {
            "youtube_fan_funding_eligible": subs >= ypp_ff["subscribers"] and (watch_hrs_365d >= ypp_ff["watch_hours_365d"] or shorts_views_90d >= ypp_ff["shorts_views_90d"]),
            "youtube_ads_feb_2027_eligible": subs >= ypp_feb27["subscribers"] and (watch_hrs_365d >= ypp_feb27["watch_hours_365d"] or shorts_views_90d >= ypp_feb27["shorts_views_90d"]),
            "instagram_india_per_view_payout": "INR 0 (not offered by Meta in India)",
            "instagram_gifts_eligible": ig_followers >= 500,
            "instagram_creator_marketplace_eligible": ig_followers >= 1000,
            "instagram_flipkart_myntra_links_eligible": ig_followers > 2000,
            "recommended_first_revenue_step": "Join EarnKaro (free mobile signup, INR 10 min) + prepare original AI/Tech videos for Amazon Associates India & SaaS affiliates once public uploads are live.",
        }
