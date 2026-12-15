"""EV Infra Map India - Market vs Mandate (Team AIPANDA).   Run:  streamlit run app/streamlit_app.py

Consistency rule: every screen reads ONE plan object (plan.make_plan) and its resolved rows (plan.plan_view) for the
active scenario. The map, tables, site files and CSV exports therefore always show the same class, action and money.
"""
import json
import sys
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "app"))
from common import CONFIG, PROC, RAW, cfg  # noqa: E402
import plan as P  # noqa: E402
from p4_viability import stress_cases  # noqa: E402
from sitefile import ACTION_TEXT, reasons, site_file_html  # noqa: E402

st.set_page_config(page_title="EV Infra Map India - Market vs Mandate", page_icon="⚡", layout="wide")

COL = {"Market": "#2b6cb0", "Mandate": "#dd6b20", "Covered": "#a0aec0", "Low demand": "#d5dbe3",
       "Fund": "#2f855a", "Invite": "#2b6cb0", "Not now": "#dd6b20", "Redesign": "#9b2c2c", "Excluded": "#1a202c",
       "Stable": "#2f855a", "Mostly stable": "#d69e2e", "Uncertain": "#c53030",
       "high": "#2f855a", "medium": "#d69e2e", "low": "#c53030", "High": "#c53030", "Medium": "#d69e2e"}
SC_NAME = {"low": "low demand", "base": "base", "high": "high demand"}
CASES = {k: c["label"] for k, c in stress_cases().items()}
DEFAULTS = dict(budget=int(cfg()["default_budget_crore"]), sc="base", mode="Scenario",
                cases=["slow_3w", "low_3w_public", "acdc_split", "combined"],
                capital_only=True, gap="100 km", w_energy=0.5, w_equity=0.0, min_asp=0, exclude=[], force=[], reason="",
                private_entry=100, tiles=True)

st.markdown("""<style>
 .block-container {padding-top: 1.0rem;}
 .hero {background:#0b6e4f; color:#fff; border-radius:10px; padding:14px 20px; margin-bottom:10px;}
 .hero .big {font-size:1.9rem; font-weight:800; line-height:1.15;}
 .hero p {margin:6px 0 0; font-size:1.02rem;}
 .note {background:#fff5e5; border-left:4px solid #9a5b00; padding:8px 12px; border-radius:4px; font-size:0.9rem; margin-bottom:8px;}
 .bad {background:#fde8e8; border-left:4px solid #c53030; padding:8px 12px; border-radius:4px; font-size:0.92rem; margin-bottom:8px;}
</style>""", unsafe_allow_html=True)


# ------------------------------------------------------------------ data (cache keyed by the data build id)
def build_id():
    f = PROC / "build.json"
    return json.loads(f.read_text(encoding="utf-8"))["build_id"] if f.exists() else "dev"


@st.cache_data
def load(bid):
    rd = lambda n: json.loads((PROC / n).read_text(encoding="utf-8"))  # noqa: E731
    s = pd.read_csv(PROC / "sites.csv")
    ch = pd.read_csv(PROC / "chargers.csv")
    dd = pd.read_csv(PROC / "district_demand.csv")
    d = gpd.read_file(PROC / "districts.geojson")
    d["geometry"] = d.geometry.simplify(0.01, preserve_topology=True)
    d = d.merge(dd[["district", "evs_base", "chargers_official", "chargers_mapped"]], on="district")
    d["evs_per_official_charger"] = d.evs_base / d.chargers_official.replace(0, np.nan)
    nat = pd.read_csv(PROC / "national_states.csv")
    states = gpd.read_file(RAW / "states_geoboundaries.geojson")[["shapeName", "geometry"]]
    states["geometry"] = states.geometry.simplify(0.03, preserve_topology=True)
    states = states.merge(nat, on="shapeName")
    files = {n: rd(f"{n}.json") for n in ["funnel", "headline", "provenance", "demand_meta", "lookback", "sensitivity",
                                          "uncertainty", "validation", "comparison", "stress", "requirements_summary",
                                          "national_meta", "supply_meta", "build"]}
    req_d = pd.read_csv(PROC / "requirements_district.csv")
    req_c = pd.read_csv(PROC / "requirements_corridor.csv")
    infl = pd.read_csv(PROC / "record_influence.csv")
    vq = pd.read_csv(PROC / "verify_queue.csv")
    bc = pd.DataFrame(rd("budget_curve.json"))
    return s, ch, d, dd, nat, states, files, req_d, req_c, infl, vq, bc


@st.cache_data
def get_plan(bid, budget_cr, sc, w_energy, w_equity, gap, mode, cases, capital_only, min_asp, exclude, force):
    s = load(bid)[0]
    p = P.make_plan(s, budget_cr * 1e7, sc, w_energy, exclude, force, w_equity, gap, "robust" if mode == "Robust" else "scenario",
                    cases, capital_only, min_asp)
    v = P.plan_view(s, p)
    return p, v, P.summarise(v, p)


