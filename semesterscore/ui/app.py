"""SemesterScore dashboard:  streamlit run semesterscore/ui/app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # streamlit runs this file directly

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402
import yaml  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from semesterscore import config, http  # noqa: E402
from semesterscore.fetch import gather, unmatched, wiki_card  # noqa: E402
from semesterscore.profile.schema import Profile  # noqa: E402
from semesterscore.scoring.engine import (PILLAR_LABEL, PILLARS, checklist, country_rows, give_up,  # noqa: E402
                                          make_plan, score_all, sensitivity, why, why_not)

st.set_page_config(page_title="SemesterScore", page_icon="🎓", layout="wide")
TIER_COLOR = {"reach": "#ef4444", "match": "#f59e0b", "safe": "#22c55e"}
SOURCE_COLOR = {"World Bank": "#2563eb", "OpenAlex": "#db2777", "Open-Meteo Archive": "#0891b2",
                "Open-Meteo Air": "#0d9488", "USGS": "#b45309", "Nager.Date": "#7c3aed", "Wikidata": "#16a34a",
                "Countries GraphQL": "#9333ea", "Frankfurter": "#ca8a04"}
st.markdown("""<style>
.card {border:1px solid rgba(128,128,128,.35); border-radius:14px; padding:16px 18px; height:100%;}
.role {font-size:.85rem; letter-spacing:.08em; text-transform:uppercase; opacity:.7}
.big {font-size:3.2rem; font-weight:800; line-height:1.05}
.uni {font-size:1.25rem; font-weight:700; margin:.2rem 0}
.badge {display:inline-block; padding:1px 8px; border-radius:999px; color:white; font-size:.75rem; font-weight:600}
.note {font-size:.85rem; opacity:.75}
</style>""", unsafe_allow_html=True)


def badge(text: str, color: str) -> str:
    return f'<span class="badge" style="background:{color}">{text}</span>'


# --- sidebar: profile ---------------------------------------------------------------------

def preset(name: str) -> dict:
    return yaml.safe_load((config.ROOT / "profiles" / f"{name}.yaml").read_text(encoding="utf-8"))


def sidebar() -> tuple[Profile | None, bool, int, bool]:
    sb = st.sidebar
    sb.title("🎓 Your profile")
    choice = sb.selectbox("Start from example (fake data)", ["frugal_engineer", "culture_seeker", "safety_first"],
                          format_func=lambda s: s.replace("_", " ").title())
    d = preset(choice)
    pref, pw = d.get("preferences", {}), d.get("pillar_weights", {})
    k = lambda name: f"{choice}_{name}"  # noqa: E731  (new keys per preset so switching resets widgets)

    with sb.expander("Academic record", expanded=False):
        gpa = st.number_input("CGPA (/4.3)", 0.0, 4.3, float(d["gpa_4_3"]), 0.05, key=k("gpa"))
        pct = st.slider("GPA percentile", 0, 100, int(d["gpa_percentile"]), key=k("pct"))
        track = st.radio("Track", ["English", "Non-English"], index=["English", "Non-English"].index(d.get("track", "English")),
                         horizontal=True, key=k("track"))
        toefl = st.number_input("TOEFL iBT", 0, 120, int(d.get("toefl_total") or 0), key=k("toefl"))
        cert = st.number_input("Certificate score (Non-English, /40)", 0.0, 40.0, float(d.get("certificate_score") or 0),
                               key=k("cert"))
        stype = st.radio("Student", ["Undergraduate", "Graduate"], horizontal=True, key=k("stype"),
                         index=["Undergraduate", "Graduate"].index(d.get("student_type", "Undergraduate")))
        group = st.radio("College group", ["humanities_social", "science_engineering_other"], key=k("group"),
                         index=["humanities_social", "science_engineering_other"].index(d.get("college_group", "humanities_social")),
                         format_func=lambda s: "Humanities / social" if s.startswith("hum") else "Science / engineering / other")
        uic = st.checkbox("UIC student", bool(d.get("is_uic")), key=k("uic"))
    budget = sb.number_input("Monthly budget (KRW)", 300_000, 10_000_000, int(d["monthly_budget_krw"]), 100_000, key=k("budget"))
    spend = sb.number_input("Usual monthly spend in Seoul (KRW)", 300_000, 10_000_000,
                            int(d.get("usual_monthly_spend_krw") or d["monthly_budget_krw"]), 100_000, key=k("spend"))
    major = sb.text_input("Major", d.get("major", ""), key=k("major"))
    kw = sb.text_input("Interest keywords (comma, max 5)", ", ".join(d.get("interest_keywords", [])), key=k("kw"))
    semester = sb.radio("Semester", ["Spring", "Fall"], horizontal=True, index=["Spring", "Fall"].index(d.get("semester", "Spring")),
                        key=k("sem"))
    with sb.expander("Lifestyle preferences", expanded=False):
        temp = st.slider("Ideal temperature (°C)", -5, 32, int(pref.get("ideal_temp_c", 20)), key=k("temp"))
        size = st.select_slider("City size", ["small", "medium", "big"], pref.get("city_size", "big"), key=k("size"))
        langs = st.multiselect("Languages I'm comfortable with", ["English", "Japanese", "Chinese", "French", "German",
                                                                  "Spanish", "Dutch", "Italian", "Russian", "Korean"],
                               pref.get("languages_ok", ["English"]), key=k("langs"))
        safety = st.slider("Safety importance", 1, 5, int(pref.get("safety_importance", 3)), key=k("safety"))
        travel = st.slider("Travel appetite", 1, 5, int(pref.get("travel_appetite", 3)), key=k("travel"))
    sb.markdown("**Pillar weights** (sum = 100)")
    wb = sb.slider("Budget", 0, 100, int(pw.get("budget", 34)), key=k("wb"))
    wa = sb.slider("Academics", 0, 100 - wb, min(int(pw.get("academics", 33)), 100 - wb), key=k("wa"))
    sb.caption(f"Lifestyle = {100 - wb - wa}")
    over = sb.checkbox("Exclude over-budget", bool(d.get("exclude_over_budget")), key=k("over"))
    langmatch = sb.checkbox("Require daily-life language match", bool(d.get("require_language_match")), key=k("lm"))
    sb.divider()
    offline = sb.toggle("Offline mode (recorded fixtures)", value=False)
    live_partners = sb.toggle("Fetch latest partner list (GitHub)", value=False,
                              help="Off = committed snapshot. On = download, validate, fall back to the snapshot.")
    shortlist = sb.slider("Shortlist size (campus data)", 10, 50, config.SHORTLIST, 5)
    try:
        prof = Profile(name=d.get("name", choice), gpa_4_3=gpa, gpa_percentile=pct, toefl_total=toefl or None,
                       certificate_score=cert or None, track=track, student_type=stype, college_group=group, is_uic=uic,
                       monthly_budget_krw=budget, usual_monthly_spend_krw=spend, major=major,
                       interest_keywords=[x.strip() for x in kw.split(",") if x.strip()][:5], semester=semester,
                       preferences={"ideal_temp_c": temp, "city_size": size, "languages_ok": langs or ["English"],
                                    "safety_importance": safety, "travel_appetite": travel},
                       pillar_weights={"budget": wb, "academics": wa, "lifestyle": 100 - wb - wa},
                       exclude_over_budget=over, require_language_match=langmatch)
    except ValidationError as e:
        sb.error(str(e))
        return None, offline, shortlist, live_partners
    return prof, offline, shortlist, live_partners


@st.cache_resource(show_spinner=False, ttl=config.CACHE_TTL_S)
def load_world(fetch_key: str, offline: bool, shortlist: int, live_partners: bool):
    """Network work, cached per fetch-relevant profile. Weight sliders don't change the key -> instant."""
    http.set_mode("offline" if offline else "live")
    prof = Profile.model_validate_json(fetch_key)
    with st.status("Fetching live data…", expanded=False) as status:
        world = gather(prof, live_partners=live_partners and not offline, shortlist=shortlist,
                       progress=lambda m: status.update(label=m))
        status.update(label="Data ready", state="complete")
    return world


