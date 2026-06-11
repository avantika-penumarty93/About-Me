"""
Claude AI camp analyzer.
Sends scraped text to Claude Haiku and extracts structured amenity/pricing data.
"""

import json
from anthropic import Anthropic

import config
from scraper import Camp

client = Anthropic(api_key=config.ANTHROPIC_API_KEY)

_AMENITY_LIST = "\n".join(
    f'  "{a["key"]}": true | false | null,'
    for a in config.AMENITIES
)

SYSTEM_PROMPT = f"""
You are a Burning Man camp researcher. Extract structured data from raw scraped text.
Return ONLY valid JSON — no markdown fences, no explanation.

Schema:
{{
{_AMENITY_LIST}
  "dues_per_person":       "string or empty",
  "dues_for_two":          "string or empty",
  "work_shifts_required":  true | false | null,
  "accepting_members":     true | false | null,
  "spots_available":       "string or empty",
  "camp_size":             "string or empty",
  "location":              "string or empty",
  "contact_email":         "string or empty",
  "budget_fit":            "yes" | "no" | "unknown",
  "no_work_fit":           "yes" | "no" | "unknown",
  "amenity_score":         0-12,
  "ai_summary":            "2-3 sentence summary",
  "unanswered_questions":  "newline-separated questions that couldn't be answered"
}}

Rules:
- budget_fit: "yes" if dues for 2 people total $2000-$3000; "no" if clearly outside; "unknown" if not stated.
- no_work_fit: "yes" if turnkey/no shifts required; "no" if shifts required; "unknown" if not mentioned.
- amenity_score: count of true amenity flags (max {len(config.AMENITIES)}).
- unanswered_questions: ONLY questions genuinely not answered in the text. These will be emailed to the camp.
"""


def analyze_camp(camp: Camp) -> Camp:
    parts = [f"Camp: {camp.name}"]
    if camp.raw_profile_text:
        parts.append(f"\n--- BM PROFILE ---\n{camp.raw_profile_text}")
    if camp.raw_website_text:
        parts.append(f"\n--- CAMP WEBSITE ---\n{camp.raw_website_text}")
    if len(parts) == 1:
        parts.append("(no scraped text available)")
    try:
        resp = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": "\n".join(parts)}],
        )
        data = json.loads(resp.content[0].text.strip())
        for k, v in data.items():
            if hasattr(camp, k):
                setattr(camp, k, v)
        if not camp.contact_email and data.get("contact_email"):
            camp.contact_email = data["contact_email"]
    except Exception as e:
        print(f"    [analyzer] Error for '{camp.name}': {e}")
        camp.ai_summary = "Analysis failed."
        camp.unanswered_questions = (
            "What amenities do you provide (electricity, shower, shade, beds)?\n"
            f"What are dues for 2 people for Burning Man {config.BURN_YEAR}?\n"
            "Are work/volunteer shifts required?\n"
            f"Are you accepting new members for {config.BURN_YEAR}?"
        )
    return camp


def analyze_all_camps(camps: list[Camp], progress_cb=None) -> list[Camp]:
    result = []
    for i, camp in enumerate(camps):
        print(f"  [analyzer] {i+1}/{len(camps)} {camp.name}")
        result.append(analyze_camp(camp))
        if progress_cb:
            progress_cb(i + 1, len(camps), camp.name)
    result.sort(key=lambda c: (
        -c.amenity_score,
        0 if c.budget_fit == "yes" else (1 if c.budget_fit == "unknown" else 2),
        0 if c.no_work_fit == "yes" else (1 if c.no_work_fit == "unknown" else 2),
    ))
    return result
