"""EV Infra Map India - Market vs Mandate (Team AIPANDA).  Run:  streamlit run app/streamlit_app.py"""
import json
import sys
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "app"))
from common import PROC, CONFIG  # noqa: E402
import p5_optimise as opt  # noqa: E402
from sitefile import site_file_html  # noqa: E402
from ui import (CSS, COL, INK, PLOTLY_LAYOUT, brand, page_head, section, strip, compare_tile, split_tile,  # noqa: E402
                certainty_tile, reality_tile, first_sites_tile, steps_html, side, legend_rows)

st.set_page_config(page_title="EV Infra Map · Market vs Mandate", page_icon="⚡", layout="wide",
                   initial_sidebar_state="collapsed")
st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ data
@st.cache_data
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


@st.cache_data
def run_compare(budget_cr, sc, w_energy, w_equity, exclude, force, reserve):
    s = pd.read_csv(PROC / "sites.csv")
    return opt.compare(s, budget_cr * 1e7, sc, w_energy, list(exclude), list(force), w_equity, reserve)


s, ch, districts, dd, funnel, headline, prov, fieldcheck, meta, lb, sens = load()
proxy = meta["stock_source"] != "VAHAN"
names = s.set_index("site_id")["name"].to_dict()
label = lambda i: f"{names[i]} · {i}"  # noqa: E731
DATA_NOTE = ("State EV totals are VAHAN-based. The split across districts is estimated from population until "
             "district-level VAHAN data is added. Charger counts are official (Ministry of Power).")

# ------------------------------------------------------------------ top bar
PAGES = ["Overview", "Map", "Budget planner", "Site file", "Method"]
if "page" not in st.session_state:
    st.session_state.page = "Overview"
c_brand, c_nav, c_right = st.columns([1.1, 3, 1.1], vertical_alignment="center")
with c_brand:
    st.markdown(brand(), unsafe_allow_html=True)
with c_nav:
    picked = st.segmented_control("Navigation", PAGES, default=st.session_state.page, key="nav",
                                  label_visibility="collapsed")
    page = picked or st.session_state.page
    st.session_state.page = page
with c_right, st.container(horizontal_alignment="right"):
    with st.popover("Data status", width="content"):
        st.markdown(f"**{'District EVs estimated' if proxy else 'VAHAN district data loaded'}**")
        st.write(DATA_NOTE if proxy else "EV stock by district and segment comes from VAHAN.")
        st.write(f"Mapped charger points: {funnel['unique_stations']} of {int(dd.chargers_official.sum()):,} official.")
        st.caption(f"Pipeline built {funnel.get('built', '')}. Costs and tariffs are sourced assumptions, see Method.")

# ------------------------------------------------------------------ toolbar (planning inputs)
with st.container(key="toolbar"):
    t1, t2, t3, t4 = st.columns([2.6, 1.6, 1.1, 1.1], gap="medium", vertical_alignment="bottom")
    with t1:
        budget = st.slider("Public budget, ₹ crore", 5, 100, int(headline["budget_cr"]), step=5)
    with t2:
        sc = st.segmented_control("EV growth scenario", ["low", "base", "high"], default="base", key="scn",
                                  format_func=str.title) or "base"
    with t3:
        with st.popover("Priorities", width="stretch"):
            w_energy = st.slider("New access ⟷ energy served", 0.0, 1.0, 0.5, 0.1,
                                 help="0 = maximise EV owners who get their first nearby charger; 1 = maximise kWh delivered")
            w_equity = st.slider("Weight for Aspirational Districts", 0.0, 1.0, 0.0, 0.25)
            reserve = st.slider("Share reserved for expressways (%)", 0, 60, 25, 5,
                                help="Policy choice: chargers at regular spacing on highways (MoP guidelines)") / 100
    with t4:
        n_ovr = len(st.session_state.get("ex", [])) + len(st.session_state.get("fo", []))
        with st.popover(f"Override{f' · {n_ovr}' if n_ovr else ''}", width="stretch"):
            exclude = st.multiselect("Remove sites", list(s.site_id), format_func=label, key="ex",
                                     placeholder="No land or no grid")
            force = st.multiselect("Lock in sites", list(s[s[f"cls_{sc}"] == "Mandate"].site_id), format_func=label,
                                   key="fo", placeholder="Already committed")

