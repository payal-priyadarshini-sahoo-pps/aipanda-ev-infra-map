"""EV Infra Map India - Market vs Mandate (Team AIPANDA).  Run:  streamlit run app/streamlit_app.py"""
import json
import sys
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "app"))
from common import PROC, CONFIG  # noqa: E402
import p5_optimise as opt  # noqa: E402
from sitefile import site_file_html  # noqa: E402
from ui import (CSS, COL, INK, PLOTLY_LAYOUT, brand, page_head, section, strip, compare_tile, split_tile,  # noqa: E402
                certainty_tile, reality_tile, first_sites_tile, steps_html, side, legend_rows, skeleton, state,
                footer, scenario_card, map_loader, dtable, cbar, info_badge, pop_head, pop_label, pop_ends, site_row_caption, splash, busy_pill, BUSY_JS)
import html as _html  # noqa: E402
from boot_splash import install as _install_splash  # noqa: E402

HTML_SPLASH = _install_splash()

st.set_page_config(page_title="EV Infra Map · Market vs Mandate", page_icon=str(ROOT / "app" / "favicon.png"),
                   layout="wide", initial_sidebar_state="collapsed")
# One fixed, out-of-flow container that always holds the same three slots, so the page below never shifts:
#  1. splash: sent first with its own small stylesheet so it beats Streamlit's 500 ms default skeleton;
#     shown once per visit or reload, about 1.5 s, then fades out
#  2. the "Updating" pill and 3. the click-feedback hook (see ui.BUSY_JS)
with st.container(key="boot"):
    splash_slot = st.empty()
    if not st.session_state.get("_splashed"):
        st.session_state._splashed = True
        if not HTML_SPLASH:                     # the page itself already carries the splash (see boot_splash.py)
            splash_slot.markdown(splash(), unsafe_allow_html=True)
    st.markdown(busy_pill(), unsafe_allow_html=True)
    st.iframe(BUSY_JS, height=1)
st.html(CSS)                                    # st.html skips the markdown parser: faster on every rerun

SCN = ["low", "base", "high"]
SCN_NAME = {"low": "Low growth", "base": "Base case", "high": "High growth"}
SCN_DESC = {"low": "EVs adopted slower than expected", "base": "Adoption as expected from VAHAN trend",
            "high": "EVs adopted faster than expected"}
SCN_LINE = {"low": "#b4b8bf", "base": "#6b7079", "high": INK}
PAGES = ["Overview", "Map", "Budget planner", "Scenarios", "Site file", "Method"]


# ------------------------------------------------------------------ data
@st.cache_data(show_spinner=False)
def load():
    s = pd.read_csv(PROC / "sites.csv")
    ch = pd.read_csv(PROC / "chargers.csv")
    dd = pd.read_csv(PROC / "district_demand.csv")
    d = gpd.read_file(PROC / "districts.geojson")
    d["geometry"] = d.geometry.simplify(0.01, preserve_topology=True)
    d = d.merge(dd[["district", "evs_base", "chargers_all", "evs_per_charger", "stock_source"]], on="district")
    rd = lambda n: json.loads((PROC / n).read_text(encoding="utf-8"))  # noqa: E731
    return (s, ch, d, dd, rd("funnel.json"), rd("headline.json"), rd("provenance.json"), rd("fieldcheck_summary.json"),
            rd("demand_meta.json"), rd("lookback.json"), rd("sensitivity.json"))


@st.cache_data(show_spinner=False)
def run_compare(budget_cr, sc, w_energy, w_equity, exclude, force, reserve):
    s = pd.read_csv(PROC / "sites.csv")
    return opt.compare(s, budget_cr * 1e7, sc, w_energy, list(exclude), list(force), w_equity, reserve)


@st.cache_data(show_spinner=False, persist="disk")
def budget_curve(sc, w_energy, w_equity, reserve, budgets):
    s = pd.read_csv(PROC / "sites.csv")
    rows = []
    for b in budgets:
        r = opt.compare(s, b * 1e7, sc, w_energy, [], [], w_equity, reserve)
        rows.append(dict(budget=b, sites=r["ours_sites"], kwh=r["ours_extra_kwh"], access=r["ours_new_access"],
                         spent=r["ours_spent_cr"]))
    return rows


def topbar(nav_enabled=True):
    with st.container(key="topbar"):
        c_brand, c_nav, c_right = st.columns([1.1, 3, 1.1], vertical_alignment="center")
        with c_brand:
            st.markdown(brand(), unsafe_allow_html=True)
        page = st.session_state.get("page", "Overview")
        with c_nav:
            if nav_enabled:
                picked = st.segmented_control("Navigation", PAGES, default=page, key="nav", label_visibility="collapsed")
                page = picked or page
        return page, c_right


# ------------------------------------------------------------------ load, with an error state
try:
    s, ch, districts, dd, funnel, headline, prov, fieldcheck, meta, lb, sens = load()
except Exception as err:  # results missing or unreadable
    topbar(nav_enabled=False)
    st.write("")
    st.markdown(state("The results could not be loaded",
                      "The app reads the files in data/processed, which the pipeline writes. Run rebuild_results.bat "
                      f"(about 10 seconds), then try again.<br><br><code>{type(err).__name__}: {err}</code>"),
                unsafe_allow_html=True)
    st.write("")
    if st.button("Try again", type="primary"):
        st.cache_data.clear()
        st.rerun()
    st.stop()

proxy = meta["stock_source"] != "VAHAN"
names = s.set_index("site_id")["name"].to_dict()
label = lambda i: f"{names[i]} · {i}"  # noqa: E731
DATA_NOTE = ("State EV totals are VAHAN-based. The split across districts is estimated from population until "
             "district-level VAHAN data is added. Charger counts are official (Ministry of Power).")

