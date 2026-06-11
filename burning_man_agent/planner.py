"""
Budget planner and trip plan generator.
"""

import json
from anthropic import Anthropic

import config
from scraper import Camp

client = Anthropic(api_key=config.ANTHROPIC_API_KEY)


def score_camp_for_user(camp, must_haves, nice_to_haves, already_own, avoid_work, budget_per_person, num_people):
    total_budget = budget_per_person * num_people
    needed_must_haves = [a for a in must_haves if a not in already_own]
    missing_must_haves = [a for a in needed_must_haves if getattr(camp, a, None) is False]
    needed_nice = [a for a in nice_to_haves if a not in already_own]
    nice_score = sum(1 for a in needed_nice if getattr(camp, a, None) is True)
    budget_ok = "unknown"
    if camp.dues_for_two:
        try:
            nums = [float(x.replace(",", "").replace("$", "")) for x in camp.dues_for_two.split() if x.replace(",", "").replace("$", "").replace(".", "").isdigit()]
            if nums:
                budget_ok = "yes" if nums[0] <= total_budget else "no"
        except Exception:
            pass
    elif camp.dues_per_person:
        try:
            nums = [float(x.replace(",", "").replace("$", "")) for x in camp.dues_per_person.split() if x.replace(",", "").replace("$", "").replace(".", "").isdigit()]
            if nums:
                est = nums[0] * num_people
                budget_ok = "yes" if est <= total_budget else "no"
        except Exception:
            pass
    work_ok = "unknown"
    if avoid_work:
        if camp.work_shifts_required is False:
            work_ok = "yes"
        elif camp.work_shifts_required is True:
            work_ok = "no"
    else:
        work_ok = "yes"
    disqualified = len(missing_must_haves) > 0 or budget_ok == "no" or work_ok == "no"
    return {
        "missing_must_haves": missing_must_haves,
        "nice_score": nice_score,
        "max_nice_score": len(needed_nice),
        "budget_ok": budget_ok,
        "work_ok": work_ok,
        "disqualified": disqualified,
        "overall_score": (0 if disqualified else (nice_score * 10 + camp.amenity_score)),
    }


def generate_trip_plan(camp, num_people, budget_per_person, already_own, must_haves, avoid_work, sender_name="", sender_email=""):
    owned_labels = [a["label"] for a in config.AMENITIES if a["key"] in already_own]
    amenity_status = []
    for a in config.AMENITIES:
        val = getattr(camp, a["key"], None)
        status = "✓ Provided by camp" if val is True else ("✗ Not provided" if val is False else "? Unknown")
        owned = " (you own this)" if a["key"] in already_own else ""
        amenity_status.append(f"  {a['icon']} {a['label']}: {status}{owned}")
    prompt = f"""
You are a Burning Man trip planner. Generate a complete trip plan.

CAMP: {camp.name}
CAMP SUMMARY: {camp.ai_summary}
CAMP DUES (per person): {camp.dues_per_person or 'unknown'}
CAMP DUES (for {num_people}): {camp.dues_for_two or 'unknown'}
WORK SHIFTS REQUIRED: {camp.work_shifts_required}
ATTENDEES: {num_people} people
BUDGET PER PERSON: ${budget_per_person:,.0f}
TOTAL BUDGET: ${budget_per_person * num_people:,.0f}
AMENITY STATUS:
{chr(10).join(amenity_status)}
ITEMS USER ALREADY OWNS: {', '.join(owned_labels) if owned_labels else 'None'}

Generate a JSON response with exactly these keys:
{{
  "budget_breakdown": [{{"item": "", "cost_per_person": 0, "cost_total": 0, "notes": ""}}],
  "total_estimated_cost": 0,
  "budget_remaining": 0,
  "packing_list": [],
  "pre_burn_checklist": [],
  "onsite_tips": [],
  "red_flags": [],
  "overall_verdict": ""
}}

Burning Man ticket ~$575, vehicle pass ~$150. Return ONLY valid JSON.
"""
    try:
        resp = client.messages.create(model="claude-sonnet-4-6", max_tokens=2000, messages=[{"role": "user", "content": prompt}])
        plan = json.loads(resp.content[0].text.strip())
    except Exception as e:
        plan = {"budget_breakdown": [], "total_estimated_cost": 0, "budget_remaining": budget_per_person * num_people,
                "packing_list": [], "pre_burn_checklist": [], "onsite_tips": [],
                "red_flags": [f"Could not generate plan: {e}"], "overall_verdict": "Plan generation failed."}
    questions = camp.unanswered_questions or (f"Are you accepting new members for Burning Man {config.BURN_YEAR}?\nWhat are the total dues for {num_people} people?\nAre work/volunteer shifts required?")
    q_block = "\n".join(f"  * {q.strip()}" for q in questions.split("\n") if q.strip())
    plan["email_draft"] = config.EMAIL_BODY_TEMPLATE.format(camp_name=camp.name, num_people=num_people, questions=q_block, sender_name=sender_name or "[Your Name]", sender_email=sender_email or "[Your Email]")
    plan["email_subject"] = config.EMAIL_SUBJECT_TEMPLATE.format(camp_name=camp.name)
    return plan