BID = build_id()
s, ch, districts, dd, nat, states, F, req_d, req_c, infl, vq, bcurve = load(BID)
proxy = F["demand_meta"]["stock_source"] != "VAHAN"
names = s.set_index("site_id")["name"].to_dict()
label = lambda i: f"{names.get(i, i)} ({i})"  # noqa: E731

# ------------------------------------------------------------------ sidebar (all controls in session state -> one reset)
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def reset():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v


with st.sidebar:
    st.markdown("### ⚡ EV Infra Map India")
    st.caption("Market vs Mandate · Uttar Pradesh pilot · Team AIPANDA")
    st.button("↺ Reset to defaults", on_click=reset, width="stretch")
    budget = st.slider("Public budget (₹ crore)", 1, 30, key="budget")
    sc = st.radio("Demand scenario", ["low", "base", "high"], horizontal=True, key="sc",
                  help="Changes EV numbers, growth, public-charging share and capture. Costs and prices are tested in the Stress tab.")
    mode = st.radio("Cost basis", ["Scenario", "Robust"], horizontal=True, key="mode",
                    help="Robust = each site is costed at its largest shortfall across the chosen stress cases, so the plan stays affordable if they happen.")
    if mode == "Robust":
        st.multiselect("Stress cases to protect against", [k for k in CASES if k != "base"], key="cases",
                       format_func=lambda k: CASES[k])
    capital_only = st.toggle("Capital grants only", key="capital_only",
                             help="Sites whose shortfall exceeds the build cost need operating support or a redesign; they are not funded by capital grants.")
    gap_txt = st.select_slider("Expressways: longest stretch without a charger", ["off", "50 km", "75 km", "100 km", "150 km"], key="gap")
    gap = 0 if gap_txt == "off" else int(gap_txt.split()[0])
    w_energy = st.slider("Priority: first-time access ⟷ energy delivered", 0.0, 1.0, step=0.1, key="w_energy")
    w_equity = st.slider("Extra priority for Aspirational Districts", 0.0, 2.0, step=0.25, key="w_equity")
    min_asp = st.number_input("Minimum funded sites in Aspirational Districts", 0, 20, key="min_asp")
    st.divider()
    st.markdown("**Officer override**")
    exclude = st.multiselect("Exclude sites (no land / no grid / local objection)", list(s.site_id), format_func=label, key="exclude")
    reason = st.text_input("Reason for exclusion (kept in the export)", key="reason") if exclude else ""
    force = st.multiselect("Commit sites (already promised)", list(s[s[f"cls_{sc}"] == "Mandate"].site_id), format_func=label, key="force")
    st.divider()
    tiles = st.toggle("Background map tiles (needs internet)", key="tiles")
    st.caption(f"Data build {F['build']['build_id']} · {F['build']['built']}")

cases = tuple(["base"] + list(st.session_state["cases"])) if mode == "Robust" else ("base",)
plan, view, summ = get_plan(BID, budget, sc, w_energy, w_equity, gap, mode, cases, capital_only, int(min_asp), tuple(exclude), tuple(force))
plan = dict(plan, reasons={i: reason for i in exclude})
feasible = plan["status"] == "Optimal"
vi = view.set_index("site_id")

st.markdown(
    "<div class='note'><b>Read this first.</b> Recommendations are <b>screening results</b>, not funding awards. "
    "Charger counts are official (BEE/MoP, 75 districts); exact locations are known for only "
    f"{F['funnel']['unique_stations']} stations. UP EV totals are VAHAN-based; the split across districts is "
    f"<b>{'estimated from population' if proxy else 'VAHAN by district'}</b>. Costs, prices and usage are sourced assumptions "
    "with low/base/high ranges (Data &amp; methods). Sites marked <b>verify first</b> change recommendation under a data test.</div>",
    unsafe_allow_html=True)
if not feasible:
    st.markdown(f"<div class='bad'><b>No feasible plan with these settings.</b> {plan['note']} Exports are disabled.</div>", unsafe_allow_html=True)
elif plan["note"]:
    st.markdown(f"<div class='note'>{plan['note']}</div>", unsafe_allow_html=True)

tabs = st.tabs(["India", "UP overview", "Map", "Budget planner", "Stress & robustness", "Requirements",
                "Site file", "Evidence & validation", "Data & methods"])

