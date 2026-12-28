"""Configuration and hard zero-budget policy for Autonomous AI Media Empire."""
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
DB_PATH = DATA_DIR / "media_empire.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ABSOLUTE ZERO-CAPITAL ENFORCEMENT
HARD_BUDGET_LIMIT_INR: float = 0.00
ALLOW_PAID_API: bool = False
ALLOW_PAID_HOSTING: bool = False
ALLOW_AUTO_REINVEST: bool = False

# Sensitive / High-Risk Topics auto-excluded from unattended publication
EXCLUDED_TOPIC_KEYWORDS: List[str] = [
    "election", "vote", "ballot", "political allegation", "scandal",
    "cure for", "medical treatment", "dosage", "prescription", "vaccine injury",
    "earthquake rumor", "bomb threat", "terror attack", "missing person rumor",
    "murder accused", "arrested for", "rape", "suicide",
    "guaranteed return", "buy this stock", "crypto pump", "double your money",
    "insider tip", "personalized investment", "tax evasion",
]

# Scoring weights (sum = 100)
TREND_SCORE_WEIGHTS: Dict[str, int] = {
    "trend_acceleration": 20,
    "audience_demand": 20,
    "content_opportunity": 15,
    "competition_gap": 15,
    "relevance": 10,
    "monetisation_potential": 10,
    "production_feasibility": 10,
}

# India + Global Free Platform Quotas (Verified Dec 2026)
FREE_QUOTAS: Dict[str, Dict] = {
    "youtube_data_api_videos_insert": {"daily_limit": 100, "unit": "uploads/day", "cost_inr": 0.0},
    "youtube_data_api_search_list": {"daily_limit": 100, "unit": "calls/day", "cost_inr": 0.0},
    "youtube_data_api_units": {"daily_limit": 10000, "unit": "units/day", "cost_inr": 0.0},
    "instagram_graph_api_publish": {"daily_limit": 100, "unit": "posts/24h", "cost_inr": 0.0},
    "github_actions_private_minutes": {"daily_limit": 2000, "unit": "linux_min/mo", "cost_inr": 0.0},
    "cloudflare_workers_requests": {"daily_limit": 100000, "unit": "req/day", "cost_inr": 0.0},
    "gemini_free_api": {"daily_limit": 1500, "unit": "req/day (verify in AI Studio)", "cost_inr": 0.0},
    "groq_free_api": {"daily_limit": 1000, "unit": "req/day", "cost_inr": 0.0},
    "local_ffmpeg_render": {"daily_limit": 9999, "unit": "renders (CPU bound)", "cost_inr": 0.0},
}

# YouTube Partner Program thresholds (includes Feb 1, 2027 update)
YPP_THRESHOLDS = {
    "fan_funding": {"subscribers": 500, "watch_hours_365d": 3000, "shorts_views_90d": 3_000_000},
    "ads_until_jan_2027": {"subscribers": 1000, "watch_hours_365d": 4000, "shorts_views_90d": 10_000_000},
    "ads_from_feb_2027": {"subscribers": 1000, "watch_hours_365d": 8000, "shorts_views_90d": 20_000_000},
    "shorts_monthly_pool_floor": {"shorts_views_90d": 10_000_000},
}

# Verified Launch Feed Sources (RSS / Public Feeds — no unauthorized scraping or Reddit commercial API)
ALLOWED_RSS_FEEDS: List[Dict[str, str]] = [
    {"name": "Google News AI", "url": "https://news.google.com/rss/search?q=artificial+intelligence+tools+OR+open+source+AI&hl=en-IN&gl=IN&ceid=IN:en", "category": "ai_tech"},
    {"name": "Google News Cyber", "url": "https://news.google.com/rss/search?q=cybersecurity+scam+OR+data+breach&hl=en-IN&gl=IN&ceid=IN:en", "category": "cybersecurity"},
    {"name": "TechCrunch", "url": "https://techcrunch.com/feed/", "category": "ai_tech"},
    {"name": "Hacker News Best", "url": "https://hnrss.org/best", "category": "ai_tech"},
    {"name": "Ars Technica", "url": "https://feeds.arstechnica.com/arstechnica/technology-lab", "category": "ai_tech"},
    {"name": "Krebs on Security", "url": "https://krebsonsecurity.com/feed/", "category": "cybersecurity"},
]