@st.cache_data(show_spinner=False, max_entries=256)
def mini_map(site_id, sc):
    """Small, static locator map for one site: its district outline, nearby sites and chargers."""
    r = s.set_index("site_id").loc[site_id]
    m = folium.Map(location=[r.lat, r.lon], zoom_start=9, tiles=None, zoom_control=False, scrollWheelZoom=False,
                   dragging=True, attribution_control=False, prefer_canvas=True)
    folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
                     attr="Esri", max_zoom=16).add_to(m)
    d = districts[districts.district == r.district]
    if len(d):
        folium.GeoJson(d[["district", "geometry"]].to_json(),
                       style_function=lambda f: {"fillColor": INK, "fillOpacity": 0.04, "color": "#6b7079", "weight": 1.2,
                                                 "dashArray": "4 4"}).add_to(m)
    box = lambda df: df[(df.lat - r.lat).abs().lt(0.5) & (df.lon - r.lon).abs().lt(0.6)]  # noqa: E731
    for _, o in box(s[s.site_id != site_id]).iterrows():
        folium.CircleMarker([o.lat, o.lon], radius=3.5, color="white", weight=1, fill=True, fill_color="#b4b8bf",
                            fill_opacity=1, tooltip=o["name"]).add_to(m)
    for _, o in box(ch).iterrows():
        folium.CircleMarker([o.lat, o.lon], radius=3, color=INK, fill=True, fill_opacity=1, tooltip=o["name"]).add_to(m)
    folium.CircleMarker([r.lat, r.lon], radius=20, color=INK, weight=0, fill=True,
                        fill_opacity=0.10).add_to(m)
    folium.CircleMarker([r.lat, r.lon], radius=9, color=INK, weight=3, fill=True,
                        fill_color=COL.get(r[f"cls_{sc}"], "#999"), fill_opacity=1, tooltip=r["name"]).add_to(m)
    return m.get_root().render()


# ------------------------------------------------------------------ header
page, c_right = topbar()
st.session_state.page = page
with c_right:
    st.markdown(info_badge(
        "District EVs estimated" if proxy else "VAHAN district data", proxy,
        DATA_NOTE if proxy else "EV stock by district and segment comes from VAHAN.",
        [("Mapped charger points", f"{funnel['unique_stations']} of {int(dd.chargers_official.sum()):,}"),
         ("Pipeline run", funnel.get("built", "–")),
         ("Costs and tariffs", "Sourced assumptions")]), unsafe_allow_html=True)

# ------------------------------------------------------------------ planning inputs
PRIORITY_DEFAULTS = {"pr_energy": 0.5, "pr_equity": 0.0, "pr_reserve": 25}
for k, v in PRIORITY_DEFAULTS.items():
    st.session_state.setdefault(k, v)


def reset_priorities():
    for k, v in PRIORITY_DEFAULTS.items():
        st.session_state[k] = v


def clear_override():
    st.session_state["ex"], st.session_state["fo"] = [], []


n_custom = sum(st.session_state[k] != v for k, v in PRIORITY_DEFAULTS.items())
custom = n_custom > 0
_e = st.session_state.pr_energy
ENERGY_TXT = "Balanced" if abs(_e - 0.5) < 1e-9 else (f"{round((1 - _e) * 100)}% reach" if _e < 0.5 else f"{round(_e * 100)}% energy")
n_ovr = len(st.session_state.get("ex", [])) + len(st.session_state.get("fo", []))

st.write("")
with st.container(key="toolbar"):
    t1, t2, t3, t4 = st.columns([2.6, 1.6, 1.1, 1.1], gap="medium", vertical_alignment="bottom")
    with t1:
        budget = st.slider("Public budget, ₹ crore", 5, 100, int(headline["budget_cr"]), step=5)
    with t2:
        sc = st.segmented_control("EV growth scenario", SCN, default="base", key="scn", format_func=str.title) or "base"
    with t3:
        with st.popover(f"Priorities{f' · {n_custom}' if custom else ''}", icon=":material/tune:", width="stretch"):
            st.markdown(pop_head("Priorities", "How the optimiser ranks the Mandate sites it can fund."), unsafe_allow_html=True)
            st.markdown(pop_label("What counts most", "Reach new EV owners, or deliver the most charging", ENERGY_TXT), unsafe_allow_html=True)
            w_energy = st.slider("What counts most", 0.0, 1.0, step=0.1, key="pr_energy", label_visibility="collapsed")
            st.markdown(pop_ends("More EV owners reached", "More kWh delivered"), unsafe_allow_html=True)
            st.markdown(pop_label("Aspirational Districts", "Extra weight for the districts NITI Aayog lists as lagging",
                                 f"+{st.session_state.pr_equity * 100:.0f}%"),
                        unsafe_allow_html=True)
            w_equity = st.slider("Aspirational Districts", 0.0, 1.0, step=0.25, key="pr_equity", label_visibility="collapsed")
            st.markdown(pop_ends("No extra weight", "Double weight"), unsafe_allow_html=True)
            st.markdown(pop_label("Reserved for expressways", "Share of the budget kept for chargers at regular highway spacing",
                                 f"{st.session_state.pr_reserve}%"),
                        unsafe_allow_html=True)
            reserve = st.slider("Reserved for expressways", 0, 60, step=5, key="pr_reserve", format="%d%%",
                                label_visibility="collapsed") / 100
            st.markdown(pop_ends("0%", "60%"), unsafe_allow_html=True)
            st.button("Reset to defaults", on_click=reset_priorities, disabled=not custom, width="stretch", key="pr_reset")
    with t4:
        with st.popover(f"Override{f' · {n_ovr}' if n_ovr else ''}", icon=":material/edit_location_alt:", width="stretch"):
            st.markdown(pop_head("Officer override", "Local knowledge the model does not have. The plan re-optimises around it."),
                        unsafe_allow_html=True)
            st.markdown(pop_label("Remove sites", "No land, no grid connection, or already under construction"), unsafe_allow_html=True)
            exclude = st.multiselect("Remove sites", list(s.site_id), format_func=label, key="ex",
                                     placeholder="Search a town or site ID", label_visibility="collapsed")
            st.markdown(pop_label("Lock in sites", "Already committed; the rest of the budget is planned around them"),
                        unsafe_allow_html=True)
            force = st.multiselect("Lock in sites", list(s[s[f"cls_{sc}"] == "Mandate"].site_id), format_func=label,
                                   key="fo", placeholder="Search a Mandate site", label_visibility="collapsed")
            st.button("Clear override", on_click=clear_override, disabled=not (exclude or force), width="stretch", key="ov_clear")

