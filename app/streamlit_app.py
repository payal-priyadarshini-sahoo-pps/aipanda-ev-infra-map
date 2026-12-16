"""EV Infra Map India - Market vs Mandate (Team AIPANDA).   Run:  streamlit run app/streamlit_app.py

Design and layout: Tejas (frontend branch). Model wiring: every page reads ONE plan object (plan.make_plan) and its
resolved rows (plan.plan_view) for the active scenario, so map, tables, site files and exports always agree.
"""
import html as _html
import json
import sys
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "app"))
from common import PROC, CONFIG, RAW  # noqa: E402
import plan as P  # noqa: E402
from p4_viability import stress_cases  # noqa: E402
from sitefile import ACTION_TEXT, reasons, site_file_html  # noqa: E402
from ui import (CSS, COL, INK, PLOTLY_LAYOUT, brand, page_head, section, strip, compare_tile, split_tile,  # noqa: E402
                certainty_tile, reality_tile, first_sites_tile, steps_html, side, legend_rows, skeleton, state,
                footer, scenario_card, map_loader, dtable, cbar, info_badge, pop_head, pop_label, pop_ends, site_row_caption,
                splash, busy_pill, BUSY_JS)
from boot_splash import install as _install_splash  # noqa: E402

HTML_SPLASH = _install_splash()

st.set_page_config(page_title="EV Infra Map · Market vs Mandate", page_icon=str(ROOT / "app" / "favicon.png"),
                   layout="wide", initial_sidebar_state="collapsed")
with st.container(key="boot"):
    splash_slot = st.empty()
    if not st.session_state.get("_splashed"):
        st.session_state._splashed = True
        if not HTML_SPLASH:
            splash_slot.markdown(splash(), unsafe_allow_html=True)
    st.markdown(busy_pill(), unsafe_allow_html=True)
    st.iframe(BUSY_JS, height=1)
st.html(CSS)
# Streamlit Cloud adds a header bar that sits over the page navigation and swallows clicks: hide it (kept here, in the
# main script, so a redeploy applies it even while ui.py is still cached in the running process)
st.html("<style>header[data-testid=\"stHeader\"], [data-testid=\"stToolbar\"] { display: none !important; }</style>")

SCN = ["low", "base", "high"]
SCN_NAME = {"low": "Low demand", "base": "Base case", "high": "High demand"}
SCN_DESC = {"low": "Fewer EVs, slower growth, less public charging", "base": "VAHAN-based stock and trend growth",
            "high": "More EVs, faster growth, more public charging"}
SCN_LINE = {"low": "#b4b8bf", "base": "#6b7079", "high": INK}
PAGES = ["Overview", "India", "Map", "Planner", "Scenarios", "Stress", "Requirements", "Site file", "Evidence", "Method"]
CASES = {k: c["label"] for k, c in stress_cases().items()}
DEFAULT_CASES = ["slow_3w", "low_3w_public", "acdc_split", "combined"]
esc = _html.escape


def build_id():
    f = PROC / "build.json"
    return json.loads(f.read_text(encoding="utf-8"))["build_id"] if f.exists() else "dev"


@st.cache_data(show_spinner=False)
def load(bid):
    rd = lambda n: json.loads((PROC / n).read_text(encoding="utf-8"))  # noqa: E731
    s = pd.read_csv(PROC / "sites.csv")
    ch = pd.read_csv(PROC / "chargers.csv")
    dd = pd.read_csv(PROC / "district_demand.csv")
    d = gpd.read_file(PROC / "districts.geojson")
    d["geometry"] = d.geometry.simplify(0.01, preserve_topology=True)
    d = d.merge(dd[["district", "evs_base", "chargers_official", "chargers_mapped"]], on="district")
    d["evs_per_official"] = d.evs_base / d.chargers_official.replace(0, np.nan)
    nat = pd.read_csv(PROC / "national_states.csv")
    states = gpd.read_file(RAW / "states_geoboundaries.geojson")[["shapeName", "geometry"]]
    states["geometry"] = states.geometry.simplify(0.03, preserve_topology=True)
    states = states.merge(nat, on="shapeName")
    F = {n: rd(f"{n}.json") for n in ["funnel", "headline", "provenance", "demand_meta", "lookback", "sensitivity", "uncertainty",
                                      "validation", "stress", "requirements_summary", "national_meta", "supply_meta", "build"]}
    T = {n: pd.read_csv(PROC / f"{n}.csv") for n in ["requirements_district", "requirements_corridor", "record_influence", "verify_queue"]}
    return s, ch, d, dd, nat, states, F, T


@st.cache_data(show_spinner=False)
def get_plan(bid, budget_cr, sc, w_energy, w_equity, gap, mode, cases, capital_only, min_asp, exclude, force):
    s = load(bid)[0]
    p = P.make_plan(s, budget_cr * 1e7, sc, w_energy, exclude, force, w_equity, gap, mode, cases, capital_only, min_asp)
    v = P.plan_view(s, p)
    return p, v, P.summarise(v, p)


@st.cache_data(show_spinner=False)
def get_comparison(bid, pe, plan_args):
    """Fair comparison for the plan defined by plan_args (the exact get_plan arguments)."""
    s = load(bid)[0]
    pl = get_plan(bid, *plan_args)[0]
    return P.comparison(s, plan_args[0] * 1e7, plan_args[1], pe, pl)


@st.cache_data(show_spinner=False)
def budget_curve(bid, sc, w_energy, w_equity, gap, budgets):
    rows = []
    for b in budgets:
        _, _, sm = get_plan(bid, b, sc, w_energy, w_equity, gap, "scenario", ("base",), True, 0, (), ())
        rows.append(dict(budget=b, sites=sm["sites"], kwh=sm["energy"], access=sm["access"], spent=sm["spent_cr"]))
    return rows


def topbar(nav_enabled=True):
    with st.container(key="topbar"):
        c_brand, c_nav, c_right = st.columns([0.95, 4.6, 0.85], vertical_alignment="center")
        with c_brand:
            st.markdown(brand(), unsafe_allow_html=True)
        page = st.session_state.get("page", "Overview")
        with c_nav:
            if nav_enabled:
                picked = st.segmented_control("Navigation", PAGES, default=page, key="nav", label_visibility="collapsed")
                page = picked or page
        return page, c_right


BID = build_id()
try:
    s, ch, districts, dd, nat, states, F, T = load(BID)
except Exception as err:  # results missing or unreadable
    topbar(nav_enabled=False)
    st.markdown(state("The results could not be loaded",
                      "The app reads data/processed, written by the pipeline. Run pipeline/run_all.py, then try again."
                      f"<br><br><code>{type(err).__name__}: {err}</code>"), unsafe_allow_html=True)
    if st.button("Try again", type="primary"):
        st.cache_data.clear()
        st.rerun()
    st.stop()

funnel, headline, lb = F["funnel"], F["headline"], F["lookback"]
proxy = F["demand_meta"]["stock_source"] != "VAHAN"
names = s.set_index("site_id")["name"].to_dict()
label = lambda i: f"{names[i]} · {i}"  # noqa: E731
N_OFF = int(dd.chargers_official.sum())
DATA_NOTE = ("Screening results, not funding awards. State EV totals are VAHAN-based; the split across districts is "
             + (f"from VAHAN registrations for {F['demand_meta'].get('vahan_districts', 0)} districts and "
                + (f"predicted by a ridge-regression model trained on those districts (leave-one-out tested) for the other {F['demand_meta']['ml_districts']}. "
                   if F["demand_meta"].get("ml_districts") else "estimated from population for the rest. ")
                if F["demand_meta"].get("vahan_districts") else
                "estimated from population until district VAHAN data is added. " if proxy else "from district VAHAN data. ")
             + f"Charger counts are official (BEE/MoP); exact locations are known for {funnel['unique_stations']} of {N_OFF:,}.")