@dataclass
class BrandConfig:
    slug: str
    name: str
    status: str  # ACTIVE | STAGED
    category: str
    language: str
    target_geo: str
    tagline: str
    primary_color: str
    secondary_color: str
    accent_color: str
    bg_color: str
    text_color: str
    daily_shorts_target: int
    weekly_longform_target: int
    platforms: List[str] = field(default_factory=list)
    disclosure_note: str = ""
    tts_lang: str = "en-us"
    tts_voice: str = "af_bella"

BRANDS: Dict[str, BrandConfig] = {
    "signalzero": BrandConfig(
        slug="signalzero",
        name="SignalZero",
        status="ACTIVE",
        category="AI, Tech & Cybersecurity Awareness",
        language="English (Global + India)",
        target_geo="US, UK, Canada, India (NRIs & Tech Pros)",
        tagline="Zero fluff. Pure tech, AI & cyber signal.",
        primary_color="#00E5FF",
        secondary_color="#7C4DFF",
        accent_color="#FF5252",
        bg_color="#0B1020",
        text_color="#F8FAFC",
        daily_shorts_target=1,
        weekly_longform_target=1,
        platforms=["youtube_shorts", "youtube_longform", "instagram_reels", "instagram_carousel", "facebook_reels", "pinterest"],
        disclosure_note="Educational content only.",
    ),
    "signalzero_hi": BrandConfig(
        slug="signalzero_hi",
        name="SignalZero Hindi",
        status="STAGED",
        category="AI, Tech & Cybersecurity Awareness (Hindi)",
        language="Hindi (Devanagari / Light Hinglish)",
        target_geo="India (Hindi-speaking tech & consumer audience)",
        tagline="सीधा टेक, AI और साइबर सिग्नल — बिना बकवास के।",
        primary_color="#38BDF8",
        secondary_color="#A78BFA",
        accent_color="#FB7185",
        bg_color="#0B1020",
        text_color="#F8FAFC",
        daily_shorts_target=1,
        weekly_longform_target=1,
        platforms=["youtube_shorts", "instagram_reels", "facebook_reels"],
        disclosure_note="Educational content only.",
        tts_lang="hi",
        tts_voice="hf_alpha",  # Options: hf_alpha (default female), hf_beta, hm_omega, hm_psi
    ),
    "unitmath": BrandConfig(
        slug="unitmath",
        name="UnitMath",
        status="STAGED",
        category="Business Models & Startup Unit Economics",
        language="English (Global + India)",
        target_geo="Global & Urban India",
        tagline="How real businesses actually make money.",
        primary_color="#10B981",
        secondary_color="#3B82F6",
        accent_color="#F59E0B",
        bg_color="#0F172A",
        text_color="#F1F5F9",
        daily_shorts_target=1,
        weekly_longform_target=1,
        platforms=["youtube_longform", "youtube_shorts", "instagram_carousel", "linkedin_pdf"],
        disclosure_note="Strictly educational business breakdowns. Not personalized financial advice.",
    ),
    "pitchbynumbers": BrandConfig(
        slug="pitchbynumbers",
        name="PitchByNumbers",
        status="STAGED",
        category="Sports Data Breakdowns (No Broadcast Footage)",
        language="English / Hinglish",
        target_geo="India & Global Cricket/F1 Fans",
        tagline="Match tactics explained through pure math.",
        primary_color="#F97316",
        secondary_color="#22D3EE",
        accent_color="#EAB308",
        bg_color="#111827",
        text_color="#F9FAFB",
        daily_shorts_target=1,
        weekly_longform_target=0,
        platforms=["youtube_shorts", "instagram_reels", "facebook_reels"],
        disclosure_note="100% original data visualizations. Zero broadcast footage used.",
    ),
}
