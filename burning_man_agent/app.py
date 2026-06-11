"""
Burning Man Camp Planning Dashboard — Streamlit web app.

Run: streamlit run app.py
Deploy free: https://streamlit.io/cloud
"""

from pathlib import Path
import streamlit as st
import config
from scraper import Camp, run_scraper, save_cache, load_cache
from analyzer import analyze_all_camps
from planner import score_camp_for_user, generate_trip_plan
from emailer import send_emails

st.set_page_config(page_title=f"Burning Man {config.BURN_YEAR} Camp Planner", page_icon="🔥", layout="wide")

for key, val in {"step": 1, "camps": None, "selected_camp": None, "trip_plan": None, "prefs": {}}.items():
    if key not in st.session_state:
        st.session_state[key] = val


def go(step): st.session_state.step = step


with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/thumb/0/0e/Burning_man_logo.svg/320px-Burning_man_logo.svg.png", width=160)
    st.title(f"🔥 BM {config.BURN_YEAR} Planner")
    st.caption(f"[{config.CAMPS_URL}]({config.CAMPS_URL})")
    st.divider()
    for i, label in enumerate(["Your Details", "Amenities", "Match Camps", "Trip Plan"], 1):
        icon = "✅" if st.session_state.step > i else ("👉" if st.session_state.step == i else "⬜")
        st.write(f"{icon} Step {i}: {label}")
    st.divider()
    if st.session_state.camps:
        st.metric("Camps loaded", len(st.session_state.camps))
    if st.button("🔄 Start Over"):
        for k in ["step","camps","selected_camp","trip_plan","prefs"]:
            st.session_state[k] = {"step":1,"camps":None,"selected_camp":None,"trip_plan":None,"prefs":{}}.get(k)
        st.rerun()


# ═ STEP 1 ═══════════════════════════════════════════════════════════════════
if st.session_state.step == 1:
    st.title(f"🔥 Burning Man {config.BURN_YEAR} Camp Finder")
    st.subheader("Step 1 — Tell us about your trip")
    st.markdown("We'll search every registered camp and find the best match for you.")
    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        num_people = st.number_input("How many people?", min_value=1, max_value=10, value=2)
        budget_pp = st.number_input("Budget per person (USD $)", min_value=500, max_value=20000, value=1500, step=100)
        st.caption(f"Total budget: **${budget_pp * num_people:,}** for {num_people} people")
    with col2:
        avoid_work = st.radio("Work / volunteer shift preference",
            ["No shifts — I want turnkey", "Fine with some shifts", "Don't mind either way"], index=0)
        year_override = st.number_input("Burn year (auto-detected)", min_value=2020, max_value=2035, value=config.BURN_YEAR)
    st.divider()
    st.subheader("About you (for email drafts)")
    col3, col4 = st.columns(2)
    with col3:
        sender_name = st.text_input("Your name", placeholder="Jane Doe")
    with col4:
        sender_email = st.text_input("Your email", placeholder="jane@example.com")
    st.divider()
    if st.button("Next →", type="primary", use_container_width=True):
        st.session_state.prefs.update({"num_people": num_people, "budget_pp": budget_pp,
            "total_budget": budget_pp * num_people, "avoid_work": avoid_work == "No shifts — I want turnkey",
            "year": year_override, "sender_name": sender_name, "sender_email": sender_email})
        if year_override != config.BURN_YEAR:
            config.BURN_YEAR = year_override
            config.BM_YEAR_URL = f"{config.BM_BASE_URL}/black-rock-city/black-rock-city-{year_override}/"
            config.CAMPS_URL = f"{config.BM_BASE_URL}/black-rock-city/black-rock-city-{year_override}/{year_override}-camps/"
            config.CACHE_FILE = f"camps_cache_{year_override}.json"
        go(2); st.rerun()