res = run_compare(budget, sc, w_energy, w_equity, tuple(exclude), tuple(force), reserve)
default = run_compare(budget, sc, w_energy, w_equity, (), (), reserve)
ours, naive = set(res["ours"]), set(res["naive"])
cls = s[f"cls_{sc}"]
n_market, n_mandate, n_covered = int((cls == "Market").sum()), int((cls == "Mandate").sum()), int((cls == "Covered").sum())
p = s[s.site_id.isin(ours)].copy()
p["support_lakh"] = p[f"vgf_{sc}"] / 1e5
p["ceiling_lakh"] = p.vgf_ceiling / 1e5
p = p.sort_values("support_lakh")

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
                + compare_tile(res, budget, sc)
                + split_tile(n_market, n_mandate, n_covered, s.loc[cls == "Mandate", f"vgf_{sc}"].sum() / 1e7)
                + certainty_tile(int((grp == 3).sum()), int((grp == 2).sum()), int((grp == 1).sum()))
                + reality_tile(lb)
                + first_sites_tile(first, budget)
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
    with l2:
        online_tiles = st.toggle("Basemap", value=True, help="Needs internet")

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
        return folium.Popup(
            f"<div style='font-family:Manrope,Segoe UI,sans-serif;min-width:230px;color:#141414'>"
            f"<div style='font-size:11px;color:#6b7079'>{r.site_id} · {r.district} · {r.area}</div>"
            f"<div style='font-size:16px;font-weight:700;margin:3px 0 8px'>{r['name']}</div>"
            f"<span style='background:{COL.get(c, '#999')};color:#fff;border-radius:99px;padding:3px 10px;font-size:11px;font-weight:700'>{c}</span>"
            f"<table style='margin-top:10px;font-size:12px;width:100%'>"
            + row("Demand 2026", f"{r[f'demand_{sc}']:,.0f} kWh/day") + row("Operator NPV", f"₹{r[f'npv_{sc}'] / 1e5:,.1f} lakh")
            + row("Support needed", f"₹{r[f'vgf_{sc}'] / 1e5:,.1f} lakh") + row("Auction ceiling", f"₹{r.vgf_ceiling / 1e5:,.1f} lakh")
            + row("Profitable from", tip) + row("Confidence", r.confidence) + "</table></div>", max_width=320)

    if mode == "Chargers by trust":
        for _, r in ch.iterrows():
            folium.CircleMarker([r.lat, r.lon], radius=6, color="white", weight=1.5, fill=True, fill_color=COL[r.trust_band],
                                fill_opacity=0.95, tooltip=f"{r['name']} · trust {r.trust} ({r.trust_band}) · {r.sources}").add_to(m)
        items = [(f"{b.title()} trust", COL[b], int((ch.trust_band == b).sum())) for b in ("high", "medium", "low")]
    else:
        shown = []
        for _, r in s.sort_values(f"demand_{sc}").iterrows():
            if mode == "Market vs Mandate":
                key, show = r[f"cls_{sc}"], True
            elif mode == "No-regret groups":
                key = r.group if isinstance(r.group, str) else ""
                show = key != ""
            else:
                show = r.site_id in ours or r.site_id in naive
                key = "ours" if r.site_id in ours else "naive"
            if not show:
                continue
            shown.append(key)
            folium.CircleMarker([r.lat, r.lon], radius=4 + min(r[f"demand_{sc}"] / 1500, 10), color="white", weight=1, fill=True,
                                fill_color=COL.get(key, "#999"), fill_opacity=0.9,
                                tooltip=f"{r['name']} · {r[f'cls_{sc}']}", popup=popup(r)).add_to(m)
        for _, r in ch.iterrows():
            folium.CircleMarker([r.lat, r.lon], radius=2.5, color=INK, fill=True, fill_opacity=1,
                                tooltip=f"Existing charger: {r['name']}").add_to(m)
        keys = {"Market vs Mandate": ["Market", "Mandate", "Covered"],
                "No-regret groups": ["Build now", "Depends on assumptions", "Wait and watch"],
                "Our plan vs ratio plan": ["ours", "naive"]}[mode]
        nm = {"ours": "Market vs Mandate plan", "naive": "Ratio plan"}
        items = [(nm.get(k, k), COL[k], shown.count(k)) for k in keys] + [("Existing charger", INK, len(ch))]

    mcol, scol = st.columns([3.3, 1], gap="medium")
    with mcol, st.container(key="mapwrap"):
        st_folium(m, height=660, width="stretch", returned_objects=[])
    with scol:
        st.markdown(side("On the map", legend_rows(items)), unsafe_allow_html=True)
        st.markdown(side("Reading it", "<p>Circle size is public charging demand. Darker districts have more EVs per listed "
                                       "charger. Select a site to see its numbers.</p>"), unsafe_allow_html=True)
        top = s[s.site_id.isin(ours)].nlargest(5, f"served_{sc}")
        st.markdown(side("Busiest funded sites", "".join(
            f"<div class='srow'><div>{r['name']}<small>{r.district}</small></div><b>{r[f'served_{sc}']:,.0f}<small>kWh/day</small></b></div>"
            for _, r in top.iterrows())), unsafe_allow_html=True)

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
    with h2, st.container(horizontal_alignment="right"):
        st.download_button("Download CSV", table.to_csv(index=False), f"plan_{budget}cr_{sc}.csv", type="primary", width="content")
    st.dataframe(
        table, width="stretch", hide_index=True, height=460,
        column_config={
            "Name": st.column_config.TextColumn(width="medium"),
            "Group": st.column_config.TextColumn(width="medium"),
            "Support, ₹ lakh": st.column_config.ProgressColumn(format="₹%.1f", min_value=0,
                                                               max_value=float(max(table["Support, ₹ lakh"].max(), 1))),
            "Auction ceiling, ₹ lakh": st.column_config.NumberColumn(format="₹%.1f"),
            "Profitable from": st.column_config.NumberColumn(format="%d"),
            "kWh/day": st.column_config.NumberColumn(format="%.0f"),
            "New access": st.column_config.NumberColumn(format="%.0f"),
        })
    st.markdown(section("Market sites", f"{n_market} sites the private sector can build without subsidy"), unsafe_allow_html=True)
    with st.expander("Show Market sites, most profitable first"):
        mk = s[cls == "Market"].sort_values(f"npv_{sc}", ascending=False)
        st.dataframe(mk[["site_id", "name", "district", "area", f"demand_{sc}", f"npv_{sc}", "hubs_needed"]]
                     .rename(columns={"site_id": "Site", "name": "Name", "district": "District", "area": "Area",
                                      f"demand_{sc}": "Demand, kWh/day", f"npv_{sc}": "Operator NPV, ₹", "hubs_needed": "Hubs needed"}),
                     width="stretch", hide_index=True,
                     column_config={"Demand, kWh/day": st.column_config.NumberColumn(format="%.0f"),
                                    "Operator NPV, ₹": st.column_config.NumberColumn(format="₹%.0f")})