# ================================================================== India
with tabs[0]:
    nm = F["national_meta"]
    st.subheader("India: EV registrations vs public charging stations, by state")
    st.caption("Screening indicator = EVs registered in 2024 per public charging station installed by 1 Aug 2025 "
               "(annual flow ÷ installed stations; not fleet size, not utilisation). Source: MoRTH Lok Sabha USQ 3172 (07.08.2025), "
               "Annexures I-II. Telangana is not on VAHAN in this release (grey).")
    layer = st.radio("Colour states by", ["2024 EV registrations per public station", "Public stations (1 Aug 2025)",
                                          "Fast-charger share (last 5 years)"], horizontal=True)
    col = {"2024 EV registrations per public station": "reg2024_per_station", "Public stations (1 Aug 2025)": "public_stations_2025_08_01",
           "Fast-charger share (last 5 years)": "fast_share"}[layer]
    vals = states[col].dropna()
    bins = list(np.unique(np.quantile(vals, [0, .2, .4, .6, .8, 1])))
    palette = ["#fff5eb", "#fdd0a2", "#fd8d3c", "#e6550d", "#a63603"]

    def colour(val):
        if val is None or pd.isna(val):
            return "#cbd5e0"
        i = min(max(int(np.searchsorted(bins, val, side="right")) - 1, 0), len(palette) - 1)
        return palette[i]
    m0 = folium.Map(location=[22.5, 80], zoom_start=4, tiles="OpenStreetMap" if tiles else None)
    folium.GeoJson(states[["shapeName", col, "public_stations_2025_08_01", "ev_registrations_2024", "ocm_listings_sample", "geometry"]].to_json(),
                   style_function=lambda f: {"fillColor": colour(f["properties"][col]), "color": "#555", "weight": 0.6, "fillOpacity": 0.85},
                   tooltip=folium.GeoJsonTooltip(["shapeName", "public_stations_2025_08_01", "ev_registrations_2024", col, "ocm_listings_sample"],
                                                 aliases=["State/UT", "Public stations (1 Aug 2025)", "EVs registered 2024", layer,
                                                          "Listings with coordinates (OCM sample)"], localize=True)).add_to(m0)
    c1, c2 = st.columns([3, 2])
    with c1:
        st_folium(m0, height=560, width="stretch", returned_objects=[], key="india")
    with c2:
        a, b = st.columns(2)
        a.metric("Public stations, India", f"{nm['stations_total_reported']:,}", "1 Aug 2025 (BEE)", delta_color="off")
        b.metric("UP public stations", "2,326", f"{nat.loc[nat.shapeName == 'Uttar Pradesh', 'ev_registrations_2024'].iloc[0]:,.0f} EVs registered in 2024",
                 delta_color="off")
        t = nat[["shapeName", "public_stations_2025_08_01", "ev_registrations_2024", "reg2024_per_station", "fast_share", "ocm_listings_sample"]]
        st.dataframe(t.sort_values("reg2024_per_station", ascending=False).rename(columns={
            "shapeName": "State/UT", "public_stations_2025_08_01": "Stations", "ev_registrations_2024": "EVs 2024",
            "reg2024_per_station": "EVs 2024 / station", "fast_share": "Fast share", "ocm_listings_sample": "Mapped (sample)"}).round(2),
            hide_index=True, height=420, width="stretch")
    st.markdown("**Uttar Pradesh is the deep pilot:** the most EVs registered in 2024 of any state and one of the highest pressure ratios. "
                "The other tabs show the full Market vs Mandate analysis for UP; the same pipeline runs for any state with a "
                "configuration file (Data & methods → Scaling). High ratios flag states for review; they do not certify local access gaps.")