# --- sections ------------------------------------------------------------------------------

def plan_cards(plan: dict, results, prof: Profile) -> None:
    cols = st.columns(len(plan["picks"]))
    for col, role, r in zip(cols, plan["roles"], plan["picks"]):
        tier = r.comp["tier"]
        cost = (f"~{r.est_cost:,.0f} KRW/mo vs {prof.monthly_budget_krw:,}" if r.est_cost else "no price data")
        bars = "".join(f"<div class='note'>{PILLAR_LABEL[p]} {r.pillars[p].score or 0:.0f}</div>"
                       f"<div style='background:rgba(128,128,128,.25);border-radius:6px'><div style='width:{r.pillars[p].score or 0}%;"
                       f"background:#6366f1;height:8px;border-radius:6px'></div></div>" for p in PILLARS)
        col.markdown(f"<div class='card'><div class='role'>{role}</div><div class='big'>{r.final:.0f}</div>"
                     f"<div class='uni'>{r.country.get('emoji', '')} {r.partner.name}</div>"
                     f"<div class='note'>{r.partner.country} · {cost}</div>"
                     f"{badge(tier, TIER_COLOR[tier])} {badge('degraded', '#64748b') if r.degraded else ''}"
                     f"<div style='margin-top:10px'>{bars}</div></div>", unsafe_allow_html=True)
    if plan["toss_up"]:
        st.warning(plan["toss_up"])
    if plan["hedged"]:
        st.info("2nd choice is hedged to a different country because it is within 10 points of the 1st.")
    first = plan["picks"][0]
    for role, r in zip(plan["roles"], plan["picks"]):
        with st.expander(f"{role}: {r.partner.name} — why, trade-offs, verify"):
            st.write(why(r, [x for x in results if x.eligible].index(r) + 1, prof))
            if r is not first:
                st.markdown(f"**What you give up vs 1st:** {give_up(first, r)}")
            st.markdown("**Verify before applying**\n" + "\n".join(f"- {c}" for c in checklist(r, prof.semester)))


