"""EV Infra Map India - Market vs Mandate (Team AIPANDA).   Run:  streamlit run app/streamlit_app.py

Design and layout: Tejas (frontend branch). Model wiring: every page reads ONE plan object (plan.make_plan) and its
resolved rows (plan.plan_view) for the active scenario, so map, tables, site files and exports always agree.
"""
import html as _html
import importlib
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
_cm = sys.modules.get("common")
if _cm is not None and Path(_cm.__file__).stat().st_mtime > getattr(_cm, "_LOADED_AT", 0):
    importlib.reload(_cm)
from common import PROC, CONFIG, RAW, A  # noqa: E402
import plan as P  # noqa: E402
from p4_viability import stress_cases  # noqa: E402
from sitefile import ACTION_TEXT, reasons, site_file_html  # noqa: E402
from ui import (CSS, COL, INK, PLOTLY_LAYOUT, brand, page_head, section, strip, compare_tile, split_tile,  # noqa: E402
                certainty_tile, reality_tile, first_sites_tile, steps_html, side, legend_rows, skeleton, state,
                footer, scenario_card, map_loader, dtable, cbar, info_badge, pop_head, pop_label, pop_ends, site_row_caption,
                splash, busy_pill, BUSY_JS, charger_icon)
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
st.html("""<style>
.decide{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:6px 0 14px}
.decide>div{background:#fff;border:1px solid #e6e8eb;border-radius:16px;padding:14px 16px}
.decide .n{font-size:28px;font-weight:800;line-height:1}
.decide .t{font-weight:700;margin:6px 0 4px}
.decide .o,.ctype .o{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:#6b7079;font-weight:700}
.decide p{font-size:13px;color:#3b3f45;margin:4px 0 0;line-height:1.45}
.ctype{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:6px 0 14px}
.ctype>div{background:#fff;border:1px solid #e6e8eb;border-radius:16px;padding:14px 16px}
.ctype .n{font-size:26px;font-weight:800}
.ctype .ic{width:56px;height:56px;margin-bottom:8px}
.ctype .ic svg{display:block}
.ctype .t{font-weight:700;margin:2px 0}
.ctype p{font-size:12px;color:#6b7079;margin:4px 0 0;line-height:1.4}
.ctype .alt{background:#f6f7f8;border-style:dashed}
.formula{background:#fff;border:1px solid #e6e8eb;border-radius:16px;padding:14px 18px;font-size:14px;line-height:1.9}
.formula code{background:#f3f4f5;border-radius:6px;padding:1px 6px;font-size:13px}
.formula .res{font-weight:800}
@media (max-width:800px){.decide,.ctype{grid-template-columns:1fr}}
</style>""")

SCN = ["low", "base", "high"]
SCN_NAME = {"low": "Low demand", "base": "Base case", "high": "High demand"}
SCN_DESC = {"low": "Fewer EVs, slower growth, less public charging", "base": "VAHAN-based stock and trend growth",
            "high": "More EVs, faster growth, more public charging"}
SCN_LINE = {"low": "#b4b8bf", "base": "#6b7079", "high": INK}
PAGES = ["Overview", "India", "Map", "Planner", "Scenarios", "Stress", "Requirements", "Highways", "Chargers", "Site file", "Evidence", "Method"]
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
                                      "validation", "stress", "requirements_summary", "requirements_types", "national_meta",
                                      "supply_meta", "build", "ml_validation", "highways_meta"]}
    F["highways_geo"] = json.loads((PROC / "highways.geojson").read_text(encoding="utf-8"))
    T = {n: pd.read_csv(PROC / f"{n}.csv") for n in ["requirements_district", "requirements_corridor", "requirements_types",
                                                    "highway_stops", "record_influence", "verify_queue"]}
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
        c_brand, c_nav = st.columns([0.8, 5.4], vertical_alignment="center", gap="small")
        with c_brand:
            st.markdown(brand(), unsafe_allow_html=True)
        page = st.session_state.get("page", "Overview")
        with c_nav:
            if nav_enabled:
                picked = st.segmented_control("Navigation", PAGES, default=page, key="nav", label_visibility="collapsed")
                page = picked or page
        return page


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
page = topbar()
st.session_state.page = page
_dm = F["demand_meta"]
DATA_STATUS = (f"VAHAN district data for {_dm['vahan_districts']} of 75 districts" if _dm.get("vahan_districts")
               else ("District EVs estimated (VAHAN pending)" if proxy else "VAHAN district data"))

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


st.session_state.setdefault("budget", int(headline["budget_cr"]))


n_custom = sum(st.session_state[k] != v for k, v in PRIORITY_DEFAULTS.items())
custom = n_custom > 0
_e = st.session_state.pr_energy
ENERGY_TXT = "Balanced" if abs(_e - 0.5) < 1e-9 else (f"{round((1 - _e) * 100)}% reach" if _e < 0.5 else f"{round(_e * 100)}% energy")
n_ovr = len(st.session_state.get("ex", [])) + len(st.session_state.get("fo", []))