# ================================================================== UP overview
with tabs[1]:
    st.markdown(f"""<div class='hero'><div class='big'>₹{budget} crore → {summ['sites']} sites that would not be built without support</div>
    <p>{summ['towns']} towns and {summ['corridor']} expressway points ({SC_NAME[sc]} scenario, cost basis: {view.cost_basis.iloc[0]}).
    About <b>{summ['energy']:,.0f} kWh/day</b> of new public charging by 2028 and <b>{summ['access']:,.0f} EV owners</b> with their first
    working public charger in reach. {summ['invite']} profitable sites are left to private bids at no public cost.</p></div>""", unsafe_allow_html=True)
    c = st.columns(5)
    cls_counts = s[f"cls_{sc}"].value_counts()
    c[0].metric("Candidate sites", len(s), f"{(s.kind == 'corridor').sum()} expressway points", delta_color="off")
    c[1].metric("Market (invite private bids)", int(cls_counts.get("Market", 0)))
    c[2].metric("Mandate (need support)", int(cls_counts.get("Mandate", 0)))
    c[3].metric("Covered / low demand", int(cls_counts.get("Covered", 0) + cls_counts.get("Low demand", 0)))
    elig = s[(s[f"cls_{sc}"] == "Mandate") & (s[f"operating_gap_{sc}"] <= 0)]
    c[4].metric("Support for every capital-eligible Mandate site", f"₹{elig[f'shortfall_{sc}'].sum()/1e7:.1f} cr", f"{len(elig)} sites", delta_color="off")

    st.subheader("Same money, different rules")
    pe = st.slider("If a site is profitable, the chance a private operator builds it anyway (%)", 0, 100, step=10, key="private_entry",
                   help="Applied to every rule. 100% = a grant to a profitable site adds nothing; 50% = it adds half of that site's energy.")
    comp, flat_ids = P.comparison(s, budget * 1e7, sc, pe / 100, plan)
    show = comp[["sites", "spent_cr", "to_market_or_served_cr", "additional_energy", "additional_access", "energy_per_crore", "asp_sites"]].copy()
    show.columns = ["Sites", "₹ crore spent", "₹ crore to sites already profitable or served", "Additional kWh/day (2028)",
                    "Additional EV owners with first access", "kWh/day per ₹ crore", "Sites in Aspirational Districts"]
    st.dataframe(show.round(1), width="stretch")
    st.caption("Fair test: the optimiser and the four simple rules use the same eligible sites and the same site-specific support. "
               "The flat-grant ratio rule gives ₹45 lakh per town to the largest towns of the districts with most EVs per listed charger. "
               "Finding: pricing each site matters far more than the optimiser itself; the optimiser adds the rules (expressway spacing, "
               "overrides, robustness, equity).")

    lb = F["lookback"]
    st.subheader("Reality check")
    r1, r2, r3 = st.columns(3)
    r1.metric("FAME-II chargers in UP reported operational", "456 of 937", "48.7% of approved · MHI RS USQ 3911, data 1 Mar 2026", delta_color="off")
    r2.metric("Official stations at sites the market already serves", f"{lb['in_market_sites'] + lb['in_covered_sites']:,.0f} of 2,326",
              f"{lb['outside_candidate_catchments']:,.0f} outside every candidate area", delta_color="off")
    r3.metric("Mandate sites with no working charger expected", f"{lb['mandate_sites_without_working_charger']} of {lb['mandate_sites']}", "base scenario",
              delta_color="off")
    st.caption(lb["fame2_statement"] + " " + lb["caveat"])

    g = s.scenario_count
    g1, g2, g3 = st.columns(3)
    g1.metric("🟢 Build now: recommended in all 3 demand scenarios", int((g == 3).sum()))
    g2.metric("🟡 Depends on assumptions (2 of 3)", int((g == 2).sum()))
    g3.metric("⚪ Wait and watch (1 of 3)", int((g == 1).sum()))
    st.caption("Recommended = invite private bid (Market) or fund. Groups use the default settings in each scenario.")

# ================================================================== Map
with tabs[2]:
    mode_map = st.radio("Colour sites by", ["Action in this plan", "Market vs Mandate", "Stability (joint test)", "Verify first",
                                            "Flat-grant ratio rule vs this plan"], horizontal=True)
    lay = st.multiselect("Layers", ["Sites", "Mapped public chargers", "District shading: EVs per official station"],
                         default=["Sites", "Mapped public chargers", "District shading: EVs per official station"])
    m = folium.Map(location=[26.9, 80.6], zoom_start=7, tiles="OpenStreetMap" if tiles else None, control_scale=True)
    if "District shading: EVs per official station" in lay:
        vmax = districts.evs_per_official_charger.quantile(0.95)
        folium.GeoJson(districts[["district", "evs_base", "chargers_official", "chargers_mapped", "evs_per_official_charger", "geometry"]].to_json(),
                       style_function=lambda f: {"fillColor": "#c53030", "color": "#718096", "weight": 0.6,
                                                 "fillOpacity": 0.04 + 0.32 * min((f["properties"]["evs_per_official_charger"] or 0) / vmax, 1)},
                       tooltip=folium.GeoJsonTooltip(["district", "evs_base", "chargers_official", "chargers_mapped", "evs_per_official_charger"],
                                                     aliases=["District", "EVs (estimate)", "Official stations (1 Aug 2025)",
                                                              "Stations with known location", "EVs per official station"], localize=True)).add_to(m)
    if "Sites" in lay:
        for _, r in s.iterrows():
            v = vi.loc[r.site_id]
            if mode_map == "Action in this plan":
                colour_ = COL.get(v.action, "#999")
            elif mode_map == "Market vs Mandate":
                colour_ = COL.get(v.cls, "#999")
            elif mode_map == "Stability (joint test)":
                colour_ = COL.get(r.stability, "#999")
            elif mode_map == "Verify first":
                colour_ = COL.get(r.verify_level, "#cbd5e0") if r.verify_first else "#cbd5e0"
            else:
                if not (v.action == "Fund" or r.site_id in flat_ids):
                    continue
                colour_ = "#2f855a" if v.action == "Fund" else "#c53030"
            why = "<br>".join(f"• {x}" for x in reasons(r, v, sc))
            pop = (f"<b>{r['name']}</b> ({r.site_id}) · {r.district}<br><b>{v.cls}</b> · {ACTION_TEXT.get(v.action, '')}<br>"
                   f"Shortfall ₹{v.shortfall/1e5:,.1f} lakh · support in this plan ₹{v.support_allocated/1e5:,.1f} lakh<br>"
                   f"P(Market) {r.p_market:.0%} · {r.stability}{' · <b>verify first</b>' if r.verify_first else ''}<br><small>{why}</small>")
            folium.CircleMarker([r.lat, r.lon], radius=3.5 + min(v.demand / 1500, 9), color=colour_, weight=1, fill=True, fill_opacity=0.85,
                                tooltip=f"{r['name']} · {v.cls} · {v.action}", popup=folium.Popup(pop, max_width=360)).add_to(m)
    if "Mapped public chargers" in lay:
        for _, r in ch.iterrows():
            listed = f"{r.raw_power_kw:,.0f}" if pd.notna(r.raw_power_kw) else "-"
            folium.CircleMarker([r.lat, r.lon], radius=3, color="#1a202c" if r.counts_as_public else "#a0aec0", fill=True, fill_opacity=1,
                                tooltip=f"Charger: {r['name']} · {r.power_kw:,.0f} kW used ({listed} kW listed) · {r.access} · "
                                        f"trust {r.trust} ({r.trust_band}){' · power corrected' if r.power_flag else ''}").add_to(m)
    legend = {"Action in this plan": "🟢 Fund · 🔵 Invite private bid · 🟠 Needs support, not in budget · 🟥 Redesign · ⚫ Excluded · ⚪ Covered / low demand",
              "Market vs Mandate": "🔵 Market · 🟠 Mandate · ⚪ Covered · light grey = low demand",
              "Stability (joint test)": "🟢 Stable (same class in ≥80% of 400 draws) · 🟡 Mostly stable (≥60%) · 🔴 Uncertain",
              "Verify first": "🔴 High priority · 🟡 Medium · grey = no test changes the recommendation",
              "Flat-grant ratio rule vs this plan": f"🟢 This plan · 🔴 Flat-grant ratio rule (same ₹{budget} crore)"}[mode_map]
    st.caption(legend + " · Black dots = mapped public chargers (grey = restricted access). Circle size = demand. Click a site for its reasons.")
    st_folium(m, height=640, width="stretch", returned_objects=[], key="upmap")