# ═ STEP 2 ═══════════════════════════════════════════════════════════════════
elif st.session_state.step == 2:
    st.title("🛠️ Step 2 — Amenities")
    st.markdown("Tell us what you care about and what you already own.")
    st.divider()
    st.subheader("What do you already own / bring yourself?")
    already_own = []
    cols = st.columns(3)
    for i, a in enumerate(config.AMENITIES):
        with cols[i % 3]:
            if st.checkbox(f"{a['icon']} {a['label']}", key=f"own_{a['key']}"):
                already_own.append(a["key"])
    st.divider()
    st.subheader("Must-haves 🔴")
    must_haves = []
    cols2 = st.columns(3)
    for i, a in enumerate(config.AMENITIES):
        if a["key"] in already_own: continue
        with cols2[i % 3]:
            if st.checkbox(f"{a['icon']} {a['label']}", key=f"must_{a['key']}"):
                must_haves.append(a["key"])
    st.divider()
    st.subheader("Nice-to-haves 🟡")
    nice_to_haves = []
    cols3 = st.columns(3)
    for i, a in enumerate(config.AMENITIES):
        if a["key"] in already_own or a["key"] in must_haves: continue
        with cols3[i % 3]:
            if st.checkbox(f"{a['icon']} {a['label']}", key=f"nice_{a['key']}"):
                nice_to_haves.append(a["key"])
    st.divider()
    col_back, col_next = st.columns(2)
    with col_back:
        if st.button("← Back"): go(1); st.rerun()
    with col_next:
        if st.button("Find Camps →", type="primary", use_container_width=True):
            st.session_state.prefs.update({"already_own": already_own, "must_haves": must_haves, "nice_to_haves": nice_to_haves})
            go(3); st.rerun()


# ═ STEP 3 ═══════════════════════════════════════════════════════════════════
elif st.session_state.step == 3:
    st.title("🔍 Step 3 — Finding Your Best Camps")
    p = st.session_state.prefs
    if st.session_state.camps is None:
        cached = load_cache()
        if cached:
            st.info(f"✅ Loaded {len(cached)} camps from cache.")
            st.session_state.camps = cached
        else:
            st.warning("🌐 Scraping Burning Man website — this takes a few minutes...")
            progress_bar = st.progress(0); status_text = st.empty()
            def scrape_progress(done, total, name):
                progress_bar.progress(done / total); status_text.text(f"Scraping [{done}/{total}]: {name}")
            with st.spinner("Launching browser..."):
                camps = run_scraper(progress_cb=scrape_progress)
            st.success(f"Scraped {len(camps)} camps!")
            status_text.text("Analyzing with Claude AI..."); analyze_bar = st.progress(0)
            def analyze_progress(done, total, name):
                analyze_bar.progress(done / total); status_text.text(f"Analyzing [{done}/{total}]: {name}")
            camps = analyze_all_camps(camps, progress_cb=analyze_progress)
            save_cache(camps); st.session_state.camps = camps

    camps = st.session_state.camps
    scored = []
    for camp in camps:
        user_score = score_camp_for_user(camp,
            must_haves=p.get("must_haves",[]), nice_to_haves=p.get("nice_to_haves",[]),
            already_own=p.get("already_own",[]), avoid_work=p.get("avoid_work",True),
            budget_per_person=p.get("budget_pp",1500), num_people=p.get("num_people",2))
        scored.append((camp, user_score))
    scored.sort(key=lambda x: (x[1]["disqualified"], -x[1]["overall_score"]))
    qualifying   = [(c,s) for c,s in scored if not s["disqualified"]]
    disqualified = [(c,s) for c,s in scored if s["disqualified"]]
    st.subheader(f"✅ {len(qualifying)} camps match your criteria")
    st.caption(f"({len(disqualified)} excluded)")
    with st.expander("🔧 Filter"):
        col1, col2 = st.columns(2)
        with col1: budget_filter = st.selectbox("Budget fit", ["All","Yes","Unknown"])
        with col2: work_filter   = st.selectbox("No-work fit", ["All","Yes","Unknown"])
    def passes_filter(camp):
        if budget_filter=="Yes"     and camp.budget_fit !="yes":     return False
        if budget_filter=="Unknown" and camp.budget_fit !="unknown":  return False
        if work_filter  =="Yes"     and camp.no_work_fit!="yes":      return False
        if work_filter  =="Unknown" and camp.no_work_fit!="unknown":  return False
        return True
    show_camps = [(c,s) for c,s in qualifying if passes_filter(c)]
    for camp, score in show_camps[:50]:
        amenity_icons = " ".join(a["icon"] for a in config.AMENITIES if getattr(camp, a["key"], None) is True)
        budget_badge = {"yes":"🟢 Budget fit","no":"🔴 Over budget","unknown":"🟡 Price unknown"}.get(camp.budget_fit,"🟡 ?")
        work_badge   = {"yes":"🟢 No shifts", "no":"🔴 Shifts req'd","unknown":"🟡 Unknown"}.get(camp.no_work_fit,"🟡 ?")
        with st.container(border=True):
            col_a, col_b, col_c = st.columns([3,1,1])
            with col_a:
                st.markdown(f"### {camp.name}")
                st.caption(f"Score: **{camp.amenity_score}/12** | {amenity_icons}")
                st.write(camp.ai_summary or "_No summary_")
            with col_b:
                st.metric("Dues/person", camp.dues_per_person or "?"); st.write(budget_badge)
            with col_c:
                st.metric("Nice-to-haves", f"{score['nice_score']}/{score['max_nice_score']}"); st.write(work_badge)
            col_links, col_btn = st.columns([3,1])
            with col_links:
                links = []
                if camp.profile_url: links.append(f"[BM Profile]({camp.profile_url})")
                if camp.external_url: links.append(f"[Camp Website]({camp.external_url})")
                if camp.contact_email: links.append(f"[✉️ {camp.contact_email}](mailto:{camp.contact_email})")
                st.markdown("  |  ".join(links))
            with col_btn:
                if st.button(f"📋 Plan this camp", key=f"select_{camp.name}"):
                    st.session_state.selected_camp = camp; go(4); st.rerun()
    if not show_camps:
        st.warning("No camps match your filters. Try relaxing your criteria.")
    st.divider()
    if st.button("← Back to Amenities"): go(2); st.rerun()