st.write("")
with st.container(key="toolbar"):
    t1, t2, t3, t4 = st.columns([2.6, 1.6, 1.1, 1.1], gap="medium", vertical_alignment="bottom")
    with t1:
        budget = st.slider("Public budget, ₹ crore", 1, 50, step=1, key="budget")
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

# ------------------------------------------------------------------ live numbers shared by Overview, India and Requirements
UP_NAT = nat.set_index("shapeName").loc["Uttar Pradesh"]
PMED = F["national_meta"].get("pm_edrive", {})
RT = F["requirements_types"]["by_scenario_year"]
CAP_ELIG_CR = elig.shortfall.sum() / 1e7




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
        n_build_now = int((p.group == "Build now").sum()) if "group" in p else 0
        st.markdown(section("Three decisions for Uttar Pradesh", f"{SCN_NAME[sc]} · ₹{budget} crore plan"), unsafe_allow_html=True)
        st.markdown(
            "<div class='decide'>"
            f"<div><div class='o'>State nodal agency (UPNEDA) with the Transport Dept</div><div class='n'>{summ['sites']}</div>"
            f"<div class='t'>Fund the Mandate sites by reverse auction</div>"
            f"<p>₹{summ['spent_cr']:.1f} crore. Each site's support is the bid ceiling. "
            f"{f'Start with the {n_build_now} build-now sites. ' if n_build_now else ''}DISCOM confirms grid capacity first; "
            f"verify-first sites are checked on the ground before award.</p></div>"
            f"<div><div class='o'>Urban local bodies, development authorities, UPPCL</div><div class='n'>{n_market}</div>"
            f"<div class='t'>Invite private bids at Market sites, no subsidy</div>"
            f"<p>These sites are profitable on their own. Offer land, permits and a quick grid connection instead of money, "
            f"so public funds go only where the market will not build.</p></div>"
            f"<div><div class='o'>State to Ministry of Heavy Industries</div><div class='n'>₹{CAP_ELIG_CR:,.0f} cr</div>"
            f"<div class='t'>Ask PM E-DRIVE for UP's share</div>"
            f"<p>UP has {UP_NAT.share_registrations_2024:.0%} of India's 2024 EV registrations but {UP_NAT.share_public_stations:.0%} of its "
            f"public stations. ₹{PMED.get('allocation_cr', 2000):,.0f} crore is allocated pan-India with no state split, and nothing was "
            f"released by 24 Mar 2026. Supporting every capital-eligible Mandate site costs ₹{CAP_ELIG_CR:,.1f} crore.</p></div>"
            "</div>", unsafe_allow_html=True)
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
        st.markdown(section("Is the money following the need?", "PM E-DRIVE public-charging money vs where new EVs are"), unsafe_allow_html=True)
        st.markdown(strip([
            ("PM E-DRIVE for public charging", f"₹{PMED.get('allocation_cr', 2000):,.0f} cr", "pan-India, guidelines issued 26 Sep 2025"),
            ("State-wise allocation", "None", "allocated on a pan-India basis"),
            ("Released by 24 Mar 2026", f"₹{PMED.get('released_as_of_2026_03_24_cr', 0):,.0f}", "MHI, Rajya Sabha USQ 3910"),
            ("UP's need-based share", f"₹{UP_NAT.pm_edrive_need_share_cr:,.0f} cr",
             f"{UP_NAT.share_registrations_2024:.1%} of 2024 EV registrations"),
        ], invert_first=True), unsafe_allow_html=True)
        gp = nat.dropna(subset=["share_registrations_2024"]).sort_values("station_share_gap_pp", ascending=False)
        h1, h2 = st.columns([4, 1], vertical_alignment="bottom")
        h1.markdown(section("Where stations lag new EVs most", "Share of India's 2024 EV registrations minus share of public stations"),
                    unsafe_allow_html=True)
        with h2, st.container(horizontal_alignment="right"):
            st.download_button("All states, CSV", nat.to_csv(index=False), "national_states.csv", type="primary")
        gmax = float(gp.station_share_gap_pp.abs().max() or 1)
        st.markdown(dtable([("State / UT", "t", 1), ("Share of 2024 EVs", "r", 1), ("Share of stations", "r", 1),
                            ("Gap, points", "r", 1), ("Need-based share of ₹2,000 cr", "r", 2)],
                           [[f"<b>{esc(r.shapeName)}</b>" + (" <span class='chip2'>pilot</span>" if r.shapeName == "Uttar Pradesh" else ""),
                             f"{r.share_registrations_2024:.1%}", f"{r.share_public_stations:.1%}",
                             cbar(max(r.station_share_gap_pp, 0), gmax, f"{r.station_share_gap_pp:+.1f}"),
                             f"₹{r.pm_edrive_need_share_cr:,.0f} cr"] for r in gp.itertuples()], 420,
                           "Need-based share = ₹2,000 crore split by 2024 EV registrations: a benchmark for a state's request, not an "
                           "official allocation. A positive gap means the state has more of India's new EVs than of its stations. "
                           "Sources: MoRTH LS USQ 3172; MHI RS USQ 3910 and LS USQ 2567."), unsafe_allow_html=True)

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
        st.caption("Charger counts by type (slow AC, fast DC, battery swap) are on the Chargers page; expressways against the "
                   "MoP 2024 norms are on the Highways page.")
        rd = T["requirements_district"]
        rd = rd[(rd.scenario == sc) & (rd.year == yr)].sort_values("hubs_total", ascending=False)
        h1, h2 = st.columns([4, 1], vertical_alignment="bottom")
        h1.markdown(section("By district", f"{SCN_NAME[sc]} · {yr}"), unsafe_allow_html=True)
        with h2, st.container(horizontal_alignment="right"):
            st.download_button("All years, CSV", T["requirements_district"].to_csv(index=False), "requirements_district.csv", type="primary")
        rd = rd.merge(T["requirements_types"].query("scenario == @sc and year == @yr")[
            ["district", "slow_ac_points", "fast_dc_total", "swap_stations_alternative"]], on="district", how="left")
        vmax = float(rd.hubs_total.max() or 1)
        st.markdown(dtable([("District", "t", 1), ("Hub-equivalents", "r", 1), ("Slow AC points", "r", 1), ("Fast DC 60 kW", "r", 1),
                            ("At profitable sites", "r", 2), ("Need support", "r", 2), ("Unmet, MWh/day", "r", 2), ("Rural/dispersed EVs", "r", 3)],
                           [[f"<b>{esc(r.district)}</b>", cbar(r.hubs_total, vmax, f"{r.hubs_total:,.0f}"), f"{r.slow_ac_points:,.0f}",
                             f"{r.fast_dc_total:,.0f}", f"{r.hubs_private:,.0f}", f"{r.hubs_public_support:,.0f}",
                             f"{r.gap_mwh_day:,.1f}", f"{r.evs_rural_dispersed_2025:,.0f}"] for r in rd.itertuples()], 520,
                           f"{len(rd)} districts · hub-equivalents and charger counts describe the same capacity"), unsafe_allow_html=True)
        st.download_button("Charger types by district, all years, CSV", T["requirements_types"].to_csv(index=False),
                           "requirements_charger_types.csv")

    # ================================================================== highways
    elif page == "Highways":
        hm, hs = F["highways_meta"], T["highway_stops"].copy()
        tot = hm["totals"]
        gaps = P.corridor_gaps(s, view)
        n_ok_b, n_ok_a = int((gaps.gap_before_km <= hm["norm_heavy_km"]).sum()), int((gaps.gap_after_km <= hm["norm_heavy_km"]).sum())
        # plan status of each norm stop = the candidate expressway point nearest to it on the same road (points every 25 km)
        cand = s[s.kind == "corridor"].assign(km=P.corridor_order(s)[1])[["site_id", "corridor", "km"]]
        cand["action"] = cand.site_id.map(vi.action)
        STATUS = {"Fund": "Funded hub in this plan", "Invite": "Private hub (invite bids)", "Covered": "Served by chargers nearby",
                  "Not now": "Needs support, not in budget", "Redesign": "Needs redesign", "Excluded": "Removed by officer",
                  "Low demand": "Low demand"}

        def stop_status(r):
            c = cand[cand.corridor == r.corridor]
            if c.empty:
                return pd.Series({"plan_point": "", "plan_action": "", "plan_km_off": np.nan})
            j = (c.km - r.km).abs().idxmin()
            return pd.Series({"plan_point": c.at[j, "site_id"], "plan_action": c.at[j, "action"], "plan_km_off": abs(c.at[j, "km"] - r.km)})

        hs = pd.concat([hs, hs.apply(stop_status, axis=1)], axis=1)
        hub_ok = hs.plan_action.isin(["Fund", "Invite", "Covered"]) & (hs.plan_km_off <= 12.5)
        hs["verdict"] = np.where(hs.known_charger_2km, "Charger confirmed within 2 km",
                                 np.where(hub_ok, "Hub within 12.5 km in this plan", "Gap"))
        a20 = hs[hs.norm == "every 20 km"]
        st.markdown(page_head(
            f"{len(gaps)} expressways, {tot['length_km']:,} km: the norms ask for {tot['stations_20km']} charging stations "
            f"and {tot['stations_100km']} heavy-vehicle fast stations.",
            [("20 km stops with a confirmed charger", f"{int(a20.known_charger_2km.sum())} of {len(a20)}"),
             ("20 km stops covered with this plan", f"{int((a20.verdict != 'Gap').sum())} of {len(a20)}"),
             ("Meet the 100 km fast norm with this plan", f"{n_ok_a} of {len(gaps)} (today {n_ok_b})")],
            f"Norms: {hm['norm_source']}: a public charging station every {hm['norm_any_km']} km on both sides of the road, and a fast "
            f"station for long-range and heavy EVs every {hm['norm_heavy_km']} km on each side. {hm['caveat']}"), unsafe_allow_html=True)
        order = gaps.sort_values("length_km", ascending=False).corridor.tolist()
        c1, _ = st.columns([1.4, 3])
        cor = c1.selectbox("Expressway", order, key="hw_pick")
        g, gg = hs[hs.corridor == cor], gaps.set_index("corridor").loc[cor]
        b = next(x for x in hm["by_corridor"] if x["corridor"] == cor)
        mcol, scol = st.columns([2.3, 1], gap="medium")
        with mcol:
            m = folium.Map(tiles=None, prefer_canvas=True, control_scale=True)
            folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
                             attr="Tiles © Esri — Esri, HERE, Garmin, © OpenStreetMap contributors", max_zoom=16).add_to(m)
            for f in F["highways_geo"]["features"]:
                on = f["properties"]["corridor"] == cor
                folium.GeoJson(f, style_function=lambda _, on=on: {"color": INK if on else "#b4b8bf", "weight": 5 if on else 2,
                                                                   "opacity": 0.9 if on else 0.6},
                               tooltip=f"{f['properties']['corridor']} · {f['properties']['length_km']:,.0f} km").add_to(m)
            cs = s[(s.kind == "corridor") & (s.corridor == cor)]
            for _, r in cs.iterrows():
                act = vi.loc[r.site_id, "action"]
                folium.CircleMarker([r.lat, r.lon], radius=7, color="white", weight=1.5, fill=True, fill_color=COL.get(act, "#d5d8dd"),
                                    fill_opacity=0.95, tooltip=f"{r['name']} · candidate hub · {STATUS.get(act, act)}").add_to(m)
            for _, r in g.iterrows():
                heavy = r.norm != "every 20 km"
                folium.CircleMarker([r.lat, r.lon], radius=9 if heavy else 4, color=COL["Mandate"] if heavy else INK, weight=2.5 if heavy else 1.5,
                                    fill=True, fill_color="white", fill_opacity=0.0 if heavy else 1,
                                    tooltip=(f"km {r.km:.0f} · {'heavy-vehicle fast stop (100 km norm)' if heavy else 'stop (20 km norm)'} · "
                                             f"{r.district} · host town {r.host_town} ({r.host_town_km:.0f} km) · {r.verdict}")).add_to(m)
            for _, r in ch[ch.counts_as_public].iterrows():
                folium.CircleMarker([r.lat, r.lon], radius=2.5, color=INK, weight=1, fill=True, fill_color=INK, fill_opacity=1,
                                    tooltip=f"Known charger: {r['name']} · {r.power_kw:,.0f} kW").add_to(m)
            m.fit_bounds([[g.lat.min(), g.lon.min()], [g.lat.max(), g.lon.max()]], padding=(30, 30))
            st.iframe(m.get_root().render(), height=560)
        with scol:
            ok = lambda km: "meets" if km <= hm["norm_heavy_km"] else "misses"  # noqa: E731
            st.markdown(side(cor, (
                f"<div class='srow'><div>Length<small>OpenStreetMap main carriageway</small></div><b>{b['length_km']:,.0f}<small>km</small></b></div>"
                f"<div class='srow'><div>Stations, 20 km norm<small>{b['stops_20km']} stops × both sides</small></div><b>{b['stations_20km']}</b></div>"
                f"<div class='srow'><div>Heavy-vehicle fast stations<small>{b['stops_100km']} stops × both sides, 100 km norm</small></div>"
                f"<b>{b['stations_100km']}</b></div>"
                f"<div class='srow'><div>Longest stretch without a hub<small>without public money · {ok(gg.gap_before_km)} the 100 km norm</small></div>"
                f"<b>{gg.gap_before_km:,.0f}<small>km</small></b></div>"
                f"<div class='srow'><div>With this plan<small>{ok(gg.gap_after_km)} the 100 km norm</small></div><b>{gg.gap_after_km:,.0f}<small>km</small></b></div>"
                f"<div class='srow'><div>Districts<small>{esc(', '.join(b['districts']))}</small></div><b>{len(b['districts'])}</b></div>")),
                unsafe_allow_html=True)
            st.markdown(side("On the map", legend_rows([
                ("Stop, 20 km norm (white)", INK, len(g[g.norm == 'every 20 km'])), ("Heavy-vehicle fast stop, 100 km norm (ring)", COL["Mandate"],
                                                                                     len(g[g.norm != 'every 20 km'])),
                ("Candidate hub: funded", COL.get("Fund", INK), int((cs.site_id.map(vi.action) == "Fund").sum())),
                ("Candidate hub: invite private bids", COL.get("Invite", "#3f5fbf"), int((cs.site_id.map(vi.action) == "Invite").sum())),
                ("Candidate hub: other", "#d5d8dd", int((~cs.site_id.map(vi.action).isin(["Fund", "Invite"])).sum()))])),
                unsafe_allow_html=True)
        h1, h2 = st.columns([4, 1], vertical_alignment="bottom")
        h1.markdown(section(f"Stops on the {cor}", f"km from the {esc(str(g.sort_values('km').district.iloc[0]))} end · host town = nearest town for land and power"),
                    unsafe_allow_html=True)
        with h2, st.container(horizontal_alignment="right"):
            st.download_button("All stops, CSV", hs.drop(columns=["stations_for_norm"]).to_csv(index=False), "highway_stops.csv", type="primary")
        VC = {"Gap": COL["Mandate"], "Charger confirmed within 2 km": "#2e7d32", "Hub within 12.5 km in this plan": "#3f5fbf"}
        st.markdown(dtable([("km", "r", 1), ("Norm", "t", 1), ("District", "t", 2), ("Host town", "t", 1), ("Nearest known charger", "r", 2),
                            ("Nearest candidate hub", "t", 2), ("Verdict", "t", 1)],
                           [[f"<b>{r.km:.0f}</b>", "Heavy-vehicle fast, 100 km" if r.norm != "every 20 km" else "Any charger, 20 km",
                             esc(str(r.district)), f"<b>{esc(str(r.host_town))}</b><small>{r.host_town_km:.0f} km away</small>",
                             f"{r.nearest_charger_km:,.0f} km", f"{esc(STATUS.get(r.plan_action, '–'))}<small>{esc(str(r.plan_point))}, {r.plan_km_off:.0f} km</small>",
                             f"<span class='chip2' style='background:{VC[r.verdict]};color:#fff'>{esc(r.verdict)}</span>"]
                            for r in g.sort_values(["km", "norm"]).itertuples()], 480,
                           f"{len(g)} stops · each needs a station on both sides of the road · 'Gap' = no charger confirmed and no hub planned "
                           "nearby"), unsafe_allow_html=True)
        st.markdown(section("All expressways against the norms", f"{SCN_NAME[sc]} · ₹{budget} crore plan"), unsafe_allow_html=True)
        sm = pd.DataFrame(hm["by_corridor"]).merge(gaps[["corridor", "gap_before_km", "gap_after_km"]], on="corridor")
        cov = hs[hs.norm == "every 20 km"].groupby("corridor").verdict.apply(lambda v: int((v != "Gap").sum()))
        sm["covered_20"] = sm.corridor.map(cov).fillna(0).astype(int)
        mk = lambda km: ("<b style='color:#2e7d32'>Meets</b>" if km <= hm["norm_heavy_km"] else f"<b style='color:{COL['Mandate']}'>Gap</b>")  # noqa: E731
        st.markdown(dtable([("Expressway", "t", 1), ("Length, km", "r", 1), ("Stations, 20 km norm", "r", 1), ("20 km stops covered", "r", 1),
                            ("Heavy fast stations, 100 km", "r", 2), ("Longest gap without public money", "r", 2), ("With this plan", "r", 1),
                            ("100 km norm", "t", 1)],
                           [[f"<b>{esc(r.corridor)}</b>", f"{r.length_km:,.0f}", f"{r.stations_20km}", f"{r.covered_20} of {r.stops_20km}",
                             f"{r.stations_100km}" if r.stations_100km else "– <small>under 100 km</small>",
                             f"{r.gap_before_km:,.0f} km", f"{r.gap_after_km:,.0f} km", mk(r.gap_after_km)]
                            for r in sm.sort_values("length_km", ascending=False).itertuples()], 400,
                           "Candidate hubs are every 25 km, so a 20 km stop is counted as covered when a funded, private or already-served hub "
                           "is within 12.5 km. The longest gap counts hubs that are served today or privately viable, then adds the funded ones."),
                    unsafe_allow_html=True)

    # ================================================================== chargers
    elif page == "Chargers":
        tm = F["requirements_types"]
        yr = st.segmented_control("Year", [2026, 2027, 2030], default=2030, key="ch_year") or 2030
        ty, sg = RT[sc][str(yr)], tm["segments"][sc][str(yr)]
        unmet = sum(v["unmet_kwh_day"] for v in sg.values()) / 1000
        st.markdown(page_head(
            f"By {yr}: {ty['slow_ac_points']:,} slow AC points and {ty['fast_dc_total']:,} fast DC chargers of public charging are needed.",
            [("Unmet public charging", f"{unmet:,.0f} MWh/day"),
             ("Slow AC at profitable sites", f"{ty['slow_ac_points_private']:,} of {ty['slow_ac_points']:,}"),
             ("Fast DC at profitable sites", f"{ty['fast_dc_private']:,} of {ty['fast_dc_total']:,}")], tm["note"]), unsafe_allow_html=True)
        st.markdown(
            "<div class='ctype'>"
            f"<div><div class='ic'>{charger_icon('ac')}</div><div class='o'>e-scooters, e-bikes, e-rickshaws, e-autos</div><div class='n'>{ty['slow_ac_points']:,}</div>"
            f"<div class='t'>Slow AC point, 3.3 kW</div><p>Light-EV AC socket (Bharat AC-001 class). About {tm['ac_point_kwh_day']:.0f} kWh a day "
            f"each, the use the standard hub design assumes. Cheapest to install; most of the need by count.</p></div>"
            f"<div><div class='ic'>{charger_icon('dc')}</div><div class='o'>e-cars and taxis in towns</div><div class='n'>{ty['fast_dc_town']:,}</div>"
            f"<div class='t'>Fast DC charger, 60 kW</div><p>CCS2 connector. About {tm['dc_charger_kwh_day']:.0f} kWh a day each. "
            f"Two of these anchor every standard hub.</p></div>"
            f"<div><div class='ic'>{charger_icon('hw')}</div><div class='o'>Expressway through-traffic</div><div class='n'>{ty['fast_dc_expressway']:,}</div>"
            f"<div class='t'>Fast DC charger, 60 kW</div><p>Sized from expressway demand. The MoP 2024 spacing norms are on the "
            f"Highways page.</p></div>"
            f"<div class='alt'><div class='ic'>{charger_icon('swap')}</div><div class='o'>Option for e-rickshaw fleets</div><div class='n'>{ty['swap_stations_alternative']:,}</div>"
            f"<div class='t'>Battery-swap station</div><p>If {A('swap_share_3w', sc):.0%} of e-rickshaw charging moved to swapping, these would "
            f"replace about {ty['ac_points_replaced_by_swap']:,} slow points. An option, not added to the counts.</p></div>"
            "</div>", unsafe_allow_html=True)
        st.markdown(section("The right charger for each vehicle", f"{SCN_NAME[sc]} · public charging only (home charging excluded)"),
                    unsafe_allow_html=True)
        ICON = lambda k, txt: f"<span style='display:inline-flex;align-items:center;gap:8px'>{charger_icon(k, 26)}{txt}</span>"  # noqa: E731
        VEH = [("2w", "e-2W", "scooters, motorcycles", ICON("ac", "Slow AC 3.3 kW")), ("3w", "e-3W", "e-rickshaws, e-autos", ICON("ac", "Slow AC 3.3 kW")),
               ("4w", "e-car", "cars and taxis", ICON("dc", "Fast DC 60 kW"))]
        rows = []
        for k, nm_, sub, chg in VEH:
            rows.append([f"<b>{nm_}</b><small>{sub}</small>", f"{dd[f'stock_{k}_{sc}'].sum():,.0f}", f"{A(f'km_day_{k}'):g}",
                         f"{A(f'kwh_km_{k}'):g}", f"{A(f'km_day_{k}') * A(f'kwh_km_{k}'):.1f}",
                         f"{A(f'public_share_{k}_town', sc):.0%}–{A(f'public_share_{k}_metro', sc):.0%}",
                         f"{sg[k]['demand_kwh_day'] / 1000:,.0f}", f"{sg[k]['unmet_kwh_day'] / 1000:,.0f}", chg])
        rows.append(["<b>Expressway traffic</b><small>through-trips</small>", "–", "–", "–", "–", "–",
                     f"{sg['expressway']['demand_kwh_day'] / 1000:,.1f}", f"{sg['expressway']['unmet_kwh_day'] / 1000:,.1f}", ICON("hw", "Fast DC 60 kW")])
        st.markdown(dtable([("Vehicle", "t", 1), ("EVs in UP, 2025", "r", 1), ("km a day", "r", 2), ("kWh per km", "r", 2),
                            ("kWh a day per vehicle", "r", 2), ("Charged in public", "r", 2), (f"Public demand {yr}, MWh/day", "r", 1),
                            ("Unmet, MWh/day", "r", 1), ("Charger", "t", 1)], rows, 320,
                           "Public share runs from small towns to metros. Demand counts EVs in candidate towns and their growth to the year shown; "
                           "rural and dispersed EVs are reported on the Requirements page. Buses and goods vehicles are not modelled yet."),
                    unsafe_allow_html=True)
        st.markdown(section("How the need grows", SCN_NAME[sc]), unsafe_allow_html=True)
        yrs = ["2026", "2027", "2030"]
        TYPES = [("slow_ac_points", "Slow AC points, 3.3 kW"), ("fast_dc_town", "Fast DC 60 kW, towns"),
                 ("fast_dc_expressway", "Fast DC 60 kW, expressways"), ("swap_stations_alternative", "Battery-swap stations (option)")]
        st.markdown(dtable([("Charger type", "t", 1)] + [(y, "r", 1) for y in yrs],
                           [[f"<b>{lbl}</b>"] + [f"{RT[sc][y][k]:,}" for y in yrs] for k, lbl in TYPES], 260), unsafe_allow_html=True)
        h1, h2 = st.columns([4, 1], vertical_alignment="bottom")
        h1.markdown(section("By district", f"{SCN_NAME[sc]} · {yr}"), unsafe_allow_html=True)
        with h2, st.container(horizontal_alignment="right"):
            st.download_button("All years, CSV", T["requirements_types"].to_csv(index=False), "requirements_charger_types.csv", type="primary")
        td = T["requirements_types"].query("scenario == @sc and year == @yr").sort_values("slow_ac_points", ascending=False)
        amax = float(td.slow_ac_points.max() or 1)
        st.markdown(dtable([("District", "t", 1), ("Slow AC points", "r", 1), ("of which at profitable sites", "r", 2), ("Fast DC, towns", "r", 1),
                            ("Fast DC, expressways", "r", 1), ("Fast DC at profitable sites", "r", 2), ("Swap stations (option)", "r", 2)],
                           [[f"<b>{esc(r.district)}</b>", cbar(r.slow_ac_points, amax, f"{r.slow_ac_points:,}"), f"{r.slow_ac_points_private:,}",
                             f"{r.fast_dc_town:,}", f"{r.fast_dc_expressway:,}", f"{r.fast_dc_private:,}", f"{r.swap_stations_alternative:,}"]
                            for r in td.itertuples()], 520, f"{len(td)} districts"), unsafe_allow_html=True)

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
                page_html = site_file_html(r, v, plan, DATA_STATUS, BID)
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
        nm = F["national_meta"]
        loo = F["ml_validation"].get("leave_one_out", {})
        VERDICT = {"Matches": "#2e7d32", "Consistent": "#3f5fbf", "Directional": "#6b7079", "Weak": "#f26b1d"}
        pct = lambda a, b: f"{(a / b - 1) * 100:+.1f}%" if b else "–"  # noqa: E731
        checks = [
            ("Public stations, India", f"{nm['stations_sum']:,}", "sum of 36 state rows",
             f"{nm['stations_total_reported']:,}", "total stated in MoRTH LS USQ 3172", pct(nm["stations_sum"], nm["stations_total_reported"]), "Matches"),
            ("Public stations, India, second ministry", f"{nm['stations_total_reported']:,}", "MoRTH / BEE, 1 Aug 2025",
             f"{nm.get('installed_5yr_sum', 0):,}", "MHI LS USQ 2567, installed in 5 years",
             pct(nm["stations_total_reported"], nm.get("installed_5yr_sum", 0)), "Consistent"),
            ("Public stations, UP", f"{N_OFF:,}", "sum of 75 district counts (RS USQ 2319)",
             f"{UP_NAT.public_stations_2025_08_01:,.0f}", "UP total in MoRTH LS USQ 3172", pct(N_OFF, UP_NAT.public_stations_2025_08_01), "Matches"),
            ("Public stations, UP, second ministry", f"{UP_NAT.public_stations_2025_08_01:,.0f}", "MoRTH / BEE",
             f"{nm.get('up_installed_5yr', 0):,}", "MHI LS USQ 2567", pct(UP_NAT.public_stations_2025_08_01, nm.get("up_installed_5yr", 0)), "Consistent"),
            ("UP EV additions, one year", f"{v3['implied_gross_additions']:,.0f}", "implied by our stock and growth",
             f"{v3['morth_reported_2024']:,}", "registered in 2024 (MoRTH)", pct(v3["implied_gross_additions"], v3["morth_reported_2024"]), "Consistent"),
            ("District EVs, 12 districts without VAHAN", f"ρ {loo.get('2w', {}).get('model', {}).get('spearman', float('nan')):.2f}",
             "ridge model, leave-one-out on 63 VAHAN districts (e-2W)",
             f"ρ {loo.get('2w', {}).get('population_proxy', {}).get('spearman', float('nan')):.2f}", "population split, same test", "–", "Consistent"),
            ("District EVs vs where stations are", f"ρ {v1['spearman_evs_vs_official_chargers']:.2f}", "our district EVs",
             f"ρ {v1['spearman_population_vs_official_chargers']:.2f}", "population alone, vs official station counts", "–", "Weak"),
            ("Where operators actually built", f"AUC {v2['auc_npv_without_supply']:.2f}", f"our business case, {v2['sites_with_mapped_charger']} sites",
             f"AUC {v2['auc_population_only']:.2f}", "population alone", "–", "Directional"),
            ("Station locations we can map", f"{int(ch.counts_as_public.sum())}", "public chargers with coordinates",
             f"{N_OFF:,}", "official UP count", f"{ch.counts_as_public.sum() / N_OFF:.0%} coverage", "Weak"),
        ]
        st.markdown(section("Checked against outside sources", "Our number next to an independent one"), unsafe_allow_html=True)
        st.markdown(dtable([("What", "t", 1), ("Our number", "r", 1), ("Independent source", "r", 1), ("Difference", "r", 2), ("Verdict", "t", 1)],
                           [[f"<b>{esc(w)}</b>", f"<b>{esc(a)}</b><small>{esc(an)}</small>", f"<b>{esc(b)}</b><small>{esc(bn)}</small>", esc(d),
                             f"<span class='chip2' style='background:{VERDICT[v]};color:#fff'>{v}</span>"] for w, a, an, b, bn, d, v in checks],
                           520, "Matches = same figure. Consistent = within a few percent or better than the alternative. Directional = small "
                                "sample. Weak = no better than a simple rule, or thin data; handled by the verify-first list and official counts."),
                    unsafe_allow_html=True)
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
        st.markdown(section("The formula, worked for one site", f"Real numbers from the model · {SCN_NAME[sc].lower()}"), unsafe_allow_html=True)
        towns_ = s[s.kind == "town"]
        default_ex = p.site_id.iloc[0] if len(p) and p.site_id.iloc[0] in set(towns_.site_id) else towns_.site_id.iloc[0]
        opts = list(towns_.sort_values("name").site_id)
        ex_id = st.selectbox("Site", opts, index=opts.index(default_ex), format_func=label, key="m_site")
        r = si.loc[ex_id]
        SEGN = {"2w": "e-2W", "3w": "e-3W", "4w": "e-car"}
        lines = []
        for g in ("2w", "3w", "4w"):
            ev, kmd, kwk, shr = r[f"evs_{g}_{sc}"], A(f"km_day_{g}"), A(f"kwh_km_{g}"), A(f"public_share_{g}_{r.area}", sc)
            lines.append(f"{SEGN[g]}: <code>{ev:,.0f} EVs</code> × <code>{kmd:g} km/day</code> × <code>{kwk:g} kWh/km</code> × "
                         f"<code>{shr:.0%} charged in public</code> = <span class='res'>{r[f'd_{g}_{sc}']:,.0f} kWh/day</span> (2025)")
        n_ = r[f"npv_{sc}"]
        cls_ = r[f"cls_{sc}"]
        st.markdown(
            f"<div class='formula'><b>{esc(str(r['name']))}</b>, {esc(str(r.district))} ({esc(str(r.area))})<br>"
            "<b>1. Public charging demand</b> = EVs nearby × km a day × energy per km × share charged in public<br>"
            + "<br>".join(lines)
            + f"<br><b>2. Grown to 2026</b> at each vehicle type's growth rate: <span class='res'>{r[f'demand_{sc}']:,.0f} kWh/day</span>"
            f"<br><b>3. Unmet</b> = demand − usable existing supply <code>{r.supply_kwh_day:,.0f} kWh/day</code> = "
            f"<span class='res'>{r[f'gap_{sc}']:,.0f} kWh/day</span>"
            f"<br><b>4. Business case</b>: {esc(str(r[f'design_{sc}']))} design, sells <code>{r[f'served_{sc}']:,.0f} kWh/day</code> at a margin of "
            f"<code>₹{A('tariff') - A('energy_cost'):g}/kWh</code> (price ₹{A('tariff'):g} − power ₹{A('energy_cost'):g}), 10 years at "
            f"{A('discount_rate'):.0%} → operator NPV <span class='res'>₹{n_ / 1e5:,.1f} lakh</span>"
            f"<br><b>5. Decision</b>: <span class='res' style='color:{COL.get(cls_, INK)}'>{esc(cls_)}</span>"
            + (f", support needed ₹{r[f'shortfall_{sc}'] / 1e5:,.1f} lakh" if cls_ == "Mandate" else "")
            + "</div>", unsafe_allow_html=True)
        st.caption("Change the site above: every number is read from the same results the other pages use. "
                   "A site is 'needed' when the unmet demand is at least a quarter of a hub, or when nobody nearby has a working charger.")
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
st.markdown(footer(F["build"]["built"], DATA_STATUS,
                   funnel["unique_stations"], N_OFF), unsafe_allow_html=True)