def radar(results_and_names: list[tuple], title: str = "") -> go.Figure:
    fig = go.Figure()
    for r, name in results_and_names:
        facs = [f for p in r.pillars.values() for f in p.factors]
        labels = [f.label for f in facs] + [facs[0].label]
        vals = [f.score or 0 for f in facs] + [facs[0].score or 0]
        fig.add_trace(go.Scatterpolar(r=vals, theta=labels, fill="toself", name=name, opacity=0.6))
    fig.update_layout(polar={"radialaxis": {"range": [0, 100]}}, height=420, margin=dict(l=40, r=40, t=40, b=30),
                      title=title, template="plotly_dark", legend={"orientation": "h"})
    return fig


def evidence(r) -> None:
    for k in PILLARS:
        p = r.pillars[k]
        st.markdown(f"**{PILLAR_LABEL[k]} — {p.score or 0:.0f}**")
        for f in p.factors:
            score = "no data" if f.score is None else f"{f.score:.0f}"
            st.markdown(f"{badge(f.source, SOURCE_COLOR.get(f.source, '#475569'))} **{f.label}: {score}** — {f.reason}"
                        f"<span class='note'> raw: {f.raw}</span>", unsafe_allow_html=True)


def university_tab(world, results, plan, prof: Profile) -> None:
    pool = [r for r in results if r.eligible and r.campus_loaded]
    if not pool:
        st.info("No shortlisted universities.")
        return
    r = st.selectbox("University", pool, format_func=lambda x: f"{x.partner.name} ({x.final:.0f})")
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(radar([(r, r.partner.name)]), use_container_width=True)
        evidence(r)
    with right:
        card = wiki_card(world, r.partner.slug)
        if card:
            if card.get("thumbnail"):
                st.image(card["thumbnail"], width=220)
            st.markdown(f"**{card['title']}** — {card['description']}")
            st.caption(card["extract"][:500])
            st.markdown(f"<span class='note'>{badge('Wikipedia', '#334155')}</span>", unsafe_allow_html=True)
        campus = world.unis.get(r.partner.slug, {}).get("campus") or {}
        if campus.get("lat") is not None:
            st.map(pd.DataFrame({"lat": [campus["lat"]], "lon": [campus["lng"]]}), zoom=11, height=230)
            st.caption(f"Coordinates from {campus['coord_source']}")
        f = world.unis.get(r.partner.slug, {}).get("facts") or {}
        st.markdown(f"Founded **{f.get('inception') or '?'}** · enrollment **{f.get('enrollment') or '?'}** "
                    f"{badge('Wikidata', '#16a34a')}", unsafe_allow_html=True)
        first = plan["picks"][0]
        if r.partner.slug != first.partner.slug:  # selectbox returns a copy, so compare by slug
            st.markdown(f"**vs 1st ({first.partner.name}):** {give_up(first, r)}")
        st.markdown(f"**Competitiveness:** {badge(r.comp['tier'], TIER_COLOR[r.comp['tier']])} "
                    f"<span class='note'>{r.comp['reason']}</span>", unsafe_allow_html=True)
        st.markdown("**Verify before applying**\n" + "\n".join(f"- {c}" for c in checklist(r, prof.semester)))