si = s.set_index("site_id")

# ------------------------------------------------------------------ header
page, c_right = topbar()
st.session_state.page = page
with c_right:
    st.markdown(info_badge(
        "District EVs estimated" if proxy else "VAHAN district data", proxy, DATA_NOTE,
        [("Mapped charger points", f"{funnel['unique_stations']} of {N_OFF:,}"), ("Data build", F["build"]["build_id"]),
         ("Pipeline run", F["build"]["built"]), ("Costs and tariffs", "Sourced ranges, tested")]), unsafe_allow_html=True)

# ------------------------------------------------------------------ planning inputs
PRIORITY_DEFAULTS = {"pr_energy": 0.5, "pr_equity": 0.0, "pr_gap": "100 km", "pr_minasp": 0, "pr_capital": True,
                     "pr_robust": False, "pr_cases": DEFAULT_CASES}
for k, v in PRIORITY_DEFAULTS.items():
    st.session_state.setdefault(k, v)
st.session_state.setdefault("pe", 100)


def reset_priorities():
    for k, v in PRIORITY_DEFAULTS.items():
        st.session_state[k] = v


def clear_override():
    st.session_state["ex"], st.session_state["fo"], st.session_state["ex_reason"] = [], [], ""


n_custom = sum(st.session_state[k] != v for k, v in PRIORITY_DEFAULTS.items())
custom = n_custom > 0
_e = st.session_state.pr_energy
ENERGY_TXT = "Balanced" if abs(_e - 0.5) < 1e-9 else (f"{round((1 - _e) * 100)}% reach" if _e < 0.5 else f"{round(_e * 100)}% energy")
n_ovr = len(st.session_state.get("ex", [])) + len(st.session_state.get("fo", []))

st.write("")
with st.container(key="toolbar"):
    t1, t2, t3, t4 = st.columns([2.6, 1.6, 1.1, 1.1], gap="medium", vertical_alignment="bottom")
    with t1:
        budget = st.slider("Public budget, ₹ crore", 1, 50, int(headline["budget_cr"]), step=1)
    with t2:
        sc = st.segmented_control("Demand scenario", SCN, default="base", key="scn", format_func=str.title) or "base"
    with t3:
        with st.popover(f"Priorities{f' · {n_custom}' if custom else ''}", icon=":material/tune:", width="stretch"):
            st.markdown(pop_head("Priorities and rules", "How the optimiser picks the Mandate sites it can fund."), unsafe_allow_html=True)
            st.markdown(pop_label("What counts most", "Reach new EV owners, or deliver the most charging", ENERGY_TXT), unsafe_allow_html=True)
            w_energy = st.slider("What counts most", 0.0, 1.0, step=0.1, key="pr_energy", label_visibility="collapsed")
            st.markdown(pop_ends("More EV owners reached", "More kWh delivered"), unsafe_allow_html=True)
            st.markdown(pop_label("Aspirational Districts", "Extra weight for districts NITI Aayog lists as lagging",
                                  f"+{st.session_state.pr_equity * 100:.0f}%"), unsafe_allow_html=True)
            w_equity = st.slider("Aspirational Districts", 0.0, 2.0, step=0.25, key="pr_equity", label_visibility="collapsed")
            min_asp = st.number_input("Minimum funded sites in Aspirational Districts", 0, 20, key="pr_minasp")
            st.markdown(pop_label("Expressways", "Longest stretch allowed without a charger"), unsafe_allow_html=True)
            gap_txt = st.select_slider("Expressway gap", ["off", "50 km", "75 km", "100 km", "150 km"], key="pr_gap",
                                       label_visibility="collapsed")
            gap = 0 if gap_txt == "off" else int(gap_txt.split()[0])
            capital_only = st.toggle("Capital grants only", key="pr_capital",
                                     help="Sites whose shortfall exceeds the build cost need operating support or a redesign.")
            robust = st.toggle("Robust costing", key="pr_robust",
                               help="Cost each site at its largest shortfall across the chosen stress cases, so the plan stays within budget if they happen.")
            if robust:
                st.multiselect("Protect against", DEFAULT_CASES + ["cost_high", "margin_low", "demand_low"], key="pr_cases",
                               format_func=lambda k: CASES[k])
            st.button("Reset to defaults", on_click=reset_priorities, disabled=not custom, width="stretch", key="pr_reset")
    with t4:
        with st.popover(f"Override{f' · {n_ovr}' if n_ovr else ''}", icon=":material/edit_location_alt:", width="stretch"):
            st.markdown(pop_head("Officer override", "Local knowledge the model does not have. The plan re-optimises around it."),
                        unsafe_allow_html=True)
            st.markdown(pop_label("Remove sites", "No land, no grid connection, local objection"), unsafe_allow_html=True)
            exclude = st.multiselect("Remove sites", list(s.site_id), format_func=label, key="ex",
                                     placeholder="Search a town or site ID", label_visibility="collapsed")
            reason = st.text_input("Reason (kept in the export)", key="ex_reason") if exclude else ""
            st.markdown(pop_label("Lock in sites", "Already committed; the rest of the budget is planned around them"),
                        unsafe_allow_html=True)
            force = st.multiselect("Lock in sites", list(s[s[f"cls_{sc}"] == "Mandate"].site_id), format_func=label,
                                   key="fo", placeholder="Search a Mandate site", label_visibility="collapsed")
            st.button("Clear override", on_click=clear_override, disabled=not (exclude or force), width="stretch", key="ov_clear")

mode = "robust" if robust else "scenario"
cases = tuple(["base"] + list(st.session_state.pr_cases)) if robust else ("base",)
skel_slot = st.empty()
skel_slot.markdown(skeleton({"Map": "map", "Scenarios": "cards", "Planner": "table", "Site file": "site", "Method": "chart",
                             "India": "map"}.get(page, "page"), "Running the budget optimiser"), unsafe_allow_html=True)
PLAN_ARGS = (budget, sc, w_energy, w_equity, gap, mode, cases, capital_only, int(min_asp), tuple(exclude), tuple(force))
plan, view, summ = get_plan(BID, *PLAN_ARGS)
plan = dict(plan, reasons={i: reason for i in exclude})
feasible = plan["status"] == "Optimal"
vi = view.set_index("site_id")
ours = set(plan["chosen"])
cls = view.cls
n_market, n_mandate, n_covered, n_low = (int((cls == k).sum()) for k in ("Market", "Mandate", "Covered", "Low demand"))
elig = view[(view.cls == "Mandate") & (view.operating_gap <= 0)]
p = view[view.action == "Fund"].merge(s[["site_id", "group", "stability", "verify_level", "p_market"]], on="site_id")
p["support_lakh"] = p.support_allocated / 1e5
p = p.sort_values("support_lakh")
if not feasible:
    st.markdown(state("No feasible plan with these settings", f"{esc(plan['note'])} Exports are disabled. Raise the budget or clear the override."),
                unsafe_allow_html=True)
elif plan["note"]:
    st.caption(plan["note"])


def plotly(fig, h=320, **kw):
    fig.update_layout(**PLOTLY_LAYOUT, height=h, margin=dict(l=10, r=20, t=10, b=10), **kw)
    return fig