# Double-buffered page: the skeleton sits in its own slot while the new page is built (hidden) below it,
# and is removed only once the page is complete, so the user never sees a half-built page.
skel_slot = st.empty()
skel_slot.markdown(skeleton({"Map": "map", "Scenarios": "cards", "Budget planner": "table", "Site file": "site", "Method": "chart"}.get(page, "page"),
                                "Running the budget optimiser"),
                   unsafe_allow_html=True)
res = run_compare(budget, sc, w_energy, w_equity, tuple(exclude), tuple(force), reserve)
ours, naive = set(res["ours"]), set(res["naive"])
cls = s[f"cls_{sc}"]
n_market, n_mandate, n_covered = int((cls == "Market").sum()), int((cls == "Mandate").sum()), int((cls == "Covered").sum())
p = s[s.site_id.isin(ours)].copy()
p["support_lakh"] = p[f"vgf_{sc}"] / 1e5
p["ceiling_lakh"] = p.vgf_ceiling / 1e5
p = p.sort_values("support_lakh")

with st.container(key="pagebody"):
    # ------------------------------------------------------------------ overview
    if page == "Overview":
        evs = dd[f"stock_2w_{sc}"].sum() + dd[f"stock_3w_{sc}"].sum() + dd[f"stock_4w_{sc}"].sum()
        st.markdown(page_head(
            f"<em>₹{round(res['wasted_per_100'])} of every ₹100</em> in a ratio-based plan goes where the market would build anyway.",
            [(f"Sites funded with ₹{budget} crore", res["ours_sites"]), ("Towns the ratio plan never reaches", res["new_towns"]),
             ("EVs on UP roads", f"{evs / 1e5:,.1f} lakh")],
            DATA_NOTE if proxy else ""), unsafe_allow_html=True)
        grp = s.scenario_count
        first = [(r["name"], r.district, r.support_lakh) for _, r in p.head(4).iterrows()]
        st.markdown("<div class='bento'>"
                    + compare_tile(res, budget, sc, p.loc[p[f"cls_{sc}"].isin(["Market", "Covered"]), f"vgf_{sc}"].sum() / 1e7)
                    + split_tile(n_market, n_mandate, n_covered, s.loc[cls == "Mandate", f"vgf_{sc}"].sum() / 1e7)
                    + certainty_tile(int((grp == 3).sum()), int((grp == 2).sum()), int((grp == 1).sum()))
                    + reality_tile(lb)
                    + (first_sites_tile(first, budget) if first else
                       "<div class='tile s4 limet'><h3>No sites in the plan</h3><div class='sub'>Raise the budget or clear the override.</div></div>")
                    + "</div>", unsafe_allow_html=True)
        st.caption(f"Sources: {lb['fame2_source']}; MoP district counts via MHI USQ 2319 (01.08.2025). " + headline["definition"])

    # ------------------------------------------------------------------ map
    elif page == "Map":
        st.markdown(page_head("Every candidate site, by who should pay for it.",
                              [("Market sites", n_market), ("Mandate sites", n_mandate), ("Existing charger points", len(ch))]),
                    unsafe_allow_html=True)
        l1, l2 = st.columns([4, 1], vertical_alignment="center")
        with l1:
            mode = st.segmented_control("Layer", ["Market vs Mandate", "No-regret groups", "Our plan vs ratio plan", "Chargers by trust"],
                                        default="Market vs Mandate", key="layer", label_visibility="collapsed") or "Market vs Mandate"
        with l2, st.container(horizontal_alignment="right"):
            online_tiles = st.toggle("Basemap", value=True, help="Needs internet")

        # counts for the legend (cheap), so the layout and loader can show before the map is built
        if mode == "Chargers by trust":
            items = [(f"{b.title()} trust", COL[b], int((ch.trust_band == b).sum())) for b in ("high", "medium", "low")]
        else:
            if mode == "Market vs Mandate":
                keyser = cls
            elif mode == "No-regret groups":
                keyser = s.group.fillna("")
            else:
                keyser = s.site_id.map(lambda i: "ours" if i in ours else ("naive" if i in naive else ""))
            keys = {"Market vs Mandate": ["Market", "Mandate", "Covered"],
                    "No-regret groups": ["Build now", "Depends on assumptions", "Wait and watch"],
                    "Our plan vs ratio plan": ["ours", "naive"]}[mode]
            nm = {"ours": "Market vs Mandate plan", "naive": "Ratio plan"}
            items = [(nm.get(k, k), COL[k], int((keyser == k).sum())) for k in keys] + [("Existing charger", INK, len(ch))]

        mcol, scol = st.columns([3.3, 1], gap="medium")
        with mcol:
            map_box = st.container(key="mapwrap")
            map_box.markdown(map_loader(len(s) if mode != "Chargers by trust" else len(ch)), unsafe_allow_html=True)
        with scol:
            st.markdown(side("On the map", legend_rows(items)), unsafe_allow_html=True)
            st.markdown(side("Reading it", "<p>Circle size is public charging demand. Darker districts have more EVs per listed "
                                           "charger. Select a site to see its numbers.</p>"), unsafe_allow_html=True)
            top = s[s.site_id.isin(ours)].nlargest(5, f"served_{sc}")
            st.markdown(side("Busiest funded sites", "".join(
                f"<div class='srow'><div>{r['name']}<small>{r.district}</small></div><b>{r[f'served_{sc}']:,.0f}<small>kWh/day</small></b></div>"
                for _, r in top.iterrows()) or "<p>No sites in the plan at this budget.</p>"), unsafe_allow_html=True)

        skel_slot.empty()   # layout, legend and the map loader are ready: show them while the map itself is built
        @st.cache_data(show_spinner=False, max_entries=48)
        def map_html(mode, sc, ours, naive, online_tiles):
            """The finished map page, cached per layer, scenario, plan and basemap: switching back is instant."""
            ours, naive = set(ours), set(naive)
            m = folium.Map(location=[26.9, 80.6], zoom_start=7, tiles=None, control_scale=True, prefer_canvas=True)
            if online_tiles:
                folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
                                 attr="Tiles © Esri — Esri, HERE, Garmin, © OpenStreetMap contributors", name="Light", max_zoom=16).add_to(m)
            vmax = districts.evs_per_charger.quantile(0.95)
            folium.GeoJson(
                districts[["district", "evs_base", "chargers_all", "evs_per_charger", "geometry"]].to_json(),
                name="Districts",
                style_function=lambda f: {"fillColor": INK, "color": "#a3a8b0", "weight": 0.6,
                                          "fillOpacity": 0.02 + 0.16 * min(f["properties"]["evs_per_charger"] / vmax, 1)},
                highlight_function=lambda f: {"weight": 2, "color": INK},
                tooltip=folium.GeoJsonTooltip(["district", "evs_base", "chargers_all", "evs_per_charger"],
                                              aliases=["District", "EVs", "Chargers listed", "EVs per charger"], localize=True),
            ).add_to(m)

            def popup(r):
                tip = f"{int(r.tipping_year)}" if pd.notna(r.tipping_year) else "–"
                c = r[f"cls_{sc}"]
                row = lambda k, v: f"<tr><td style='color:#6b7079;padding:3px 0'>{k}</td><td align=right style='padding:3px 0'><b>{v}</b></td></tr>"  # noqa: E731
                return (
                    f"<div style='font-family:Manrope,Segoe UI,sans-serif;min-width:230px;color:#141414'>"
                    f"<div style='font-size:11px;color:#6b7079'>{r.site_id} · {r.district} · {r.area}</div>"
                    f"<div style='font-size:16px;font-weight:700;margin:3px 0 8px'>{r['name']}</div>"
                    f"<span style='background:{COL.get(c, '#999')};color:#fff;border-radius:99px;padding:3px 10px;font-size:11px;font-weight:700'>{c}</span>"
                    f"<table style='margin-top:10px;font-size:12px;width:100%'>"
                    + row("Demand 2026", f"{r[f'demand_{sc}']:,.0f} kWh/day") + row("Operator NPV", f"₹{r[f'npv_{sc}'] / 1e5:,.1f} lakh")
                    + row("Support needed", f"₹{r[f'vgf_{sc}'] / 1e5:,.1f} lakh") + row("Auction ceiling", f"₹{r.vgf_ceiling / 1e5:,.1f} lakh")
                    + row("Profitable from", tip) + row("Confidence", r.confidence) + "</table></div>")

            # all points go in as one GeoJSON layer per kind: about 5x faster to render than one marker object each
            def points(rows, marker_style, tooltip, popup_field=False):
                feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
                          "properties": props} for lat, lon, props in rows]
                if not feats:
                    return
                folium.GeoJson({"type": "FeatureCollection", "features": feats},
                               marker=folium.CircleMarker(radius=4, fill=True),
                               style_function=lambda f: f["properties"]["style"],
                               tooltip=folium.GeoJsonTooltip(["tip"], labels=False),
                               popup=folium.GeoJsonPopup(["popup"], labels=False, max_width=320) if popup_field else None,
                               highlight_function=None).add_to(m)

            if mode == "Chargers by trust":
                points([(r.lat, r.lon, {"tip": f"{r['name']} · trust {r.trust} ({r.trust_band}) · {r.sources}",
                                        "style": {"radius": 6, "color": "white", "weight": 1.5, "fillColor": COL[r.trust_band], "fillOpacity": 0.95}})
                        for _, r in ch.iterrows()], None, "tip")
            else:
                rows = []
                for _, r in s.sort_values(f"demand_{sc}").iterrows():
                    if mode == "Market vs Mandate":
                        key, show = r[f"cls_{sc}"], True
                    elif mode == "No-regret groups":
                        key = r.group if isinstance(r.group, str) else ""
                        show = key != ""
                    else:
                        show = r.site_id in ours or r.site_id in naive
                        key = "ours" if r.site_id in ours else "naive"
                    if show:
                        rows.append((r.lat, r.lon, {"tip": f"{r['name']} · {r[f'cls_{sc}']}", "popup": popup(r),
                                                    "style": {"radius": 4 + min(r[f"demand_{sc}"] / 1500, 10), "color": "white", "weight": 1,
                                                              "fillColor": COL.get(key, "#999"), "fillOpacity": 0.9}}))
                points(rows, None, "tip", popup_field=True)
                points([(r.lat, r.lon, {"tip": f"Existing charger: {r['name']}",
                                        "style": {"radius": 2.5, "color": INK, "weight": 1, "fillColor": INK, "fillOpacity": 1}})
                        for _, r in ch.iterrows()], None, "tip")
            return m.get_root().render()

        with map_box:   # plain HTML: st_folium spent ~9 s re-processing the map and we use none of its return values
            st.iframe(map_html(mode, sc, tuple(sorted(ours)), tuple(sorted(naive)), online_tiles), height=660)

    # ------------------------------------------------------------------ planner
    elif page == "Budget planner":
        st.markdown(page_head(f"₹{budget} crore funds {res['ours_sites']} sites, including {res['new_towns']} towns the ratio plan misses.",
                              []), unsafe_allow_html=True)
        st.markdown(strip([
            ("Sites funded", f"{res['ours_sites']}", f"{res['ours_towns']} towns, {res['ours_corridor']} expressway points"),
            ("Budget committed", f"₹{res['ours_spent_cr']:.1f} cr", f"of ₹{budget} crore available"),
            ("Extra charging", f"{res['ours_extra_kwh']:,.0f}", "kWh per day that would not exist otherwise"),
            ("New access", f"{res['ours_new_access']:,.0f}", "EV owners gaining a first nearby charger"),
        ], invert_first=True), unsafe_allow_html=True)

        if exclude or force:
            default = run_compare(budget, sc, w_energy, w_equity, (), (), reserve)
            added = set(res["ours"]) - set(default["ours"])
            removed = set(default["ours"]) - set(res["ours"])
            st.markdown(side("Your override changed the plan",
                             f"<p>Removed: {', '.join(label(i) for i in removed) or 'none'}. Added instead: "
                             f"{', '.join(label(i) for i in added) or 'none'}. Extra charging {default['ours_extra_kwh']:,.0f} → "
                             f"<b>{res['ours_extra_kwh']:,.0f}</b> kWh/day; new access {default['ours_new_access']:,.0f} → "
                             f"<b>{res['ours_new_access']:,.0f}</b> EV owners.</p>"), unsafe_allow_html=True)

        cols = {"site_id": "Site", "name": "Name", "district": "District", "kind": "Type", "support_lakh": "Support, ₹ lakh",
                "ceiling_lakh": "Auction ceiling, ₹ lakh", "tipping_year": "Profitable from", f"served_{sc}": "kWh/day",
                "new_access_evs": "New access", "group": "Group", "confidence": "Confidence"}
        table = p[list(cols)].rename(columns=cols)
        h1, h2 = st.columns([4, 1], vertical_alignment="bottom")
        h1.markdown(section("Sites in the plan", "Sorted by support needed, cheapest first"), unsafe_allow_html=True)
        if table.empty:
            st.markdown(state("No sites fit this budget",
                              f"With ₹{budget} crore and the current override, no Mandate site can be funded. Raise the budget "
                              "or remove sites from the Lock in list."), unsafe_allow_html=True)
        else:
            with h2, st.container(horizontal_alignment="right"):
                st.download_button("Download CSV", table.to_csv(index=False), f"plan_{budget}cr_{sc}.csv", type="primary", width="content")
            vmax = float(p.support_lakh.max() or 1)
            esc = _html.escape
            rows = [[f"<b>{esc(str(r['name']))}</b><small>{r.site_id} · {esc(str(r.district))}</small>",
                     esc(str(r.kind)).title(),
                     cbar(r.support_lakh, vmax, f"₹{r.support_lakh:,.1f}"),
                     f"₹{r.ceiling_lakh:,.1f}",
                     "–" if pd.isna(r.tipping_year) else f"{int(r.tipping_year)}",
                     f"{r[f'served_{sc}']:,.0f}",
                     f"{r.new_access_evs:,.0f}",
                     f"<span class='chip2'>{esc(str(r.group)) if isinstance(r.group, str) else '–'}</span>",
                     esc(str(r.confidence))] for _, r in p.iterrows()]
            st.markdown(dtable([("Site", "t", 1), ("Type", "t", 3), ("Support, ₹ lakh", "r", 1), ("Auction ceiling, ₹ lakh", "r", 2),
                                ("Profitable from", "r", 1), ("kWh/day", "r", 2), ("New access", "r", 3), ("Group", "t", 2),
                                ("Confidence", "t", 3)], rows, 560, f"{len(rows)} sites · scroll the table for more"),
                        unsafe_allow_html=True)
        st.markdown(section("Market sites", f"{n_market} sites the private sector can build without subsidy"), unsafe_allow_html=True)
        with st.expander("Show Market sites, most profitable first"):
            mk = s[cls == "Market"].sort_values(f"npv_{sc}", ascending=False)
            rows = [[f"<b>{_html.escape(str(r['name']))}</b><small>{r.site_id} · {_html.escape(str(r.district))}</small>",
                     _html.escape(str(r.area)).title(), f"{r[f'demand_{sc}']:,.0f}", f"₹{r[f'npv_{sc}'] / 1e5:,.1f}",
                     f"{int(r.hubs_needed)}" if pd.notna(r.hubs_needed) else "–"] for _, r in mk.iterrows()]
            st.markdown(dtable([("Site", "t", 1), ("Area", "t", 2), ("Demand, kWh/day", "r", 1), ("Operator NPV, ₹ lakh", "r", 1),
                                ("Hubs needed", "r", 2)], rows, 480, f"{len(rows)} sites"), unsafe_allow_html=True)

    # ------------------------------------------------------------------ scenarios
    elif page == "Scenarios":
        runs = {x: run_compare(budget, x, w_energy, w_equity, tuple(exclude), tuple(force), reserve) for x in SCN}
        cost = {x: s.loc[s[f"cls_{x}"] == "Mandate", f"vgf_{x}"].sum() / 1e7 for x in SCN}
        lo, hi = min(cost.values()), max(cost.values())
        st.markdown(page_head(f"Funding every Mandate site costs between ₹{lo:,.0f} and ₹{hi:,.0f} crore, depending on how fast EVs arrive.",
                              [("Low growth", f"₹{cost['low']:,.0f} cr"), ("Base case", f"₹{cost['base']:,.0f} cr"),
                               ("High growth", f"₹{cost['high']:,.0f} cr")]), unsafe_allow_html=True)

        def by_2032(x):
            t = s.loc[s[f"cls_{x}"] == "Mandate", f"tip_{x}"]
            return f"{(t.notna().mean() if len(t) else 0) * 100:.0f}% by 2032"

        cards = ""
        for x in SCN:
            evs_x = dd[f"stock_2w_{x}"].sum() + dd[f"stock_3w_{x}"].sum() + dd[f"stock_4w_{x}"].sum()
            r = runs[x]
            cx = s[f"cls_{x}"]
            cards += scenario_card(
                SCN_NAME[x], SCN_DESC[x], x == sc,
                [("EVs on UP roads, 2025", f"{evs_x / 1e5:,.1f} lakh"),
                 ("Public charging demand, 2030", f"{s[f'demand2030_{x}'].sum() / 1e3:,.0f}k kWh/day"),
                 ("Market / Mandate / Covered", f"{(cx == 'Market').sum()} / {(cx == 'Mandate').sum()} / {(cx == 'Covered').sum()}"),
                 ("Mandate sites profitable", by_2032(x))],
                [(f"Sites funded with ₹{budget} cr", f"{r['ours_sites']}"),
                 ("Budget used", f"₹{r['ours_spent_cr']:.1f} cr"),
                 ("Extra charging", f"{r['ours_extra_kwh']:,.0f} kWh/day"),
                 ("New access", f"{r['ours_new_access']:,.0f} EV owners"),
                 ("Ratio plan spent on Market or Covered", f"₹{round(r['wasted_per_100'])} of ₹100")],
                cost[x])
        st.markdown(f"<div class='bento'>{cards}</div>", unsafe_allow_html=True)

        # outcome vs budget (cached on disk after the first run)
        budgets = (5, 10, 20, 35, 50, 75, 100)
        prog = st.progress(0, text="Running the optimiser across budgets")
        curves = {}
        for i, x in enumerate(SCN):
            curves[x] = pd.DataFrame(budget_curve(x, w_energy, w_equity, reserve, budgets))
            prog.progress((i + 1) / 3, text=f"Running the optimiser across budgets · {SCN_NAME[x].lower()} done")
        prog.empty()

        def line_chart(col, ytitle):
            fig = go.Figure()
            for x in SCN:
                c = curves[x]
                fig.add_scatter(x=c.budget, y=c[col], mode="lines+markers", name=SCN_NAME[x],
                                line=dict(color=SCN_LINE[x], width=2.5, dash={"low": "dot", "base": "dash", "high": "solid"}[x]),
                                marker=dict(size=6), hovertemplate=f"{SCN_NAME[x]}<br>₹%{{x}} cr → %{{y:,.0f}}<extra></extra>")
            fig.add_vline(x=budget, line_color="#d7f25c", line_width=8, layer="below")
            fig.update_layout(**PLOTLY_LAYOUT, height=320, margin=dict(l=10, r=20, t=10, b=10),
                              xaxis=dict(title="Budget, ₹ crore", gridcolor="#f0f1f3", zeroline=False),
                              yaxis=dict(title=ytitle, gridcolor="#f0f1f3", zeroline=False),
                              legend=dict(orientation="h", y=1.14, x=0), hoverlabel=dict(bgcolor="white"))
            return fig

        st.markdown(section("Outcome for every budget", "The lime band marks your budget. Lines flatten once every Mandate site is funded."),
                    unsafe_allow_html=True)
        g1, g2 = st.columns(2, gap="medium")
        with g1, st.container(key="chart1"):
            st.markdown("<div class='chart-h'><b>Extra charging</b><span>kWh per day that would not exist without the plan</span></div>",
                        unsafe_allow_html=True)
            st.plotly_chart(line_chart("kwh", "kWh per day"), width="stretch", config={"displayModeBar": False})
        with g2, st.container(key="chart2"):
            st.markdown("<div class='chart-h'><b>New access</b><span>EV owners gaining a first nearby public charger</span></div>",
                        unsafe_allow_html=True)
            st.plotly_chart(line_chart("access", "EV owners"), width="stretch", config={"displayModeBar": False})

        # expense over time: when support can stop
        st.markdown(section("How long support is needed", "Mandate sites by the year they become profitable without support"),
                    unsafe_allow_html=True)
        years = list(range(2027, 2033))
        fig = go.Figure()
        for x in SCN:
            t = s.loc[s[f"cls_{x}"] == "Mandate", f"tip_{x}"]
            counts = [int((t == y).sum()) for y in years] + [int(t.isna().sum())]
            fig.add_bar(x=[str(y) for y in years] + ["After 2032"], y=counts, name=SCN_NAME[x], marker_color=SCN_LINE[x],
                        hovertemplate=f"{SCN_NAME[x]}: %{{y}} sites<extra></extra>")
        fig.update_layout(**PLOTLY_LAYOUT, barmode="group", height=320, bargap=0.25, margin=dict(l=10, r=20, t=10, b=10),
                          xaxis=dict(type="category"), yaxis=dict(title="Mandate sites", gridcolor="#f0f1f3"),
                          legend=dict(orientation="h", y=1.14, x=0))
        with st.container(key="chart3"):
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

        # side-by-side table
        st.markdown(section("All numbers side by side", f"At ₹{budget} crore. The shaded column is the selected scenario."),
                    unsafe_allow_html=True)
        metrics = [
            ("Mandate sites", lambda x: f"{(s[f'cls_{x}'] == 'Mandate').sum()}"),
            ("Market sites", lambda x: f"{(s[f'cls_{x}'] == 'Market').sum()}"),
            ("Cost to fund every Mandate site", lambda x: f"₹{cost[x]:,.1f} cr"),
            ("Sites funded with the budget", lambda x: f"{runs[x]['ours_sites']}"),
            ("Budget used", lambda x: f"₹{runs[x]['ours_spent_cr']:.1f} cr"),
            ("Extra charging, kWh/day", lambda x: f"{runs[x]['ours_extra_kwh']:,.0f}"),
            ("New access, EV owners", lambda x: f"{runs[x]['ours_new_access']:,.0f}"),
            ("Towns the ratio plan misses", lambda x: f"{runs[x]['new_towns']}"),
            ("Ratio plan spent where market builds", lambda x: f"₹{round(runs[x]['wasted_per_100'])} of ₹100"),
        ]
        head = "".join(f"<th class='{'cur' if x == sc else ''}'>{SCN_NAME[x]}</th>" for x in SCN)
        rows = "".join("<tr><td>" + k + "</td>" + "".join(f"<td class='{'cur' if x == sc else ''}'>{f(x)}</td>" for x in SCN) + "</tr>"
                       for k, f in metrics)
        st.markdown(f"<div class='tile'><table class='mtab'><thead><tr><th></th>{head}</tr></thead><tbody>{rows}</tbody></table></div>",
                    unsafe_allow_html=True)

    # ------------------------------------------------------------------ site file
    elif page == "Site file":
        st.markdown(page_head("A one-page brief for every site, ready to print.", []), unsafe_allow_html=True)
        SHOW = {"All sites": None, "Needs money": "Mandate", "Profitable": "Market", "Served": "Covered"}
        ORDER = {"Cheapest first": (f"vgf_{sc}", True), "Busiest first": (f"demand_{sc}", False),
                 "Soonest profit": ("tipping_year", True), "Name A–Z": ("name", True)}
        a, b = st.columns([1, 2.3], gap="large")
        with a:
            with st.container(key="finder"):
                q = st.text_input("Search", placeholder="Search a town, district or site ID", key="sf_q",
                                  label_visibility="collapsed", icon=":material/search:")
                f1, f2 = st.columns(2, gap="small")
                f_show = f1.selectbox("Show", list(SHOW), key="sf_show",
                                      help="Needs money: loses money without support (Mandate). Profitable: a private "
                                           "operator would build it (Market). Served: chargers already nearby (Covered).")
                sort = f2.selectbox("Order", list(ORDER), key="sf_sort",
                                    help="Cheapest: least public money needed. Busiest: most charging demand. "
                                         "Soonest profit: the year a site pays for itself without support.")
                only_plan = st.toggle(f"Only sites in the ₹{budget} crore plan", key="sf_plan")

                lst = s.copy()
                lst["in_plan"] = lst.site_id.isin(ours)
                if q.strip():
                    ql = q.strip().lower()
                    lst = lst[lst["name"].astype(str).str.lower().str.contains(ql, regex=False)
                              | lst.district.astype(str).str.lower().str.contains(ql, regex=False)
                              | lst.site_id.str.lower().str.contains(ql, regex=False)]
                if SHOW[f_show]:
                    lst = lst[lst[f"cls_{sc}"] == SHOW[f_show]]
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
                    # stable key, no changing index: otherwise Streamlit sees a new widget after each pick and drops clicks
                    if st.session_state.get("sf_radio") not in ids:
                        st.session_state.sf_radio = ids[0]
                    info = lst.set_index("site_id")
                    with st.container(height=330, key="sitelist", border=False):
                        pick = st.radio("Sites", ids, key="sf_radio", label_visibility="collapsed",
                                        format_func=lambda i: f"{names[i]}",
                                        captions=[site_row_caption(i, info.loc[i, "district"], info.loc[i, f"cls_{sc}"],
                                                                   info.loc[i, f"vgf_{sc}"], info.loc[i, "in_plan"]) for i in ids])

            if pick is not None:
                r0 = s.set_index("site_id").loc[pick]
                with st.container(key="sitemap"):
                    st.markdown(f"<div class='loc-h'><b>Location</b><span>{r0.lat:.4f}, {r0.lon:.4f}</span></div>",
                                unsafe_allow_html=True)
                    st.iframe(mini_map(pick, sc), height=250)
                    st.markdown(f"<div class='loc-f'><span><i style='background:{COL.get(r0[f'cls_{sc}'], '#999')};box-shadow:0 0 0 2px {INK}'></i>This site</span>"
                                f"<span><i style='background:{INK}'></i>Existing charger</span>"
                                f"<span><i style='background:#b4b8bf'></i>Other sites</span></div>", unsafe_allow_html=True)

        with b:
            if pick is None:
                st.markdown(state("Pick a site", "Search or filter on the left to choose a site."), unsafe_allow_html=True)
            else:
                r = s.set_index("site_id").loc[pick].copy()
                r["site_id"] = pick
                c = r[f"cls_{sc}"]
                page_html = site_file_html(r, sc, "VAHAN" if not proxy else "proxy (VAHAN pending)")
                h1, h2 = st.columns([3, 1], vertical_alignment="center")
                with h1:
                    st.markdown(
                        f"<div class='site-sum'><div><div class='meta'>{pick} · {r.district} district</div><h2>{r['name']}</h2></div>"
                        f"<span class='tag' style='background:{COL.get(c, '#999')}'>{c}</span>"
                        f"{'<span class=tag style=background:#141414>In the plan</span>' if pick in ours else ''}</div>",
                        unsafe_allow_html=True)
                with h2, st.container(horizontal_alignment="right"):
                    st.download_button("Download", page_html, f"site_file_{pick}.html", mime="text/html", type="primary",
                                       icon=":material/download:", help="Open the file, then Print → Save as PDF")
                with st.container(key="sitewrap"):
                    st.iframe(page_html, height=900)

    # ------------------------------------------------------------------ method
    else:
        st.markdown(page_head("How the numbers are made, and how sure we are.", []), unsafe_allow_html=True)
        st.markdown(steps_html([
            ("Charger map", "OpenStreetMap, Open Charge Map and team lists, cleaned, duplicates merged, each given a trust score."),
            ("Demand", "EV stock by district and segment turned into kWh per day of public charging, grown to 2030 in 3 scenarios."),
            ("Gaps", "441 candidate sites: towns, cities and a point every 25 km on expressways. Demand against trusted supply."),
            ("Market or Mandate", "10-year operator NPV. Profitable means Market (enable). Loss-making means Mandate (fund)."),
            ("Budget", "An integer programme picks Mandate sites for the most access and energy within the budget."),
        ]), unsafe_allow_html=True)

        l, rgt = st.columns(2, gap="medium")
        with l:
            st.markdown(section("Cleaning the charger data", f"Sources: {', '.join(f'{k} {v:,}' for k, v in funnel['raw_by_source'].items())}"),
                        unsafe_allow_html=True)
            st.markdown(strip([
                ("Raw records", f"{funnel['raw_total']:,}", "all sources"),
                ("Inside UP", f"{funnel['valid_in_state']:,}", "valid location"),
                ("Unique", f"{funnel['unique_stations']:,}", f"{funnel['duplicates_removed']} duplicates merged"),
                ("Trusted", f"{funnel['high_trust'] + funnel['medium_trust']:,}", "medium or high"),
            ]), unsafe_allow_html=True)
        with rgt:
            st.markdown(section("Field check", "Does the trust score match reality?"), unsafe_allow_html=True)
            if fieldcheck.get("status") == "measured":
                fb = pd.DataFrame(fieldcheck["bands"]).T
                fig2 = go.Figure(go.Bar(x=fb.index, y=fb.working_pct, text=[f"{v:.0f}% (n={int(n)})" for v, n in zip(fb.working_pct, fb.n)],
                                        marker_color=[COL.get(i, INK) for i in fb.index]))
                fig2.update_layout(**PLOTLY_LAYOUT, height=200, yaxis_title="% found working", margin=dict(l=10, r=10, t=10, b=10))
                st.plotly_chart(fig2, width="stretch", config={"displayModeBar": False})
            else:
                st.markdown(side("In progress", "<p>The team is calling every station in <code>fieldcheck_sample.csv</code>: each mapped "
                                                "charger plus fuel stations in the big cities, to test the official 49% working rate. "
                                                "Results appear here after the next rebuild.</p>"), unsafe_allow_html=True)

        sv = pd.DataFrame(sens["runs"])
        piv = sv.pivot_table(index="label", columns="side", values="subsidy_cr")
        piv["swing"] = (piv["high"] - piv["low"]).abs()
        piv = piv.sort_values("swing")
        base_sub = sens["base"]["subsidy_cr"]
        st.markdown(section("Sensitivity", f"The headline holds at ₹{sens['X_min']:.0f}–{sens['X_max']:.0f} of every ₹100 in all "
                                           f"{len(sv)} runs. Biggest driver: {piv.index[-1].lower()}."), unsafe_allow_html=True)
        fig3 = go.Figure()
        fig3.add_bar(y=piv.index, x=piv["low"] - base_sub, base=base_sub, orientation="h", name="Assumption at low value",
                     marker_color=COL["Market"], marker_line_width=0)
        fig3.add_bar(y=piv.index, x=piv["high"] - base_sub, base=base_sub, orientation="h", name="Assumption at high value",
                     marker_color=COL["Mandate"], marker_line_width=0)
        fig3.add_vline(x=base_sub, line_dash="dot", line_color="#6b7079")
        fig3.update_layout(**PLOTLY_LAYOUT, barmode="overlay", height=400, bargap=0.35,
                           xaxis=dict(title="Total subsidy for all Mandate sites, ₹ crore", gridcolor="#eceef0", zeroline=False),
                           margin=dict(l=10, r=20, t=20, b=10), legend=dict(orientation="h", y=-0.2))
        with st.container(key="sens"):
            st.plotly_chart(fig3, width="stretch", config={"displayModeBar": False})

        st.markdown(section("Sources and assumptions"), unsafe_allow_html=True)
        with st.expander("Where every layer comes from"):
            esc = _html.escape
            st.markdown(dtable([("Layer", "t", 1), ("Source", "w", 1), ("Date", "r", 2), ("Licence", "t", 3), ("Type", "t", 2)],
                               [[f"<b>{esc(str(x['layer']))}</b>", esc(str(x['source'])), esc(str(x['date'])), esc(str(x['licence'])),
                                 esc(str(x['type']))] for x in prov], 600), unsafe_allow_html=True)
        with st.expander("All assumptions, low / base / high, with sources"):
            esc = _html.escape
            num = lambda v: "–" if pd.isna(v) else (f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.4g}")  # noqa: E731
            asm = pd.read_csv(CONFIG / "assumptions.csv")
            st.markdown(dtable([("Assumption", "t", 1), ("Low", "r", 1), ("Base", "r", 1), ("High", "r", 1), ("Type", "t", 3),
                                ("Source", "w", 2), ("Note", "w", 3)],
                               [[f"<b>{esc(str(r.key))}</b><small>{esc(str(r.unit))}</small>", num(r.low), num(r.base), num(r.high),
                                 esc(str(r.type)), esc(str(r.source)) if pd.notna(r.source) else "<small>Source needed</small>",
                                 esc(str(r.note)) if pd.notna(r.note) else ""] for r in asm.itertuples()], 620,
                               f"{len(asm)} assumptions. Every number in the model traces back to a row here."), unsafe_allow_html=True)
        st.caption("Code developed with AI assistance (Claude); data, assumptions, validation and design decisions by Team AIPANDA.")

skel_slot.empty()
st.markdown(footer(funnel.get("built", "–"), "District EVs estimated (VAHAN pending)" if proxy else "VAHAN district data",
                   funnel["unique_stations"], int(dd.chargers_official.sum())), unsafe_allow_html=True)