def list_tab(plan: dict) -> None:
    rows = [{"#": i, "University": r.partner.name, "Country": r.partner.country, "Score": r.final,
             **{PILLAR_LABEL[k]: r.pillars[k].score for k in PILLARS}, "Tier": r.comp["tier"],
             "Est. KRW/mo": round(r.est_cost) if r.est_cost else None, "Degraded": "⚠" if r.degraded else "",
             "Website": r.partner.website} for i, r in enumerate(plan["list"], 1)]
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True, use_container_width=True,
                 column_config={"Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
                                "Website": st.column_config.LinkColumn()})
    st.download_button("⬇️ Export preference list (CSV)", df.to_csv(index=False).encode("utf-8-sig"),
                       "semesterscore_preference_list.csv", "text/csv")
    st.caption("Order: plan picks, then reach → match → safe. Tiers are a rough signal; cut-offs are not published.")


def countries_tab(world, results, prof: Profile) -> None:
    rows = country_rows(world, results, prof)
    fig = go.Figure([go.Bar(name="Fall", x=[r["country"] for r in rows], y=[r["fall"] for r in rows]),
                     go.Bar(name="Spring", x=[r["country"] for r in rows], y=[r["spring"] for r in rows])])
    fig.update_layout(barmode="group", height=360, template="plotly_dark", title="Country score: Fall vs Spring",
                      margin=dict(t=50, b=10))
    st.plotly_chart(fig, use_container_width=True)
    for r in rows:
        if not r["eligible"]:
            continue
        with st.expander(f"{r['emoji']} {r['country']} — {r['score'] or 0:.0f} · better in {r['better']} · "
                         f"{r['eligible']}/{r['total']} eligible"):
            st.write(r["why_better"])
            if r["no_data"]:
                st.warning(f"No data for: {', '.join(r['no_data'])} (neutral scores from country_overrides.yaml)")
            for f in r["factors"]:
                st.markdown(f"{badge(f.source, SOURCE_COLOR.get(f.source, '#475569'))} **{f.label}: "
                            f"{'no data' if f.score is None else f'{f.score:.0f}'}** — {f.reason}", unsafe_allow_html=True)
            st.caption(f"Best eligible university: {r['best_uni']}")


def compare_tab(results) -> None:
    pool = [r for r in results if r.eligible and r.campus_loaded]
    if len(pool) < 2:
        return st.info("Need at least two shortlisted universities.")
    a, b = st.columns(2)
    ra = a.selectbox("University A", pool, index=0, format_func=lambda x: x.partner.name)
    rb = b.selectbox("University B", pool, index=1, format_func=lambda x: x.partner.name)
    st.plotly_chart(radar([(ra, ra.partner.name), (rb, rb.partner.name)]), use_container_width=True)
    hi, lo = (ra, rb) if (ra.final or 0) >= (rb.final or 0) else (rb, ra)
    st.markdown(f"**{hi.partner.name} ({hi.final:.0f}) vs {lo.partner.name} ({lo.final:.0f}).** "
                f"Choosing {lo.partner.name}: {give_up(hi, lo)}")
    table = {"Pillar / factor": [], ra.partner.name: [], rb.partner.name: []}
    for k in PILLARS:
        table["Pillar / factor"].append(PILLAR_LABEL[k].upper())
        table[ra.partner.name].append(ra.pillars[k].score)
        table[rb.partner.name].append(rb.pillars[k].score)
        for fa, fb in zip(ra.pillars[k].factors, rb.pillars[k].factors):
            table["Pillar / factor"].append(f"  {fa.label}")
            table[ra.partner.name].append(fa.score)
            table[rb.partner.name].append(fb.score)
    st.dataframe(pd.DataFrame(table), hide_index=True, use_container_width=True)