# ================================================================== Budget planner
with tabs[3]:
    st.subheader(f"Plan: ₹{budget} crore · {SC_NAME[sc]} scenario · cost basis {view.cost_basis.iloc[0]}")
    a, b, c3, d4 = st.columns(4)
    a.metric("Sites funded", summ["sites"], f"{summ['towns']} towns · {summ['corridor']} expressway", delta_color="off")
    b.metric("Budget used", f"₹{summ['spent_cr']:.2f} cr")
    c3.metric("New public charging (2028)", f"{summ['energy']:,.0f} kWh/day")
    d4.metric("EV owners gaining first access", f"{summ['access']:,.0f}")
    pv = view[view.action == "Fund"].merge(s[["site_id", "group", "stability", "verify_level"]], on="site_id")
    cols = {"site_id": "Site", "name": "Name", "district": "District", "kind": "Type", "design": "Design", "shortfall": "Shortfall ₹",
            "support_allocated": "Support in plan ₹", "first_viable": "Viable without support from", "served": "kWh/day (2028)",
            "new_access": "First-access EV owners", "group": "Scenario group", "stability": "Stability", "verify_level": "Verify first"}
    table = pv[list(cols)].rename(columns=cols).sort_values("Support in plan ₹")
    st.dataframe(table.round(0), width="stretch", hide_index=True, height=360)
    if exclude or force:
        base_p, base_v, base_s = get_plan(BID, budget, sc, w_energy, w_equity, gap, mode, cases, capital_only, int(min_asp), (), ())
        added, removed = set(plan["chosen"]) - set(base_p["chosen"]), set(base_p["chosen"]) - set(plan["chosen"])
        st.markdown("#### Override receipt")
        st.write(f"Excluded: {', '.join(label(i) for i in exclude) or '-'}" + (f" — reason: *{reason}*" if reason else " — **please add a reason**"))
        st.write(f"Committed: {', '.join(label(i) for i in force) or '-'}")
        st.write(f"Dropped from the plan: {', '.join(label(i) for i in removed) or '-'} · Added instead: {', '.join(label(i) for i in added) or '-'}")
        st.write(f"Energy {base_s['energy']:,.0f} → {summ['energy']:,.0f} kWh/day · first access {base_s['access']:,.0f} → {summ['access']:,.0f} "
                 f"EV owners · budget used ₹{base_s['spent_cr']:.2f} → ₹{summ['spent_cr']:.2f} cr")
    export = view.merge(s[["site_id", "group", "stability", "verify_level", "verify_reasons"]], on="site_id")
    export = export[export.action.isin(["Fund", "Excluded"])].assign(
        override_reason=lambda x: np.where(x.action == "Excluded", reason, ""),
        settings=f"budget {budget} cr; {sc}; {mode}; expressway gap {gap_txt}; capital-only {capital_only}; build {BID}")
    if feasible:
        st.download_button("⬇ Download plan (CSV)", export.to_csv(index=False), f"plan_{budget}cr_{sc}_{mode.lower()}.csv")
    else:
        st.button("⬇ Download plan (CSV)", disabled=True, help="Disabled: the plan is infeasible with these settings.")
    st.markdown("#### What each extra crore buys (base scenario, default rules)")
    fig = go.Figure()
    fig.add_scatter(x=bcurve.budget_cr, y=bcurve.energy, name="kWh/day (2028)", mode="lines+markers", line_color="#0b6e4f")
    fig.add_scatter(x=bcurve.budget_cr, y=bcurve.access, name="first-access EV owners", mode="lines+markers", yaxis="y2", line_color="#dd6b20")
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Budget (₹ crore)",
                      yaxis=dict(title="kWh/day"), yaxis2=dict(title="EV owners", overlaying="y", side="right"), legend=dict(orientation="h", y=-0.3))
    st.plotly_chart(fig, width="stretch")
    with st.expander(f"Invite private bids: {summ['invite']} profitable sites (no subsidy; help with land, permits, grid)"):
        mk = view[view.action == "Invite"].sort_values("npv", ascending=False)
        st.dataframe(mk[["site_id", "name", "district", "area", "design", "demand", "npv"]].rename(
            columns={"demand": "Demand kWh/day 2026", "npv": "Operator NPV ₹"}).round(0), width="stretch", hide_index=True)
    with st.expander(f"Redesign or defer: {summ['redesign']} sites whose shortfall exceeds the build cost"):
        st.dataframe(view[view.action == "Redesign"][["site_id", "name", "district", "shortfall", "capital_support", "operating_gap"]].round(0),
                     width="stretch", hide_index=True)