# ═ STEP 4 ═══════════════════════════════════════════════════════════════════
elif st.session_state.step == 4:
    camp = st.session_state.selected_camp
    p = st.session_state.prefs
    st.title("📋 Step 4 — Your Trip Plan")
    st.subheader(f"Camp: {camp.name}")
    st.divider()
    if st.session_state.trip_plan is None:
        with st.spinner("Claude is building your trip plan..."):
            plan = generate_trip_plan(camp=camp, num_people=p.get("num_people",2),
                budget_per_person=p.get("budget_pp",1500), already_own=p.get("already_own",[]),
                must_haves=p.get("must_haves",[]), avoid_work=p.get("avoid_work",True),
                sender_name=p.get("sender_name",""), sender_email=p.get("sender_email",""))
        st.session_state.trip_plan = plan
    plan = st.session_state.trip_plan
    if plan.get("red_flags"):
        with st.container(border=True):
            st.warning("⚠️ Things to be aware of")
            for flag in plan["red_flags"]: st.write(f"• {flag}")
    st.info(f"**Overall verdict:** {plan.get('overall_verdict','')}")
    st.subheader("💰 Budget Breakdown")
    total = p.get("total_budget", 0)
    estimated = plan.get("total_estimated_cost", 0)
    remaining = plan.get("budget_remaining", total - estimated)
    col1, col2, col3 = st.columns(3)
    col1.metric("Your Budget", f"${total:,}")
    col2.metric("Estimated Cost", f"${estimated:,}")
    col3.metric("Remaining", f"${remaining:,}", delta=f"{'under' if remaining >= 0 else 'over'} budget")
    if plan.get("budget_breakdown"):
        import pandas as pd
        st.dataframe(pd.DataFrame(plan["budget_breakdown"]), use_container_width=True, hide_index=True)
    st.divider()
    tab1, tab2, tab3, tab4 = st.tabs(["📦 Packing List","✅ Pre-Burn Checklist","💡 On-Site Tips","✉️ Email Draft"])
    with tab1:
        items = plan.get("packing_list", [])
        if items:
            cols = st.columns(2)
            for i, item in enumerate(items):
                with cols[i % 2]: st.checkbox(item, key=f"pack_{i}")
        else: st.write("_No packing list._")
    with tab2:
        for i, task in enumerate(plan.get("pre_burn_checklist",[])): st.checkbox(task, key=f"task_{i}")
    with tab3:
        for tip in plan.get("onsite_tips",[]): st.write(f"• {tip}")
    with tab4:
        st.write(f"**To:** {camp.contact_email or '_(no email found)_'}")
        st.write(f"**Subject:** {plan.get('email_subject','')}")
        st.text_area("Email body", value=plan.get("email_draft",""), height=300)
        if camp.contact_email and p.get("sender_email"):
            if st.button("📨 Send Email Now"):
                result = send_emails([camp], dry_run=False)
                if result and result[0].get("status") == "sent":
                    st.success(f"Email sent to {camp.contact_email}!")
                else:
                    st.error("Email failed — check EMAIL_PASSWORD in .env")
    st.divider()
    col_back, col_export = st.columns(2)
    with col_back:
        if st.button("← Back to Camp List"): st.session_state.trip_plan = None; go(3); st.rerun()
    with col_export:
        if st.button("📊 Export Excel Report", type="primary"):
            from excel_writer import write_excel
            path = write_excel(st.session_state.camps or [], [])
            with open(path, "rb") as f:
                st.download_button("⬇️ Download Excel", data=f.read(), file_name=path,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