def whatif_tab(world, results, prof: Profile) -> None:
    delta = st.slider("Budget change (%)", -50, 50, 20, 5)
    sens = sensitivity(world, prof, delta)
    st.dataframe(pd.DataFrame([{"New rank": s["new_rank"], "University": s["university"],
                                "Was": s["old_rank"] or "new", "Move": (f"▲{s['change']}" if (s["change"] or 0) > 0 else
                                                                         f"▼{-s['change']}" if s["change"] else "—"),
                                "Score": s["score"]} for s in sens]), hide_index=True, use_container_width=True)
    st.subheader("Why not X?")
    q = st.text_input("University name", placeholder="e.g. University of Tokyo")
    if q:
        st.write(why_not(results, q))


def health_tab(world) -> None:
    rows = []
    for api, role in config.VENDORS.items():
        h = http.HEALTH.get(api)
        rows.append({"API": api, "Feeds": role, "Status": h["status"] if h else "not needed this run",
                     "Latency (ms)": h["latency_ms"] if h else None, "Last called": h["last_called"] if h else "",
                     "Note": h["note"] if h else ""})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.caption(f"{len(config.VENDORS)} keyless API endpoints from 11 vendors · {len(http.HEALTH)} called this session · "
               f"mode: {http.mode()} · {len(world.errors)} degraded inputs")
    if world.errors:
        with st.expander("Degraded inputs (the app kept going with neutral / reweighted scores)"):
            st.json(world.errors)
    review = unmatched(world)
    if review:
        with st.expander(f"Needs review: {len(review)} partner names with no ROR/Wikidata match"):
            st.write(review)


def main() -> None:
    prof, offline, shortlist, live_partners = sidebar()
    st.title("SemesterScore")
    st.markdown("**Given my budget, academic interests and preferences, which Yonsei exchange destination should I apply to?**")
    st.warning(config.DISCLAIMER, icon="⚖️")
    if prof is None:
        return
    # Weights and comfort sliders only re-score; they don't change which data is fetched -> instant.
    neutral_prefs = prof.preferences.model_copy(update={"ideal_temp_c": 20, "city_size": "big",
                                                        "safety_importance": 3, "travel_appetite": 3})
    fetch_key = prof.model_copy(update={"pillar_weights": Profile.model_fields["pillar_weights"].default,
                                        "preferences": neutral_prefs}).model_dump_json()
    world = load_world(fetch_key, offline, shortlist, live_partners)
    results = score_all(world, prof)
    plan = make_plan(results, prof)
    st.caption(f"{config.ATTRIBUTION} Snapshot generated {world.meta['generated_at']}."
               + (f" ⚠ {world.meta['warning']}" if world.meta.get("warning") else ""))
    plc = plan.get("placement") or {}
    elig = sum(r.eligible for r in results)
    m = st.columns(4)
    m[0].metric("Placement score", f"{plc.get('score', 0):.0f} / {plc.get('max', 0)}")
    m[1].metric("Eligible partners", f"{elig} / {len(results)}")
    m[2].metric("Semester", f"{prof.semester} {config.SEMESTER_YEAR}")
    m[3].metric("APIs used", f"{len(http.HEALTH)} / {len(config.VENDORS)}")
    if not plan["picks"]:
        st.error("No eligible universities. " + " ".join(results[0].reasons if results else []))
        return
    tabs = st.tabs(["🗺️ Plan", "📋 Preference list", "🏛️ University", "🌍 Countries", "⚖️ Compare", "🎚️ What-if", "🩺 API health"])
    with tabs[0]:
        plan_cards(plan, results, prof)
    with tabs[1]:
        list_tab(plan)
    with tabs[2]:
        university_tab(world, results, plan, prof)
    with tabs[3]:
        countries_tab(world, results, prof)
    with tabs[4]:
        compare_tab(results)
    with tabs[5]:
        whatif_tab(world, results, prof)
    with tabs[6]:
        health_tab(world)


main()