# ------------------------------------------------------------------ site file
elif page == "Site file":
    st.markdown(page_head("A one-page brief for every site, ready to print.", []), unsafe_allow_html=True)
    order = list(p.site_id) + [i for i in s.site_id if i not in ours]
    a, b = st.columns([1, 2.3], gap="large")
    with a:
        pick = st.selectbox("Site", order, format_func=label, help="Sites in the current plan are listed first")
        r = s.set_index("site_id").loc[pick].copy()
        r["site_id"] = pick
        c = r[f"cls_{sc}"]
        tip = "Now" if c == "Market" else ("–" if pd.isna(r.tipping_year) else f"{int(r.tipping_year)}")
        st.markdown(
            f"<div class='tile site'><div class='meta'>{pick} · {r.district} district</div><h2>{r['name']}</h2>"
            f"<span class='tag' style='background:{COL.get(c, '#999')}'>{c}</span>"
            f"{'<span class=tag style=background:#141414>In the plan</span>' if pick in ours else ''}"
            f"<div class='grid2'>"
            f"<div><small>Demand 2026</small><b>{r[f'demand_{sc}']:,.0f} kWh/day</b></div>"
            f"<div><small>Support needed</small><b>₹{r[f'vgf_{sc}'] / 1e5:,.1f} lakh</b></div>"
            f"<div><small>Profitable from</small><b>{tip}</b></div>"
            f"<div><small>Confidence</small><b>{r.confidence}</b></div>"
            f"</div></div>", unsafe_allow_html=True)
        page_html = site_file_html(r, sc, "VAHAN" if not proxy else "proxy (VAHAN pending)")
        st.write("")
        st.download_button("Download site file", page_html, f"site_file_{pick}.html", mime="text/html", type="primary",
                           width="stretch", help="Open the file, then Print → Save as PDF")
    with b:
        st.iframe(page_html, height=940)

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
        st.dataframe(pd.DataFrame(prov), width="stretch", hide_index=True)
    with st.expander("All assumptions, low / base / high, with sources"):
        st.dataframe(pd.read_csv(CONFIG / "assumptions.csv"), width="stretch", hide_index=True, height=360)
    st.caption("Code developed with AI assistance (Claude); data, assumptions, validation and design decisions by Team AIPANDA.")