with st.container(key="pagebody"):
    # ================================================================== overview
    if page == "Overview":
        comp, flat_ids = get_comparison(BID, st.session_state.pe / 100, PLAN_ARGS)
        evs = dd[f"stock_2w_{sc}"].sum() + dd[f"stock_3w_{sc}"].sum() + dd[f"stock_4w_{sc}"].sum()
        flat = comp.loc[[i for i in comp.index if i.startswith("Flat")][0]]
        st.markdown(page_head(
            f"<em>₹{budget} crore → {summ['sites']} sites</em> that would not be built without support.",
            [("EV owners get a first charger in reach", f"{summ['access']:,.0f}"), ("kWh/day of new charging (2028)", f"{summ['energy']:,.0f}"),
             ("EVs on UP roads", f"{evs / 1e5:,.1f} lakh")], DATA_NOTE), unsafe_allow_html=True)
        grp = s.scenario_count
        first = [(r["name"], r.district, r.support_lakh) for _, r in p.head(4).iterrows()]
        st.markdown("<div class='bento'>"
                    + compare_tile(comp.iloc[0], flat, budget, sc, st.session_state.pe / 100)
                    + split_tile(n_market, n_mandate, n_covered, elig.shortfall.sum() / 1e7, n_low, len(elig))
                    + certainty_tile(int((grp == 3).sum()), int((grp == 2).sum()), int((grp == 1).sum()))
                    + reality_tile(lb)
                    + (first_sites_tile(first, budget) if first else
                       "<div class='tile s4 limet'><h3>No sites in the plan</h3><div class='sub'>Raise the budget or clear the override.</div></div>")
                    + "</div>", unsafe_allow_html=True)
        st.slider("If a site is profitable, chance a private operator builds it anyway (%), applied to every rule", 0, 100, step=10, key="pe")
        st.markdown(section("Same money, every rule", "Fair test: same candidate sites, same site-specific costs"), unsafe_allow_html=True)
        st.markdown(dtable([("Rule", "t", 1), ("Sites", "r", 1), ("₹ cr spent", "r", 1), ("₹ cr to profitable/served", "r", 1),
                            ("Extra kWh/day", "r", 1), ("First-access EV owners", "r", 2)],
                           [[f"<b>{esc(i)}</b>", f"{r.sites:.0f}", f"{r.spent_cr:.1f}", f"{r.to_market_or_served_cr:.1f}",
                             f"{r.additional_energy:,.0f}", f"{r.additional_access:,.0f}"] for i, r in comp.iterrows()], 360,
                           "Honest finding: pricing each site matters most; a simple benefit-per-rupee rule comes close to the optimiser, "
                           "whose value is enforcing the rules (expressway spacing, overrides, robustness, equity)."), unsafe_allow_html=True)
        st.caption(lb["fame2_statement"] + " " + lb["caveat"])

    # ================================================================== India
    elif page == "India":
        nm = F["national_meta"]
        up = nat.set_index("shapeName").loc["Uttar Pradesh"]
        st.markdown(page_head("Where EVs are outrunning public chargers, state by state.",
                              [("Public stations, India (1 Aug 2025)", f"{nm['stations_total_reported']:,}"),
                               ("UP EVs registered in 2024", f"{up.ev_registrations_2024:,.0f}"),
                               ("UP EVs per station", f"{up.reg2024_per_station:.0f}")],
                              "Screen = EVs registered in 2024 ÷ public stations installed by 1 Aug 2025 (MoRTH LS USQ 3172). "
                              "Annual flow over installed stations, not utilisation. Telangana is not on VAHAN in this release."),
                    unsafe_allow_html=True)
        layer = st.segmented_control("Colour by", ["EVs 2024 per station", "Public stations", "Fast-charger share"],
                                     default="EVs 2024 per station", key="ind_layer", label_visibility="collapsed") or "EVs 2024 per station"
        col = {"EVs 2024 per station": "reg2024_per_station", "Public stations": "public_stations_2025_08_01", "Fast-charger share": "fast_share"}[layer]
        bins = list(np.unique(np.quantile(states[col].dropna(), [0, .2, .4, .6, .8, 1])))
        pal = ["#f3f4f5", "#d9dce0", "#f9b78c", "#f26b1d", "#a8410a"]

        def shade(v):
            if v is None or pd.isna(v):
                return "#ffffff"
            return pal[min(max(int(np.searchsorted(bins, v, side="right")) - 1, 0), len(pal) - 1)]

        mcol, scol = st.columns([2.2, 1], gap="medium")
        with mcol:
            m0 = folium.Map(location=[22.8, 80], zoom_start=5, tiles=None, prefer_canvas=True)
            tip_cols = list(dict.fromkeys(["shapeName", "public_stations_2025_08_01", "ev_registrations_2024", col]))
            tip_alias = {"shapeName": "State/UT", "public_stations_2025_08_01": "Public stations", "ev_registrations_2024": "EVs registered 2024", col: layer}
            folium.GeoJson(states[tip_cols + ["geometry"]].to_json(),
                           style_function=lambda f: {"fillColor": shade(f["properties"][col]), "color": "#6b7079", "weight": 0.6, "fillOpacity": 0.95},
                           highlight_function=lambda f: {"weight": 2, "color": INK},
                           tooltip=folium.GeoJsonTooltip(tip_cols, aliases=[tip_alias[c] for c in tip_cols], localize=True)).add_to(m0)
            st.iframe(m0.get_root().render(), height=620)
        with scol:
            t = nat.dropna(subset=["reg2024_per_station"]).sort_values("reg2024_per_station", ascending=False).head(12)
            st.markdown(side("Highest pressure", "".join(
                f"<div class='srow'><div>{esc(r.shapeName)}<small>{r.public_stations_2025_08_01:,.0f} stations</small></div>"
                f"<b>{r.reg2024_per_station:,.0f}<small>EVs/station</small></b></div>" for r in t.itertuples())), unsafe_allow_html=True)
            st.markdown(side("Why Uttar Pradesh", "<p>Most EVs registered in 2024 of any state and one of the highest pressure ratios. "
                                                  "The other pages run the full Market vs Mandate analysis for UP; the same pipeline runs "
                                                  "for any state with a configuration file.</p>"), unsafe_allow_html=True)

    # ================================================================== map
    elif page == "Map":
        st.markdown(page_head("Every candidate site, and who should pay for it.",
                              [("Market sites", n_market), ("Mandate sites", n_mandate), ("Mapped public chargers", int(ch.counts_as_public.sum()))]),
                    unsafe_allow_html=True)
        l1, l2 = st.columns([4, 1], vertical_alignment="center")
        LAYERS = ["Action in this plan", "Market vs Mandate", "Stability", "Verify first", "Plan vs flat grants", "Chargers by trust"]
        with l1:
            lay = st.segmented_control("Layer", LAYERS, default="Action in this plan", key="layer", label_visibility="collapsed") or LAYERS[0]
        with l2, st.container(horizontal_alignment="right"):
            online_tiles = st.toggle("Basemap", value=True, help="Needs internet")
        flat_ids = set()
        if lay == "Plan vs flat grants":
            flat_ids = set(get_comparison(BID, st.session_state.pe / 100, PLAN_ARGS)[1])

        def key_of(sid, r):
            if lay == "Action in this plan":
                return vi.loc[sid, "action"]
            if lay == "Market vs Mandate":
                return vi.loc[sid, "cls"]
            if lay == "Stability":
                return r.stability
            if lay == "Verify first":
                return r.verify_level if r.verify_first else ""
            return "ours" if sid in ours else ("naive" if sid in flat_ids else None)

        keys = {"Action in this plan": ["Fund", "Invite", "Not now", "Redesign", "Excluded", "Covered", "Low demand"],
                "Market vs Mandate": ["Market", "Mandate", "Covered", "Low demand"], "Stability": ["Stable", "Mostly stable", "Uncertain"],
                "Verify first": ["High", "Medium"], "Plan vs flat grants": ["ours", "naive"]}
        nice = {"ours": "Market vs Mandate plan", "naive": "Flat-grant rule", "Invite": "Invite private bid",
                "Not now": "Needs support, not in budget", "High": "Verify first: high", "Medium": "Verify first: medium"}
        if lay == "Chargers by trust":
            items = [(f"{b.title()} trust", COL[b], int((ch.trust_band == b).sum())) for b in ("high", "medium", "low")]
        else:
            kk = pd.Series([key_of(i, r) for i, r in si.iterrows()])
            items = ([(nice.get(k, k), COL.get(k, "#999"), int((kk == k).sum())) for k in keys[lay]]
                     + [("Mapped public charger", INK, int(ch.counts_as_public.sum()))])
        mcol, scol = st.columns([3.3, 1], gap="medium")
        with mcol:
            map_box = st.container(key="mapwrap")
            map_box.markdown(map_loader(len(s)), unsafe_allow_html=True)
        with scol:
            st.markdown(side("On the map", legend_rows(items)), unsafe_allow_html=True)
            st.markdown(side("Reading it", "<p>Circle size is public charging demand. Darker districts have more EVs per official station. "
                                           "Click a site for its numbers and reasons.</p>"), unsafe_allow_html=True)
            top = view[view.action == "Fund"].nlargest(5, "served")
            st.markdown(side("Busiest funded sites", "".join(
                f"<div class='srow'><div>{esc(r['name'])}<small>{esc(r.district)}</small></div><b>{r.served:,.0f}<small>kWh/day</small></b></div>"
                for _, r in top.iterrows()) or "<p>No sites in the plan at this budget.</p>"), unsafe_allow_html=True)
        skel_slot.empty()

        def popup(sid, r, v):
            row = lambda k, x: f"<tr><td style='color:#6b7079;padding:3px 0'>{k}</td><td align=right style='padding:3px 0'><b>{x}</b></td></tr>"  # noqa: E731
            rr = r.copy()
            rr["site_id"] = sid
            why = "".join(f"<li>{esc(x)}</li>" for x in reasons(rr, v, sc))
            fv = "now" if v.cls == "Market" else ("–" if pd.isna(v.first_viable) else f"{int(v.first_viable)}")
            return (f"<div style='font-family:Manrope,Segoe UI,sans-serif;min-width:250px;color:#141414'>"
                    f"<div style='font-size:11px;color:#6b7079'>{sid} · {esc(str(r.district))} · {esc(str(r.area))}</div>"
                    f"<div style='font-size:16px;font-weight:700;margin:3px 0 8px'>{esc(str(r['name']))}</div>"
                    f"<span style='background:{COL.get(v.cls, '#999')};color:#fff;border-radius:99px;padding:3px 10px;font-size:11px;font-weight:700'>{v.cls}</span>"
                    f" <span style='font-size:11px'>{esc(ACTION_TEXT.get(v.action, ''))}</span>"
                    f"<table style='margin-top:10px;font-size:12px;width:100%'>"
                    + row("Demand 2026", f"{v.demand:,.0f} kWh/day") + row("Operator NPV", f"₹{v.npv / 1e5:,.1f} lakh")
                    + row("Shortfall", f"₹{v.shortfall / 1e5:,.1f} lakh") + row("Support in plan", f"₹{v.support_allocated / 1e5:,.1f} lakh")
                    + row("Viable without support", fv) + row("P(Market) · stability", f"{r.p_market:.0%} · {r.stability}")
                    + "</table><ol style='font-size:11px;padding-left:16px;margin:8px 0 0'>" + why + "</ol></div>")

        @st.cache_data(show_spinner=False, max_entries=48)
        def map_html(bid, lay, sc, online_tiles, plan_key):
            m = folium.Map(location=[26.9, 80.6], zoom_start=7, tiles=None, control_scale=True, prefer_canvas=True)
            if online_tiles:
                folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
                                 attr="Tiles © Esri — Esri, HERE, Garmin, © OpenStreetMap contributors", name="Light", max_zoom=16).add_to(m)
            vmax = districts.evs_per_official.quantile(0.95)
            folium.GeoJson(districts[["district", "evs_base", "chargers_official", "chargers_mapped", "evs_per_official", "geometry"]].to_json(),
                           style_function=lambda f: {"fillColor": INK, "color": "#a3a8b0", "weight": 0.6,
                                                     "fillOpacity": 0.02 + 0.16 * min((f["properties"]["evs_per_official"] or 0) / vmax, 1)},
                           highlight_function=lambda f: {"weight": 2, "color": INK},
                           tooltip=folium.GeoJsonTooltip(["district", "evs_base", "chargers_official", "chargers_mapped", "evs_per_official"],
                                                         aliases=["District", "EVs (estimate)", "Official stations", "Mapped", "EVs per official station"],
                                                         localize=True)).add_to(m)

            def points(rows, with_popup=False):
                feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]}, "properties": pr}
                         for lat, lon, pr in rows]
                if feats:
                    folium.GeoJson({"type": "FeatureCollection", "features": feats}, marker=folium.CircleMarker(radius=4, fill=True),
                                   style_function=lambda f: f["properties"]["style"], tooltip=folium.GeoJsonTooltip(["tip"], labels=False),
                                   popup=folium.GeoJsonPopup(["popup"], labels=False, max_width=340) if with_popup else None,
                                   highlight_function=None).add_to(m)

            if lay == "Chargers by trust":
                points([(r.lat, r.lon, {"tip": f"{r['name']} · trust {r.trust} ({r.trust_band}) · {r.access} · {r.power_kw:,.0f} kW used",
                                        "style": {"radius": 6, "color": "white", "weight": 1.5, "fillColor": COL[r.trust_band], "fillOpacity": 0.95}})
                        for _, r in ch.iterrows()])
            else:
                rows = []
                for sid, r in si.sort_values(f"demand_{sc}").iterrows():
                    k = key_of(sid, r)
                    if k is None:
                        continue
                    v = vi.loc[sid]
                    rows.append((r.lat, r.lon, {"tip": f"{r['name']} · {v.cls} · {v.action}", "popup": popup(sid, r, v),
                                                "style": {"radius": 4 + min(v.demand / 1500, 10), "color": "white", "weight": 1,
                                                          "fillColor": COL.get(k, "#d5d8dd"), "fillOpacity": 0.9}}))
                points(rows, with_popup=True)
                points([(r.lat, r.lon, {"tip": f"Charger: {r['name']} · {r.power_kw:,.0f} kW used"
                                               + (f" (listed {r.raw_power_kw:,.0f} kW, corrected)" if r.power_flag and pd.notna(r.raw_power_kw) else "")
                                               + f" · {r.access}",
                                        "style": {"radius": 2.5, "color": INK, "weight": 1, "fillColor": INK if r.counts_as_public else "#c9ccd1", "fillOpacity": 1}})
                        for _, r in ch.iterrows()])
            return m.get_root().render()

        plan_key = (budget, mode, cases, tuple(exclude), tuple(force), w_energy, w_equity, gap, capital_only, int(min_asp),
                    st.session_state.pe if lay == "Plan vs flat grants" else None)
        with map_box:
            st.iframe(map_html(BID, lay, sc, online_tiles, plan_key), height=660)

    # ================================================================== planner
    elif page == "Planner":
        st.markdown(page_head(f"₹{budget} crore funds {summ['sites']} sites the market will not build on its own.",
                              [], f"Cost basis: {view.cost_basis.iloc[0]}."), unsafe_allow_html=True)
        st.markdown(strip([
            ("Sites funded", f"{summ['sites']}", f"{summ['towns']} towns, {summ['corridor']} expressway points"),
            ("Budget committed", f"₹{summ['spent_cr']:.2f} cr", f"of ₹{budget} crore available"),
            ("Extra charging", f"{summ['energy']:,.0f}", "kWh per day by 2028 that would not exist otherwise"),
            ("New access", f"{summ['access']:,.0f}", "EV owners gaining a first nearby charger"),
        ], invert_first=True), unsafe_allow_html=True)
        if exclude or force:
            bp, bv, bs = get_plan(BID, budget, sc, w_energy, w_equity, gap, mode, cases, capital_only, int(min_asp), (), ())
            added, removed = ours - set(bp["chosen"]), set(bp["chosen"]) - ours
            st.markdown(side("Override receipt",
                             f"<p>Removed: {esc(', '.join(label(i) for i in exclude)) or 'none'}"
                             + (f" — reason: <i>{esc(reason)}</i>" if reason else (" — <b>add a reason</b>" if exclude else ""))
                             + f". Locked in: {esc(', '.join(label(i) for i in force)) or 'none'}.</p>"
                             f"<p>Dropped from the plan: {esc(', '.join(label(i) for i in removed)) or 'none'}. Added instead: "
                             f"{esc(', '.join(label(i) for i in added)) or 'none'}. Extra charging {bs['energy']:,.0f} → <b>{summ['energy']:,.0f}</b> kWh/day; "
                             f"new access {bs['access']:,.0f} → <b>{summ['access']:,.0f}</b>; budget used ₹{bs['spent_cr']:.2f} → <b>₹{summ['spent_cr']:.2f}</b> cr.</p>"),
                        unsafe_allow_html=True)
        h1, h2 = st.columns([4, 1], vertical_alignment="bottom")
        h1.markdown(section("Sites in the plan", "Sorted by support allocated, cheapest first"), unsafe_allow_html=True)
        export = view.merge(s[["site_id", "group", "stability", "verify_level", "verify_reasons"]], on="site_id")
        export = export[export.action.isin(["Fund", "Excluded"])].assign(
            override_reason=lambda x: np.where(x.action == "Excluded", reason, ""),
            settings=f"budget {budget} cr; {sc}; {mode}; expressway gap {gap_txt}; capital-only {capital_only}; build {BID}")
        with h2, st.container(horizontal_alignment="right"):
            st.download_button("Download CSV", export.to_csv(index=False), f"plan_{budget}cr_{sc}_{mode}.csv", type="primary",
                               width="content", disabled=not feasible)
        if p.empty:
            st.markdown(state("No sites fit this budget", "Raise the budget or remove sites from the Lock in list."), unsafe_allow_html=True)
        else:
            vmax = float(p.support_lakh.max() or 1)
            rows = [[f"<b>{esc(str(r['name']))}</b><small>{r.site_id} · {esc(str(r.district))}</small>", esc(str(r.kind)).title(),
                     esc(str(r.design)), cbar(r.support_lakh, vmax, f"₹{r.support_lakh:,.1f}"),
                     "–" if pd.isna(r.first_viable) else f"{int(r.first_viable)}", f"{r.served:,.0f}", f"{r.new_access:,.0f}",
                     f"<span class='chip2'>{esc(str(r.group)) if isinstance(r.group, str) else '–'}</span>", esc(str(r.stability)),
                     esc(str(r.verify_level)) if isinstance(r.verify_level, str) and r.verify_level else "–"] for _, r in p.iterrows()]
            st.markdown(dtable([("Site", "t", 1), ("Type", "t", 3), ("Design", "t", 3), ("Support, ₹ lakh", "r", 1), ("Viable alone from", "r", 2),
                                ("kWh/day 2028", "r", 2), ("New access", "r", 3), ("Group", "t", 2), ("Stability", "t", 2), ("Verify first", "t", 3)],
                               rows, 560, f"{len(rows)} sites · scroll the table for more"), unsafe_allow_html=True)
        st.markdown(section("What each extra crore buys", f"{SCN_NAME[sc]}, default rules"), unsafe_allow_html=True)
        cv = pd.DataFrame(budget_curve(BID, sc, w_energy, w_equity, gap, (1, 2, 5, 10, 15, 20, 30, 40, 50)))
        fig = go.Figure()
        fig.add_scatter(x=cv.budget, y=cv.kwh, name="kWh/day (2028)", mode="lines+markers", line=dict(color=INK, width=2.5))
        fig.add_scatter(x=cv.budget, y=cv.access, name="First-access EV owners", mode="lines+markers", yaxis="y2",
                        line=dict(color=COL["Mandate"], width=2.5))
        fig.add_vline(x=budget, line_color="#d7f25c", line_width=8, layer="below")
        st.plotly_chart(plotly(fig, 300, xaxis=dict(title="Budget, ₹ crore", gridcolor="#f0f1f3"), yaxis=dict(title="kWh/day", gridcolor="#f0f1f3"),
                               yaxis2=dict(title="EV owners", overlaying="y", side="right"), legend=dict(orientation="h", y=1.15, x=0)),
                        width="stretch", config={"displayModeBar": False})
        st.markdown(section("Market sites", f"{n_market} sites a private operator can build without subsidy: invite bids"), unsafe_allow_html=True)
        with st.expander("Show Market sites, most profitable first"):
            mk = view[view.action == "Invite"].sort_values("npv", ascending=False)
            st.markdown(dtable([("Site", "t", 1), ("Area", "t", 2), ("Design", "t", 3), ("Demand, kWh/day", "r", 1), ("Operator NPV, ₹ lakh", "r", 1)],
                               [[f"<b>{esc(str(r['name']))}</b><small>{r.site_id} · {esc(str(r.district))}</small>", esc(str(r.area)).title(),
                                 esc(str(r.design)), f"{r.demand:,.0f}", f"₹{r.npv / 1e5:,.1f}"] for _, r in mk.iterrows()], 480,
                               f"{len(mk)} sites"), unsafe_allow_html=True)
        with st.expander(f"Redesign or defer: {summ['redesign']} sites whose shortfall exceeds the build cost"):
            rd_ = view[view.action == "Redesign"]
            st.markdown(dtable([("Site", "t", 1), ("Shortfall, ₹ lakh", "r", 1), ("Capital part", "r", 1), ("Operating gap", "r", 1)],
                               [[f"<b>{esc(str(r['name']))}</b><small>{r.site_id} · {esc(str(r.district))}</small>", f"{r.shortfall / 1e5:,.1f}",
                                 f"{r.capital_support / 1e5:,.1f}", f"{r.operating_gap / 1e5:,.1f}"] for _, r in rd_.iterrows()], 300), unsafe_allow_html=True)

    # ================================================================== scenarios
    elif page == "Scenarios":
        runs = {x: get_plan(BID, budget, x, w_energy, w_equity, gap, "scenario", ("base",), capital_only, int(min_asp), tuple(exclude), ())[2] for x in SCN}
        cost = {x: s.loc[(s[f"cls_{x}"] == "Mandate") & (s[f"operating_gap_{x}"] <= 0), f"shortfall_{x}"].sum() / 1e7 for x in SCN}
        lo, hi = min(cost.values()), max(cost.values())
        st.markdown(page_head(f"Supporting every capital-eligible Mandate site costs ₹{lo:,.1f}–{hi:,.1f} crore, depending on how fast EVs arrive.",
                              [(SCN_NAME[x], f"₹{cost[x]:,.1f} cr") for x in SCN]), unsafe_allow_html=True)
        cards = ""
        for x in SCN:
            evs_x = dd[f"stock_2w_{x}"].sum() + dd[f"stock_3w_{x}"].sum() + dd[f"stock_4w_{x}"].sum()
            r, cx = runs[x], s[f"cls_{x}"]
            fv = s.loc[cx == "Mandate", f"first_viable_{x}"]
            cards += scenario_card(SCN_NAME[x], SCN_DESC[x], x == sc,
                                   [("EVs on UP roads, 2025", f"{evs_x / 1e5:,.1f} lakh"),
                                    ("Public charging demand, 2030", f"{s[f'demand2030_{x}'].sum() / 1e3:,.0f}k kWh/day"),
                                    ("Market / Mandate / Covered / Low",
                                     f"{(cx == 'Market').sum()} / {(cx == 'Mandate').sum()} / {(cx == 'Covered').sum()} / {(cx == 'Low demand').sum()}"),
                                    ("Mandate sites viable alone by 2032", f"{fv.notna().mean() * 100 if len(fv) else 0:.0f}%")],
                                   [(f"Sites funded with ₹{budget} cr", f"{r['sites']}"), ("Budget used", f"₹{r['spent_cr']:.1f} cr"),
                                    ("Extra charging", f"{r['energy']:,.0f} kWh/day"), ("New access", f"{r['access']:,.0f} EV owners")], cost[x])
        st.markdown(f"<div class='bento'>{cards}</div>", unsafe_allow_html=True)
        budgets = (1, 2, 5, 10, 15, 20, 30, 40, 50)
        curves = {x: pd.DataFrame(budget_curve(BID, x, w_energy, w_equity, gap, budgets)) for x in SCN}

        def line_chart(col, ytitle):
            fig = go.Figure()
            for x in SCN:
                c = curves[x]
                fig.add_scatter(x=c.budget, y=c[col], mode="lines+markers", name=SCN_NAME[x],
                                line=dict(color=SCN_LINE[x], width=2.5, dash={"low": "dot", "base": "dash", "high": "solid"}[x]), marker=dict(size=6))
            fig.add_vline(x=budget, line_color="#d7f25c", line_width=8, layer="below")
            return plotly(fig, 320, xaxis=dict(title="Budget, ₹ crore", gridcolor="#f0f1f3"), yaxis=dict(title=ytitle, gridcolor="#f0f1f3"),
                          legend=dict(orientation="h", y=1.14, x=0))

        st.markdown(section("Outcome for every budget", "The lime band marks your budget"), unsafe_allow_html=True)
        g1, g2 = st.columns(2, gap="medium")
        with g1, st.container(key="chart1"):
            st.plotly_chart(line_chart("kwh", "kWh per day (2028)"), width="stretch", config={"displayModeBar": False})
        with g2, st.container(key="chart2"):
            st.plotly_chart(line_chart("access", "EV owners with first access"), width="stretch", config={"displayModeBar": False})
        st.markdown(section("How long support is needed", "Mandate sites by the first year they would be viable without support"), unsafe_allow_html=True)
        years = list(range(2026, 2033))
        fig = go.Figure()
        for x in SCN:
            t = s.loc[s[f"cls_{x}"] == "Mandate", f"first_viable_{x}"]
            fig.add_bar(x=[str(y) for y in years] + ["Not by 2032"], y=[int((t == y).sum()) for y in years] + [int(t.isna().sum())],
                        name=SCN_NAME[x], marker_color=SCN_LINE[x])
        with st.container(key="chart3"):
            st.plotly_chart(plotly(fig, 300, barmode="group", xaxis=dict(type="category"), yaxis=dict(title="Mandate sites", gridcolor="#f0f1f3"),
                                   legend=dict(orientation="h", y=1.14, x=0)), width="stretch", config={"displayModeBar": False})

    # ================================================================== stress test
    elif page == "Stress":
        u, stj = F["uncertainty"], F["stress"]
        fx = P.fixed_plan_stress(s, plan["chosen"], [k for k in CASES if k != "base"])
        st.markdown(page_head(f"If this list is committed today, it could need ₹{fx.support_cr.min():.1f}–{fx.support_cr.max():.1f} crore.",
                              [("Chance default list exceeds budget", f"{u['p_default_plan_over_budget']:.0%}"),
                               ("Sites with a stable class", f"{u['sites_by_stability']['Stable']} of {len(s)}"),
                               ("Robust plan (default cases)", f"{stj['robust_plan']['summary']['sites']} sites")],
                              "Switch on Robust costing under Priorities to keep the plan within budget in every protected case."), unsafe_allow_html=True)
        fig = go.Figure(go.Bar(x=fx.support_cr, y=fx.label, orientation="h", marker_color=np.where(fx.support_cr > budget + 1e-9, COL["Mandate"], INK),
                               text=[f"₹{v:.1f} cr" for v in fx.support_cr], textposition="outside"))
        fig.add_vline(x=budget, line_dash="dash", line_color="#6b7079", annotation_text=f"budget ₹{budget} cr")
        st.markdown(section("Same sites, seven stress cases", "Orange = over budget"), unsafe_allow_html=True)
        st.plotly_chart(plotly(fig, 340, xaxis=dict(title="Support the same sites would need, ₹ crore", gridcolor="#f0f1f3")),
                        width="stretch", config={"displayModeBar": False})
        st.markdown(dtable([("Stress case", "t", 1), ("₹ crore", "r", 1), ("Still need support", "r", 1), ("Become profitable", "r", 2), ("Re-check need", "r", 2)],
                           [[esc(r.label), f"{r.support_cr:.1f}", f"{r.still_mandate}", f"{r.turn_market}", f"{r.recheck_need}"] for r in fx.itertuples()], 340,
                           "Sites that stop looking needed are flagged for re-checking, not silently dropped."), unsafe_allow_html=True)
        pc = u["default_plan_support_cr_p10_p50_p90"]
        st.markdown(section("All uncertain inputs at once", f"{u['draws']} joint draws of {len(u['params'])} inputs"), unsafe_allow_html=True)
        st.markdown(strip([("Default list: support P10–P90", f"₹{pc[0]:.1f}–{pc[2]:.1f} cr", f"median ₹{pc[1]:.1f} crore"),
                           ("Chance over budget", f"{u['p_default_plan_over_budget']:.0%}", f"default ₹{headline['budget_cr']:.0f} crore list"),
                           ("Stable sites", f"{u['sites_by_stability']['Stable']}", "same class in ≥80% of draws"),
                           ("Uncertain sites", f"{u['sites_by_stability']['Uncertain']}", "class changes often: verify first")]), unsafe_allow_html=True)
        sens = F["sensitivity"]
        sv = pd.DataFrame(sens["runs"])
        piv = sv.pivot_table(index="label", columns="side", values="shortfall_cr")
        piv["swing"] = (piv["high"] - piv["low"]).abs()
        piv = piv.sort_values("swing")
        base_sub = sens["base"]["shortfall_cr"]
        st.markdown(section("Which assumption matters most", f"One at a time. Biggest driver: {piv.index[-1].lower()}"), unsafe_allow_html=True)
        fig3 = go.Figure()
        fig3.add_bar(y=piv.index, x=piv["low"] - base_sub, base=base_sub, orientation="h", name="Assumption at low value", marker_color=COL["Market"])
        fig3.add_bar(y=piv.index, x=piv["high"] - base_sub, base=base_sub, orientation="h", name="Assumption at high value", marker_color=COL["Mandate"])
        fig3.add_vline(x=base_sub, line_dash="dot", line_color="#6b7079")
        with st.container(key="sens"):
            st.plotly_chart(plotly(fig3, 460, barmode="overlay", bargap=0.35, legend=dict(orientation="h", y=-0.15),
                                   xaxis=dict(title="Support for all capital-eligible Mandate sites, ₹ crore", gridcolor="#eceef0")),
                            width="stretch", config={"displayModeBar": False})

    # ================================================================== requirements
    elif page == "Requirements":
        yr = st.segmented_control("Year", [2026, 2027, 2030], default=2030, key="req_year") or 2030
        rs = F["requirements_summary"]["by_scenario_year"][sc][str(yr)]
        st.markdown(page_head(f"By {yr}: about {rs['hubs_total']:,} standard-hub equivalents of public charging are needed.",
                              [("Unmet demand", f"{rs['gap_mwh_day']:,.0f} MWh/day"), ("At profitable sites", f"{rs['hubs_private']:,}"),
                               ("At sites needing support", f"{rs['hubs_public_support']:,}")],
                              F["requirements_summary"]["note"]), unsafe_allow_html=True)
        rd = T["requirements_district"]
        rd = rd[(rd.scenario == sc) & (rd.year == yr)].sort_values("hubs_total", ascending=False)
        h1, h2 = st.columns([4, 1], vertical_alignment="bottom")
        h1.markdown(section("By district", f"{SCN_NAME[sc]} · {yr}"), unsafe_allow_html=True)
        with h2, st.container(horizontal_alignment="right"):
            st.download_button("All years, CSV", T["requirements_district"].to_csv(index=False), "requirements_district.csv", type="primary")
        vmax = float(rd.hubs_total.max() or 1)
        st.markdown(dtable([("District", "t", 1), ("Hub-equivalents", "r", 1), ("At profitable sites", "r", 2), ("Need support", "r", 2),
                            ("Unmet, MWh/day", "r", 1), ("Slow-AC share", "r", 3), ("Rural/dispersed EVs", "r", 3)],
                           [[f"<b>{esc(r.district)}</b>", cbar(r.hubs_total, vmax, f"{r.hubs_total:,.0f}"), f"{r.hubs_private:,.0f}", f"{r.hubs_public_support:,.0f}",
                             f"{r.gap_mwh_day:,.1f}", f"{r.ac_energy_share:.0%}", f"{r.evs_rural_dispersed_2025:,.0f}"] for r in rd.itertuples()], 520,
                           f"{len(rd)} districts"), unsafe_allow_html=True)
        rc = T["requirements_corridor"]
        rc = rc[(rc.scenario == sc) & (rc.year == yr)].merge(P.corridor_gaps(s, view).drop(columns=["points"]), on="corridor", how="left")
        st.markdown(section("Expressways", "Longest stretch without a charger, today and with this plan"), unsafe_allow_html=True)
        st.markdown(dtable([("Expressway", "t", 1), ("Points", "r", 2), ("Need capacity", "r", 1), ("Hub-equivalents", "r", 1),
                            ("Longest gap today, km", "r", 1), ("With this plan, km", "r", 1)],
                           [[f"<b>{esc(r.corridor)}</b>", f"{r.points}", f"{r.points_needing_capacity:.0f}", f"{r.hubs:,.0f}",
                             f"{r.gap_before_km:,.0f}" if pd.notna(r.gap_before_km) else "–", f"{r.gap_after_km:,.0f}" if pd.notna(r.gap_after_km) else "–"]
                            for r in rc.itertuples()], 360), unsafe_allow_html=True)

    # ================================================================== site file
    elif page == "Site file":
        st.markdown(page_head("A one-page brief for every site, ready to print.", [], f"Shows the {SCN_NAME[sc].lower()} scenario and the current plan."),
                    unsafe_allow_html=True)
        SHOW = {"All sites": None, "Needs money": "Mandate", "Profitable": "Market", "Served": "Covered", "Low demand": "Low demand"}
        ORDER = {"Cheapest first": ("shortfall", True), "Busiest first": ("demand", False), "Soonest viable": ("first_viable", True), "Name A–Z": ("name", True)}
        a, b = st.columns([1, 2.3], gap="large")
        with a:
            with st.container(key="finder"):
                q = st.text_input("Search", placeholder="Search a town, district or site ID", key="sf_q", label_visibility="collapsed", icon=":material/search:")
                f1, f2 = st.columns(2, gap="small")
                f_show = f1.selectbox("Show", list(SHOW), key="sf_show")
                sort = f2.selectbox("Order", list(ORDER), key="sf_sort")
                only_plan = st.toggle(f"Only sites in the ₹{budget} crore plan", key="sf_plan")
                lst = view.copy()
                lst["in_plan"] = lst.site_id.isin(ours)
                if q.strip():
                    ql = q.strip().lower()
                    lst = lst[lst["name"].astype(str).str.lower().str.contains(ql, regex=False)
                              | lst.district.astype(str).str.lower().str.contains(ql, regex=False) | lst.site_id.str.lower().str.contains(ql, regex=False)]
                if SHOW[f_show]:
                    lst = lst[lst.cls == SHOW[f_show]]
                if only_plan:
                    lst = lst[lst.in_plan]
                col, asc = ORDER[sort]
                lst = lst.sort_values([col, "name"], ascending=[asc, True], na_position="last")
                ids = list(lst.site_id)
                st.markdown(f"<div class='find-count'>{len(ids)} of {len(s)} sites</div>", unsafe_allow_html=True)
                if not ids:
                    st.markdown(state("No sites match", "Clear the search or pick All sites."), unsafe_allow_html=True)
                    pick = None
                else:
                    if st.session_state.get("sf_radio") not in ids:
                        st.session_state.sf_radio = ids[0]
                    info = lst.set_index("site_id")
                    with st.container(height=330, key="sitelist", border=False):
                        pick = st.radio("Sites", ids, key="sf_radio", label_visibility="collapsed", format_func=lambda i: f"{names[i]}",
                                        captions=[site_row_caption(i, info.loc[i, "district"], info.loc[i, "cls"], info.loc[i, "shortfall"],
                                                                   info.loc[i, "in_plan"]) for i in ids])
            if pick is not None:
                r0 = si.loc[pick]
                ids_ = [x for x in str(r0.mapped_ids_in_radius).split("; ") if x and x != "nan"]
                with st.expander("Record inspector: charger records behind this site", expanded=bool(ids_)):
                    if ids_:
                        rec = ch[ch.station_id.isin(ids_)]
                        st.markdown(dtable([("Record", "t", 1), ("Listed kW", "r", 1), ("kW used", "r", 1), ("Access", "t", 2), ("Trust", "r", 2)],
                                           [[f"<b>{esc(str(x['name']))}</b><small>{esc(str(x.sources))}"
                                             f"{' · ' + esc(str(x.power_note)) if pd.notna(x.power_note) else ''}</small>",
                                             f"{x.raw_power_kw:,.0f}" if pd.notna(x.raw_power_kw) else "–", f"{x.power_kw:,.0f}", esc(str(x.access)),
                                             f"{x.trust} ({x.trust_band})"] for _, x in rec.iterrows()], 260), unsafe_allow_html=True)
                        ii = T["record_influence"]
                        ii = ii[ii.station_id.isin(ids_) & (ii.sites_changing_class > 0)]
                        for _, x in ii.iterrows():
                            st.caption(f"Influence test ({x.test}): {x.changes}")
                    else:
                        st.caption("No mapped public charger in reach.")
                    st.caption(f"Official stations placed here (modelled, shared): {r0.official_expected:.1f} · working share "
                               f"{F['supply_meta']['availability_weight_official']:.0%} · {F['supply_meta']['kw_official']:.0f} kW each")
        with b:
            if pick is None:
                st.markdown(state("Pick a site", "Search or filter on the left to choose a site."), unsafe_allow_html=True)
            else:
                r = si.loc[pick].copy()
                r["site_id"] = pick
                v = vi.loc[pick]
                page_html = site_file_html(r, v, plan, "VAHAN by district" if not proxy else "district split estimated (VAHAN pending)", BID)
                h1, h2 = st.columns([3, 1], vertical_alignment="center")
                with h1:
                    st.markdown(f"<div class='site-sum'><div><div class='meta'>{pick} · {esc(str(r.district))} district</div><h2>{esc(str(r['name']))}</h2></div>"
                                f"<span class='tag' style='background:{COL.get(v.cls, '#999')}'>{v.cls}</span>"
                                f"{'<span class=tag style=background:#141414>In the plan</span>' if pick in ours else ''}</div>", unsafe_allow_html=True)
                with h2, st.container(horizontal_alignment="right"):
                    st.download_button("Download", page_html, f"site_file_{pick}.html", mime="text/html", type="primary", icon=":material/download:",
                                       help="Open the file, then Print → Save as PDF", disabled=not feasible)
                with st.container(key="sitewrap"):
                    st.iframe(page_html, height=1050)

    # ================================================================== evidence
    elif page == "Evidence":
        val = F["validation"]
        v1, v2, v3 = val["V1_district"], val["V2_revealed_market"], val["V3_registrations"]
        st.markdown(page_head("Tested against what actually happened, and honest about it.",
                              [("District ranking ρ", f"{v1['spearman_evs_vs_official_chargers']:.2f}"),
                               ("Revealed market AUC", f"{v2['auc_npv_without_supply']:.2f}"), ("Registrations check", f"{v3['ratio']:.2f}×")]),
                    unsafe_allow_html=True)
        st.markdown(strip([
            ("V1 · district station counts", f"ρ {v1['spearman_evs_vs_official_chargers']:.2f}",
             f"75 districts. Town demand ρ {v1['spearman_model_demand_vs_official_chargers']:.2f}; population alone ρ {v1['spearman_population_vs_official_chargers']:.2f}"),
            ("V2 · where operators built", f"AUC {v2['auc_npv_without_supply']:.2f}",
             f"{v2['sites_with_mapped_charger']} sites, directional. Population alone {v2['auc_population_only']:.2f}"),
            ("V3 · registrations", f"{v3['ratio']:.2f}×", "implied gross additions vs MoRTH 2024 registrations (378,400)")]), unsafe_allow_html=True)
        st.caption(v1["reading"] + " V2 uses a business case computed without existing supply, so the observation does not enter the prediction.")
        l, rgt = st.columns(2, gap="medium")
        with l:
            st.markdown(section("Placement tests", "Sites changing class if unmapped official stations are placed differently"), unsafe_allow_html=True)
            st.markdown(dtable([("Test", "t", 1), ("Sites changing class", "r", 1)],
                               [[esc(k), f"{v}"] for k, v in val["allocation_tests"].items()], 260), unsafe_allow_html=True)
        with rgt:
            ii = T["record_influence"][T["record_influence"].sites_changing_class > 0]
            st.markdown(section("Single-record tests", "Remove one record, or restore its raw listed power"), unsafe_allow_html=True)
            st.markdown(dtable([("Record", "t", 1), ("Test", "t", 2), ("Listed / used kW", "r", 2), ("Change", "w", 1)],
                               [[f"<b>{esc(str(r['name']))}</b><small>{esc(str(r.district))}</small>", esc(r.test),
                                 f"{r.raw_power_kw:,.0f} / {r.power_kw:,.0f}", esc(str(r.changes))] for _, r in ii.iterrows()], 260), unsafe_allow_html=True)
        vq = T["verify_queue"]
        h1, h2 = st.columns([4, 1], vertical_alignment="bottom")
        h1.markdown(section(f"Verify-first queue: {val['verify_first_sites']} sites", f"{val['verify_high']} high priority · check these before tendering"),
                    unsafe_allow_html=True)
        with h2, st.container(horizontal_alignment="right"):
            st.download_button("Field-check list", (PROC / "fieldcheck_sample.csv").read_text(encoding="utf-8"), "fieldcheck_list.csv", type="primary")
        st.markdown(dtable([("Site", "t", 1), ("Priority", "t", 1), ("Class (base)", "t", 2), ("Action (base)", "t", 2), ("Why", "w", 1)],
                           [[f"<b>{esc(str(r['name']))}</b><small>{r.site_id} · {esc(str(r.district))}</small>", esc(str(r.verify_level)), esc(str(r.cls_base)),
                             esc(str(r.action)), esc(str(r.verify_reasons))] for _, r in vq.head(60).iterrows()], 480, "Top 60 by priority"),
                    unsafe_allow_html=True)

    # ================================================================== method
    else:
        st.markdown(page_head("How the numbers are made, and how sure we are.", []), unsafe_allow_html=True)
        st.markdown(steps_html([
            ("Chargers", "Official BEE/MoP counts for all 75 districts + every listing with coordinates; cleaned, de-duplicated, implausible power corrected, each station counted once."),
            ("Demand", "VAHAN-based EV stock by segment → towns (urban share) → kWh/day of public charging, grown to 2030 in 3 scenarios."),
            ("Business case", "Two station designs; energy sold given existing supply; 10-year operator NPV. Profitable = Market, loss-making = Mandate."),
            ("Plan", "Integer programme: most new energy and first access within the budget, with expressway spacing, capital-only grants, equity and overrides."),
            ("Robustness", "8 stress cases, 400 joint draws, 26 sensitivity runs, record and placement tests, validation V1–V3."),
        ]), unsafe_allow_html=True)
        l, rgt = st.columns(2, gap="medium")
        with l:
            st.markdown(section("Cleaning the charger data", f"Sources: {', '.join(f'{k} {v:,}' for k, v in funnel['raw_by_source'].items())}"),
                        unsafe_allow_html=True)
            st.markdown(strip([("Raw records", f"{funnel['raw_total']:,}", "India export + OSM"), ("Inside UP", f"{funnel['valid_in_state']:,}", "valid location"),
                               ("Unique", f"{funnel['unique_stations']:,}", f"{funnel['duplicates_removed']} duplicates merged"),
                               ("Counted public", f"{funnel['counted_public']:,}", f"{funnel['restricted_access']} restricted, {funnel['power_flagged']} power corrected")]),
                        unsafe_allow_html=True)
        with rgt:
            st.markdown(section("Field check", "Does the trust score match reality?"), unsafe_allow_html=True)
            st.markdown(side("In progress", "<p>The verify-first list (Evidence page) is the call sheet: each mapped charger near a high-priority "
                                            "site, to test the official 49% working rate. Results appear here after the next rebuild.</p>"), unsafe_allow_html=True)
        st.markdown(section("Scaling to India"), unsafe_allow_html=True)
        st.markdown(steps_html([
            ("Now", "UP pilot + national screen of 36 states/UTs, 4-minute rebuild, 67 automatic checks."),
            ("0–3 months", "District VAHAN, field check of high-priority sites, operator costs, DISCOM feeder data."),
            ("3–9 months", "Next 5 states: one config file each, same national inputs."),
            ("9–18 months", "All India; PM E-DRIVE tender results and OCPI usage feeds calibrate the model."),
            ("Always", "Learning loop: invited → bid → built → observed use → re-estimate."),
        ]), unsafe_allow_html=True)
        st.markdown(section("Sources and assumptions"), unsafe_allow_html=True)
        with st.expander("Where every layer comes from"):
            st.markdown(dtable([("Layer", "t", 1), ("Source", "w", 1), ("Date", "r", 2), ("Licence", "t", 3), ("Type", "t", 2)],
                               [[f"<b>{esc(str(x['layer']))}</b>", esc(str(x['source'])), esc(str(x['date'])), esc(str(x['licence'])), esc(str(x['type']))]
                                for x in F["provenance"]], 600), unsafe_allow_html=True)
        with st.expander("All assumptions, low / base / high, with sources"):
            num = lambda v: "–" if pd.isna(v) else (f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.4g}")  # noqa: E731
            asm = pd.read_csv(CONFIG / "assumptions.csv")
            st.markdown(dtable([("Assumption", "t", 1), ("Low", "r", 1), ("Base", "r", 1), ("High", "r", 1), ("Type", "t", 3), ("Source", "w", 2), ("Note", "w", 3)],
                               [[f"<b>{esc(str(r.key))}</b><small>{esc(str(r.unit))}</small>", num(r.low), num(r.base), num(r.high), esc(str(r.type)),
                                 esc(str(r.source)) if pd.notna(r.source) else "", esc(str(r.note)) if pd.notna(r.note) else ""] for r in asm.itertuples()], 620,
                               f"{len(asm)} assumptions. Every number in the model traces back to a row here."), unsafe_allow_html=True)
        st.caption("Software developed with AI assistance (Claude, Anthropic); an independent review of an earlier version was prepared with OpenAI Codex. "
                   "Interface design by Tejas. Data choices, assumptions and validation are Team AIPANDA's responsibility.")

skel_slot.empty()
st.markdown(footer(F["build"]["built"], "District EVs estimated (VAHAN pending)" if proxy else "VAHAN district data",
                   funnel["unique_stations"], N_OFF), unsafe_allow_html=True)