# ================================================================== Stress & robustness
with tabs[4]:
    st.subheader("If we commit to this list today, what could it cost?")
    fx = P.fixed_plan_stress(s, plan["chosen"], [k for k in CASES if k != "base"])
    fx["over_budget"] = fx.support_cr > budget
    fig = go.Figure(go.Bar(x=fx.support_cr, y=fx.label, orientation="h", marker_color=np.where(fx.over_budget, "#c53030", "#0b6e4f"),
                           text=[f"₹{val:.1f} cr" for val in fx.support_cr], textposition="outside"))
    fig.add_vline(x=budget, line_dash="dash", annotation_text=f"budget ₹{budget} cr")
    fig.update_layout(height=360, margin=dict(l=10, r=40, t=10, b=10), xaxis_title="Support the same sites would need (₹ crore)")
    st.plotly_chart(fig, width="stretch")
    st.dataframe(fx.rename(columns={"label": "Stress case", "support_cr": "₹ crore", "still_mandate": "Still need support",
                                    "turn_market": "Become profitable", "recheck_need": "Re-check need",
                                    "over_budget": "Over budget"}).drop(columns=["case"]).round(2), width="stretch", hide_index=True)
    st.caption("Sites that turn profitable need no support; sites that stop looking needed are flagged for re-checking, not silently dropped. "
               "To protect the budget, switch the sidebar Cost basis to Robust.")
    u = F["uncertainty"]
    st.subheader("All uncertain inputs at once (joint test, 400 draws)")
    q1, q2, q3 = st.columns(3)
    pc = u["default_plan_support_cr_p10_p50_p90"]
    q1.metric(f"Default ₹{F['headline']['budget_cr']:.0f} cr list: support needed P10-P90", f"₹{pc[0]:.1f}-{pc[2]:.1f} cr", f"median ₹{pc[1]:.1f} cr", delta_color="off")
    q2.metric("Chance the default list exceeds its budget", f"{u['p_default_plan_over_budget']:.0%}")
    q3.metric("Sites with a stable class", u["sites_by_stability"].get("Stable", 0), f"of {len(s)} (same class in ≥80% of draws)", delta_color="off")
    sr = F["stress"]["robust_plan"]
    st.markdown(f"**Robust alternative (default stress cases):** {sr['summary']['sites']} sites for ₹{F['stress']['budget_cr']:.0f} crore, each costed at its "
                f"worst case across: {', '.join(CASES[c] for c in sr['cases_used'] if c != 'base').lower()}.")
    sens = F["sensitivity"]
    sv = pd.DataFrame(sens["runs"])
    piv = sv.pivot_table(index="label", columns="side", values="shortfall_cr")
    piv["swing"] = (piv["high"] - piv["low"]).abs()
    piv = piv.sort_values("swing")
    base_sub = sens["base"]["shortfall_cr"]
    st.subheader("Which assumption matters most? (one at a time)")
    fig3 = go.Figure()
    fig3.add_bar(y=piv.index, x=piv["low"] - base_sub, base=base_sub, orientation="h", name="assumption at LOW value", marker_color="#2b6cb0")
    fig3.add_bar(y=piv.index, x=piv["high"] - base_sub, base=base_sub, orientation="h", name="assumption at HIGH value", marker_color="#dd6b20")
    fig3.add_vline(x=base_sub, line_dash="dot")
    fig3.update_layout(barmode="overlay", height=440, xaxis_title="Support needed for all capital-eligible Mandate sites (₹ crore)",
                       margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig3, width="stretch")
    st.caption(f"Most influential: {piv.index[-1].lower()}. That is the first number to pin down with real operator data.")

