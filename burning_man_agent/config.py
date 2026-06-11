"""
Central configuration — edit ONLY this file to adapt to a new year.
Everything else (scraper, analyzer, app) reads from here automatically.
"""
import os
import datetime
from dotenv import load_dotenv

load_dotenv()

# ── Year (auto-detected; override with env var if needed) ─────────────────────
BURN_YEAR: int = int(os.getenv("BURN_YEAR", datetime.datetime.now().year))

# ── URLs (auto-constructed from year) ────────────────────────────────────────
BM_BASE_URL   = "https://burningman.org"
BM_YEAR_URL   = f"{BM_BASE_URL}/black-rock-city/black-rock-city-{BURN_YEAR}/"
CAMPS_URL     = f"{BM_BASE_URL}/black-rock-city/black-rock-city-{BURN_YEAR}/{BURN_YEAR}-camps/"

# ── Anthropic ─────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# ── Email ─────────────────────────────────────────────────────────────────────
EMAIL_SENDER    = os.getenv("EMAIL_SENDER", "")
EMAIL_PASSWORD  = os.getenv("EMAIL_PASSWORD", "")   # Gmail App Password
EMAIL_SMTP_HOST = os.getenv("EMAIL_SMTP_HOST", "smtp.gmail.com")
EMAIL_SMTP_PORT = int(os.getenv("EMAIL_SMTP_PORT", "587"))

# ── Scraping ──────────────────────────────────────────────────────────────────
MAX_CAMPS         = int(os.getenv("MAX_CAMPS", "300"))
REQUEST_DELAY_SEC = float(os.getenv("REQUEST_DELAY_SEC", "2.0"))

# ── Output ────────────────────────────────────────────────────────────────────
OUTPUT_EXCEL = os.getenv("OUTPUT_EXCEL", f"burning_man_camps_{BURN_YEAR}.xlsx")
CACHE_FILE   = os.getenv("CACHE_FILE",  f"camps_cache_{BURN_YEAR}.json")

# ── Amenities tracked (order = column order in Excel + app) ──────────────────
AMENITIES: list[dict] = [
    {"key": "has_electricity",   "label": "Electricity",        "icon": "⚡"},
    {"key": "has_shower",        "label": "Shower",             "icon": "🚿"},
    {"key": "has_shade",         "label": "Shade Structure",    "icon": "⛱️"},
    {"key": "has_tent_provided", "label": "Tent Provided",      "icon": "⛺"},
    {"key": "has_bed",           "label": "Bed / Mattress",     "icon": "🛏️"},
    {"key": "has_meals",         "label": "Meals / Food",       "icon": "🍽️"},
    {"key": "has_ac",            "label": "Air Conditioning",   "icon": "❄️"},
    {"key": "has_rv_hookup",     "label": "RV Hookup",          "icon": "🚌"},
    {"key": "has_wifi",          "label": "WiFi",               "icon": "📶"},
    {"key": "has_storage",       "label": "Storage / Locker",   "icon": "🔒"},
    {"key": "has_shuttle",       "label": "Shuttle / Transport","icon": "🚐"},
    {"key": "has_bar",           "label": "Bar / Drinks",       "icon": "🍹"},
]

# ── Email templates ───────────────────────────────────────────────────────────
EMAIL_SUBJECT_TEMPLATE = f"Inquiry about joining {{camp_name}} for Burning Man {BURN_YEAR}"

EMAIL_BODY_TEMPLATE = """\
Hi {{camp_name}} crew,

I came across your camp while researching Burning Man {year} and I'm very interested
in joining with {{num_people}} person(s).

I had a few questions I couldn't find answers to on your website:

{{questions}}

Could you also let me know:
- Whether you have spots available for {year}
- Dues / fee structure for {{num_people}} people
- Any work shift or contribution requirements

Looking forward to hearing from you!

Warm wishes,
{{sender_name}}
{{sender_email}}
""".format(year=BURN_YEAR)