# ================================================================== Requirements
with tabs[5]:
    st.subheader("Charger requirement estimates (physical capacity, not funding)")
    yr = st.radio("Year", [2026, 2027, 2030], horizontal=True, index=2)
    rs = F["requirements_summary"]["by_scenario_year"][sc][str(yr)]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(f"Public demand {yr}", f"{rs['demand_mwh_day']:,.0f} MWh/day")
    k2.metric("Unmet (today's supply)", f"{rs['gap_mwh_day']:,.0f} MWh/day")
    k3.metric("Standard-hub equivalents", f"{rs['hubs_total']:,}")
    k4.metric("…at sites needing public support", f"{rs['hubs_public_support']:,}", f"{rs['hubs_private']:,} at profitable sites", delta_color="off")
    rdist = req_d[(req_d.scenario == sc) & (req_d.year == yr)].sort_values("hubs_total", ascending=False)
    st.dataframe(rdist.drop(columns=["scenario", "year"]).rename(columns={
        "demand_mwh_day": "Demand MWh/day", "gap_mwh_day": "Unmet MWh/day", "hubs_total": "Hub-equivalents", "hubs_private": "…profitable sites",
        "hubs_public_support": "…need support", "sites_needing_capacity": "Sites needing capacity", "ac_energy_share": "Slow-AC share",
        "evs_rural_dispersed_2025": "Rural/dispersed EVs (not in any town)"}).round(2), width="stretch", hide_index=True, height=360)
    rc = req_c[(req_c.scenario == sc) & (req_c.year == yr)]
    st.markdown("**Expressways**")
    cg = P.corridor_gaps(s, view)
    st.dataframe(rc.drop(columns=["scenario", "year"]).merge(cg, on="corridor", how="left").rename(columns={
        "gap_before_km": "Longest gap today (km)", "gap_after_km": "Longest gap with this plan (km)"}).round(1), width="stretch", hide_index=True)
    st.download_button("⬇ District requirements (all years and scenarios, CSV)", req_d.to_csv(index=False), "requirements_district.csv")
    st.caption(F["requirements_summary"]["note"])

# ================================================================== Site file + record inspector
with tabs[6]:
    order = list(view[view.action == "Fund"].site_id) + [i for i in s.site_id if i not in set(plan["chosen"])]
    pick = st.selectbox("Choose a site", order, format_func=label)
    r = s.set_index("site_id").loc[pick].copy()
    r["site_id"] = pick
    v = vi.loc[pick]
    page = site_file_html(r, v, plan, "VAHAN by district" if not proxy else "district split estimated (VAHAN pending)", BID)
    if feasible:
        st.download_button("⬇ Download site file (open, then Print → Save as PDF)", page, f"site_file_{pick}.html", mime="text/html")
    with st.expander("Record inspector: the charger records behind this site's supply", expanded=bool(r.chargers_in_radius)):
        ids = [x for x in str(r.mapped_ids_in_radius).split("; ") if x and x != "nan"]
        if ids:
            rec = ch[ch.station_id.isin(ids)][["station_id", "name", "sources", "source_ids", "raw_power_kw", "power_kw", "power_note",
                                               "access", "access_detail", "trust", "trust_band"]]
            st.dataframe(rec.rename(columns={"raw_power_kw": "Listed kW (raw)", "power_kw": "kW used"}), hide_index=True, width="stretch")
            ii = infl[infl.station_id.isin(ids) & (infl.sites_changing_class > 0)]
            if len(ii):
                st.markdown("**Influence test** (remove the record, or restore its raw listed value):")
                st.dataframe(ii[["name", "test", "sites_changing_class", "changes"]], hide_index=True, width="stretch")
        else:
            st.write("No mapped public charger in reach.")
        st.write(f"Official district stations placed here (modelled, shared between overlapping areas): {r.official_expected:.1f} in reach · "
                 f"working share assumed {F['supply_meta']['availability_weight_official']:.0%} · {F['supply_meta']['kw_official']:.0f} kW each.")
    st.iframe(page, height=1000)

# ================================================================== Evidence & validation
with tabs[7]:
    val = F["validation"]
    st.subheader("Validation against independent observations")
    v1, v2, v3 = val["V1_district"], val["V2_revealed_market"], val["V3_registrations"]
    e1, e2, e3 = st.columns(3)
    e1.metric("V1 District station counts (75 districts)", f"ρ = {v1['spearman_evs_vs_official_chargers']:.2f}", "rank correlation", delta_color="off")
    e2.metric("V2 Where operators already built", f"AUC {v2['auc_npv_without_supply']:.2f}", f"{v2['sites_with_mapped_charger']} sites, directional", delta_color="off")
    e3.metric("V3 Registrations check", f"{v3['ratio']:.2f}×", "vs MoRTH 2024 registrations", delta_color="off")
    st.caption(f"V1: district EV estimate vs official stations ρ {v1['spearman_evs_vs_official_chargers']:.2f}; town-level demand "
               f"ρ {v1['spearman_model_demand_vs_official_chargers']:.2f}; population alone ρ {v1['spearman_population_vs_official_chargers']:.2f}. "
               f"V2: population alone AUC {v2['auc_population_only']:.2f}. V3: implied gross EV additions ÷ 378,400 registrations in 2024.")
    st.caption(v1["reading"] + " V2 uses a business case computed WITHOUT existing supply, so the observation does not enter the prediction; "
               "the sample is small, read it as directional. AUC 0.5 = no skill, 1.0 = perfect.")
    st.subheader("Does one record or one placement choice change the answer?")
    st.dataframe(pd.Series(val["allocation_tests"]).rename("Sites changing class").to_frame(), width="stretch")
    st.dataframe(infl[infl.sites_changing_class > 0][["name", "district", "test", "raw_power_kw", "power_kw", "sites_changing_class", "changes"]]
                 .rename(columns={"raw_power_kw": "Listed kW", "power_kw": "kW used"}), hide_index=True, width="stretch")
    st.subheader(f"Verify-first queue: {val['verify_first_sites']} sites ({val['verify_high']} high priority)")
    st.dataframe(vq.head(40), hide_index=True, width="stretch", height=360)
    st.download_button("⬇ Field-check list (CSV)", (PROC / "fieldcheck_sample.csv").read_text(encoding="utf-8"), "fieldcheck_list.csv")
    fn = F["funnel"]
    st.subheader("Charger data funnel")
    steps = ["Raw records (India export + OSM)", "Inside UP", "Unique stations", "Counted as public supply"]
    fig = go.Figure(go.Funnel(y=steps, x=[fn["raw_total"], fn["valid_in_state"], fn["unique_stations"], fn["counted_public"]], marker_color="#0b6e4f"))
    fig.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"{fn['restricted_access']} restricted-access listings shown on the map but not counted; {fn['power_flagged']} implausible power "
               f"records corrected (e.g. a 1,200 kW × 9 listing in Lucknow); {fn['power_imputed']} without power use the default.")

# ================================================================== Data & methods
with tabs[8]:
    st.subheader("Method")
    st.markdown("""
1. **Chargers.** Official BEE/MoP counts for all 75 UP districts (2,326) + every listing with coordinates (OpenStreetMap, Open Charge Map).
   Duplicates merged (≤50 m, or ≤150 m with matching name/operator); implausible power ratings corrected and flagged; restricted-access
   listings not counted; unmapped official stations placed at OSM fuel stations of their district, each counted once.
2. **Demand.** District EVs (VAHAN-based state totals split by population) → towns get an urban share, the rural remainder is kept apart →
   kWh/day = vehicles × km/day × kWh/km × public-charging share, grown to 2030+ per segment, in low/base/high scenarios.
3. **Economics.** Two station designs (standard hub, neighbourhood point). Energy sold = capture × demand × K/(K+existing supply), capped.
   10-year operator NPV. **Market** = needed and profitable (invite bids); **Mandate** = needed, not profitable (shortfall = support to break even,
   capital part ≤ build cost); **Covered**; **Low demand**.
4. **Plans.** Integer programme (PuLP/CBC): maximise new energy and first-time access within the budget; rules for expressway spacing,
   capital-only grants, Aspirational Districts, officer exclusions/commitments; scenario or robust costing.
5. **Robustness.** 3 demand scenarios, 8 stress cases on a fixed list, 26 one-at-a-time runs, 400 joint draws, record-influence and
   placement tests, verify-first queue.
6. **Validation.** District station counts, revealed market, registrations consistency (Evidence & validation tab).
""")
    st.subheader("Where every layer comes from")
    st.dataframe(pd.DataFrame(F["provenance"]), width="stretch", hide_index=True)
    st.subheader("Assumptions (low / base / high, with sources)")
    st.dataframe(pd.read_csv(CONFIG / "assumptions.csv"), width="stretch", hide_index=True, height=320)
    st.subheader("Scaling to other states and to India")
    st.markdown("""
* **One configuration file per state** (`config/<state>.yaml`: name, projection, aspirational districts, aliases) and the same assumptions table.
  All inputs are national datasets (BEE/MoP counts, VAHAN, OSM, Open Charge Map, geoBoundaries, Census). A full state run takes a few minutes on a laptop.
* **National layer already live** (India tab): 36 states/UTs from official replies; any state can be opened for the detailed pilot.
* **Data feeds next:** district VAHAN extracts (MoRTH), OCPI usage feeds from operators of funded sites (fills the utilisation gap MHI has
  acknowledged), DISCOM feeder/transformer capacity, PM E-DRIVE tender results to calibrate costs.
* **Learning loop:** every recommendation keeps an ID; invited, bid, commissioned and observed use are recorded and the model is re-calibrated each year.
""")
    st.caption("Software built with AI assistance (Claude, Anthropic); an independent review of an earlier version was prepared with OpenAI Codex. "
               "Data choices, assumptions and validation are the team's responsibility.")
