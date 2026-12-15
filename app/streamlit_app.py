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
from ui import (CSS, COL, PLOTLY_LAYOUT, header, banner, kpi_row, hero, section, compare_table,  # noqa: E402
                group_cards, legend, steps_html, chip)

st.set_page_config(page_title="EV Infra Map · Market vs Mandate", page_icon="⚡", layout="wide",
                   initial_sidebar_state="expanded")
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

# ------------------------------------------------------------------ sidebar (control panel)
with st.sidebar:
    st.markdown("<div class='sb-brand'><span class='logo'>⚡</span><div><b>EV Infra Map</b>"
                "<small>Planning console · Uttar Pradesh</small></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='sb-h'>Budget & scenario</div>", unsafe_allow_html=True)
    budget = st.slider("Public budget (₹ crore)", 5, 100, int(headline["budget_cr"]), step=5)
    sc = st.segmented_control("Demand scenario", ["low", "base", "high"], default="base",
                              format_func=str.title) or "base"
    st.markdown("<div class='sb-h'>Policy priorities</div>", unsafe_allow_html=True)
    w_energy = st.slider("New access ⟷ energy served", 0.0, 1.0, 0.5, 0.1,
                         help="0 = maximise EV owners who get their first nearby charger; 1 = maximise kWh delivered")
    w_equity = st.slider("Weight for Aspirational Districts", 0.0, 1.0, 0.0, 0.25)
    reserve = st.slider("Reserved for expressways (%)", 0, 60, 25, 5,
                        help="Policy choice: chargers at regular spacing on highways (MoP guidelines)") / 100
    st.markdown("<div class='sb-h'>Officer override</div>", unsafe_allow_html=True)
    names = s.set_index("site_id")["name"].to_dict()
    label = lambda i: f"{names[i]} · {i}"  # noqa: E731
    exclude = st.multiselect("Remove sites", list(s.site_id), format_func=label, placeholder="No land / no grid…")
    force = st.multiselect("Lock in sites", list(s[s[f"cls_{sc}"] == "Mandate"].site_id), format_func=label,
                           placeholder="Already committed…")
    st.markdown("<div class='sb-h'>Display</div>", unsafe_allow_html=True)
    online_tiles = st.toggle("Background map (needs internet)", value=True)
    st.markdown("<div class='sb-foot'>Team AIPANDA · IIT Bombay</div>", unsafe_allow_html=True)

res = run_compare(budget, sc, w_energy, w_equity, tuple(exclude), tuple(force), reserve)
default = run_compare(budget, sc, w_energy, w_equity, (), (), reserve)
ours, naive = set(res["ours"]), set(res["naive"])
cls = s[f"cls_{sc}"]
n_market, n_mandate, n_covered = int((cls == "Market").sum()), int((cls == "Mandate").sum()), int((cls == "Covered").sum())

# ------------------------------------------------------------------ header
st.markdown(header(budget, sc, proxy), unsafe_allow_html=True)
if proxy:
    st.markdown(banner(
        "<b>Data status.</b> State EV totals come from VAHAN-based reports; the district split is <b>estimated</b> from "
        "population and density until district-level VAHAN data is added. Charger counts are official (Ministry of Power, "
        "75 districts). Costs and tariffs are sourced assumptions — see <i>Data &amp; methods</i>."), unsafe_allow_html=True)

tab_over, tab_map, tab_plan, tab_file, tab_data = st.tabs(["Overview", "Map", "Budget planner", "Site file", "Data & methods"])

# ------------------------------------------------------------------ overview
with tab_over:
    st.markdown(hero(round(res["wasted_per_100"]), budget, res, sc), unsafe_allow_html=True)

    evs = dd[f"stock_2w_{sc}"].sum() + dd[f"stock_3w_{sc}"].sum() + dd[f"stock_4w_{sc}"].sum()
    st.markdown(kpi_row([
        ("EVs on UP roads", f"{evs/1e5:,.1f} lakh", "VAHAN total · district split estimated" if proxy else "VAHAN by district", None),
        ("Public chargers (official)", f"{int(dd.chargers_official.sum()):,}", f"{funnel['unique_stations']} mapped to exact points", None),
        ("Candidate sites assessed", f"{len(s):,}", f"{(s.kind == 'corridor').sum()} on expressways", None),
        ("Market — no subsidy needed", f"{n_market}", "private operators profit", COL["Market"]),
        ("Mandate — need support", f"{n_mandate}", f"₹{s.loc[cls == 'Mandate', f'vgf_{sc}'].sum()/1e7:,.1f} cr to fund all", COL["Mandate"]),
    ]), unsafe_allow_html=True)

    left, right = st.columns([1.15, 1], gap="large")
    with left:
        st.markdown(section("Same budget, two plans", f"₹{budget} crore · {sc} scenario"), unsafe_allow_html=True)
        st.markdown(compare_table(res), unsafe_allow_html=True)
    with right:
        st.markdown(section("Who should build where", "Every candidate site, by 10-year operator profit"), unsafe_allow_html=True)
        fig = go.Figure()
        for k, v in (("Market", n_market), ("Mandate", n_mandate), ("Covered", n_covered)):
            fig.add_bar(y=[""], x=[v], name=k, orientation="h", marker_color=COL[k], text=[f"<b>{v}</b>  {k}" if v > 80 else f"<b>{v}</b>"],
                        textposition="inside", insidetextanchor="middle", textangle=0, textfont=dict(color="white", size=13),
                        hovertemplate=f"{k}: %{{x}} sites<extra></extra>")
        fig.update_layout(**PLOTLY_LAYOUT, barmode="stack", height=96, showlegend=False,
                          xaxis=dict(visible=False), yaxis=dict(visible=False), margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.markdown(legend([("Market", "operator profits — enable with permits"), ("Mandate", "needed but unprofitable — fund"),
                            ("Covered", "already served")]), unsafe_allow_html=True)

        grp = s.scenario_count
        st.markdown(section("How certain is each site?", "Recommended across low / base / high demand"), unsafe_allow_html=True)
        st.markdown(group_cards(int((grp == 3).sum()), int((grp == 2).sum()), int((grp == 1).sum())), unsafe_allow_html=True)

    st.markdown(section("Reality check", "What happened to past public charging in UP"), unsafe_allow_html=True)
    st.markdown(kpi_row([
        ("FAME-II chargers actually working", f"{100*lb['fame2_up_operational']/lb['fame2_up_approved']:.0f}%",
         f"{lb['fame2_up_operational']} of {lb['fame2_up_approved']} approved", COL["naive"]),
        ("Today's chargers where market already serves", f"{100*lb['share_in_market_or_covered']:.0f}%",
         "Market or Covered sites", COL["Mandate"]),
        ("Mandate sites with no working charger", f"{lb['mandate_sites_without_working_charger']} / {lb['mandate_sites']}",
         "where public money is really needed", COL["ours"]),
    ]), unsafe_allow_html=True)
    st.caption(f"Sources: {lb['fame2_source']}; MoP district counts via MHI USQ 2319 (01.08.2025). "
               "MHI states no utilisation assessment of installed chargers has been done. " + headline["definition"])

# ------------------------------------------------------------------ map
with tab_map:
    mode = st.segmented_control("Layer", ["Market vs Mandate", "No-regret groups", "Our plan vs ratio plan", "Chargers by trust"],
                                default="Market vs Mandate") or "Market vs Mandate"
    mcol, side = st.columns([3.2, 1], gap="medium")
    m = folium.Map(location=[26.9, 80.6], zoom_start=7, tiles=None, control_scale=True, prefer_canvas=True)
    if online_tiles:
        folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
                         attr="Tiles © Esri — Esri, HERE, Garmin, © OpenStreetMap contributors", name="Light", max_zoom=16).add_to(m)
    vmax = districts.evs_per_charger.quantile(0.95)
    folium.GeoJson(
        districts[["district", "evs_base", "chargers_all", "evs_per_charger", "geometry"]].to_json(),
        name="Districts",
        style_function=lambda f: {"fillColor": "#0b1f3a", "color": "#94a3b8", "weight": 0.7,
                                  "fillOpacity": 0.03 + 0.22 * min(f["properties"]["evs_per_charger"] / vmax, 1)},
        highlight_function=lambda f: {"weight": 2, "color": "#0f9d74"},
        tooltip=folium.GeoJsonTooltip(["district", "evs_base", "chargers_all", "evs_per_charger"],
                                      aliases=["District", "EVs", "Chargers listed", "EVs per charger"], localize=True),
    ).add_to(m)

    def popup(r):
        tip = f"{int(r.tipping_year)}" if pd.notna(r.tipping_year) else "—"
        c = r[f"cls_{sc}"]
        return folium.Popup(
            f"<div style='font-family:Inter,Segoe UI,sans-serif;min-width:240px'>"
            f"<div style='font-size:11px;color:#64748b'>{r.site_id} · {r.district} · {r.area}</div>"
            f"<div style='font-size:15px;font-weight:700;margin:2px 0 6px'>{r['name']}</div>"
            f"<span style='background:{COL.get(c, '#999')};color:#fff;border-radius:99px;padding:2px 9px;font-size:11px;font-weight:600'>{c}</span>"
            f"<table style='margin-top:8px;font-size:12px;width:100%'>"
            f"<tr><td style='color:#64748b'>Demand 2026</td><td align=right><b>{r[f'demand_{sc}']:,.0f}</b> kWh/day</td></tr>"
            f"<tr><td style='color:#64748b'>Operator NPV</td><td align=right><b>₹{r[f'npv_{sc}']/1e5:,.1f}</b> lakh</td></tr>"
            f"<tr><td style='color:#64748b'>Support (VGF)</td><td align=right><b>₹{r[f'vgf_{sc}']/1e5:,.1f}</b> lakh</td></tr>"
            f"<tr><td style='color:#64748b'>Auction ceiling</td><td align=right>₹{r.vgf_ceiling/1e5:,.1f} lakh</td></tr>"
            f"<tr><td style='color:#64748b'>Profitable from</td><td align=right>{tip}</td></tr>"
            f"<tr><td style='color:#64748b'>Confidence</td><td align=right>{r.confidence}</td></tr></table></div>",
            max_width=320)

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
            rad = 4 + min(r[f"demand_{sc}"] / 1500, 10)
            folium.CircleMarker([r.lat, r.lon], radius=rad, color="white", weight=1, fill=True, fill_color=COL.get(key, "#999"),
                                fill_opacity=0.88, tooltip=f"{r['name']} · {r[f'cls_{sc}']}", popup=popup(r)).add_to(m)
        for _, r in ch.iterrows():
            folium.CircleMarker([r.lat, r.lon], radius=2.5, color="#0b1f3a", fill=True, fill_opacity=1,
                                tooltip=f"Existing charger: {r['name']}").add_to(m)
        keys = {"Market vs Mandate": ["Market", "Mandate", "Covered"],
                "No-regret groups": ["Build now", "Depends on assumptions", "Wait and watch"],
                "Our plan vs ratio plan": ["ours", "naive"]}[mode]
        names_map = {"ours": "Our plan", "naive": "Ratio-based plan"}
        items = [(names_map.get(k, k), COL[k], shown.count(k)) for k in keys] + [("Existing charger", "#0b1f3a", len(ch))]

    with mcol:
        st_folium(m, height=640, width="stretch", returned_objects=[])
    with side:
        st.markdown("<div class='card'><div class='card-h'>On the map</div>" + "".join(
            f"<div class='leg-row'><span class='dot' style='background:{c}'></span><span>{n}</span><b>{v}</b></div>"
            for n, c, v in items) + "</div>", unsafe_allow_html=True)
        st.markdown("<div class='card'><div class='card-h'>How to read it</div><p class='muted'>"
                    "Circle size = public charging demand.<br>District shading = EVs per listed charger (darker = more underserved)."
                    "<br>Click any site for its numbers.</p></div>", unsafe_allow_html=True)
        top = s[s.site_id.isin(ours)].nlargest(5, f"served_{sc}")
        st.markdown("<div class='card'><div class='card-h'>Top funded sites</div>" + "".join(
            f"<div class='top-row'><span>{r['name']}<small>{r.district}</small></span><b>{r[f'served_{sc}']:,.0f}<small>kWh/day</small></b></div>"
            for _, r in top.iterrows()) + "</div>", unsafe_allow_html=True)

# ------------------------------------------------------------------ planner
with tab_plan:
    p = s[s.site_id.isin(ours)].copy()
    p["support_lakh"] = p[f"vgf_{sc}"] / 1e5
    p["ceiling_lakh"] = p.vgf_ceiling / 1e5
    p = p.sort_values("support_lakh")
    st.markdown(section("Recommended plan", f"₹{budget} crore · {sc} scenario · optimised for new access and energy served"),
                unsafe_allow_html=True)
    st.markdown(kpi_row([
        ("Sites funded", f"{res['ours_sites']}", f"{res['ours_towns']} towns · {res['ours_corridor']} expressway points", COL["ours"]),
        ("Budget committed", f"₹{res['ours_spent_cr']:.1f} cr", f"of ₹{budget} cr available", None),
        ("Extra charging", f"{res['ours_extra_kwh']:,.0f}", "kWh/day that would not exist otherwise", None),
        ("EV owners gaining access", f"{res['ours_new_access']:,.0f}", "first public charger nearby", None),
    ]), unsafe_allow_html=True)

    if exclude or force:
        added = set(res["ours"]) - set(default["ours"])
        removed = set(default["ours"]) - set(res["ours"])
        st.markdown(banner(
            f"<b>Officer override applied.</b> Removed: {', '.join(label(i) for i in removed) or '—'}. "
            f"Added instead: {', '.join(label(i) for i in added) or '—'}. "
            f"Extra charging {default['ours_extra_kwh']:,.0f} → <b>{res['ours_extra_kwh']:,.0f}</b> kWh/day · "
            f"new access {default['ours_new_access']:,.0f} → <b>{res['ours_new_access']:,.0f}</b> EV owners.", kind="info"),
            unsafe_allow_html=True)

    cols = {"site_id": "Site", "name": "Name", "district": "District", "kind": "Type", "support_lakh": "Support (₹ lakh)",
            "ceiling_lakh": "Auction ceiling (₹ lakh)", "tipping_year": "Profitable from", f"served_{sc}": "kWh/day served",
            "new_access_evs": "New access (EVs)", "group": "Group", "confidence": "Confidence"}
    table = p[list(cols)].rename(columns=cols)
    st.dataframe(
        table, width="stretch", hide_index=True, height=420,
        column_config={
            "Support (₹ lakh)": st.column_config.ProgressColumn(format="₹%.1f", min_value=0,
                                                                max_value=float(max(table["Support (₹ lakh)"].max(), 1))),
            "Auction ceiling (₹ lakh)": st.column_config.NumberColumn(format="₹%.1f"),
            "Profitable from": st.column_config.NumberColumn(format="%d"),
            "kWh/day served": st.column_config.NumberColumn(format="%.0f"),
            "New access (EVs)": st.column_config.NumberColumn(format="%.0f"),
            "Name": st.column_config.TextColumn(width="medium"),
            "Group": st.column_config.TextColumn(width="medium"),
        })
    d1, d2, _ = st.columns([1, 1, 3])
    d1.download_button("⬇  Download plan (CSV)", table.to_csv(index=False), f"plan_{budget}cr_{sc}.csv", type="primary",
                       width="stretch")
    with st.expander(f"Market sites — {n_market} sites the private sector can build without subsidy"):
        mk = s[cls == "Market"].sort_values(f"npv_{sc}", ascending=False)
        st.dataframe(mk[["site_id", "name", "district", "area", f"demand_{sc}", f"npv_{sc}", "hubs_needed"]]
                     .rename(columns={"site_id": "Site", "name": "Name", "district": "District", "area": "Area",
                                      f"demand_{sc}": "Demand (kWh/day)", f"npv_{sc}": "Operator NPV (₹)", "hubs_needed": "Hubs needed"}),
                     width="stretch", hide_index=True,
                     column_config={"Demand (kWh/day)": st.column_config.NumberColumn(format="%.0f"),
                                    "Operator NPV (₹)": st.column_config.NumberColumn(format="₹%.0f")})

# ------------------------------------------------------------------ site file
with tab_file:
    order = list(p.site_id) + [i for i in s.site_id if i not in ours]
    a, b = st.columns([1, 2.4], gap="large")
    with a:
        pick = st.selectbox("Choose a site", order, format_func=label, help="Funded sites are listed first")
        r = s.set_index("site_id").loc[pick].copy()
        r["site_id"] = pick
        c = r[f"cls_{sc}"]
        tip = "Already profitable" if c == "Market" else ("—" if pd.isna(r.tipping_year) else f"{int(r.tipping_year)}")
        st.markdown(
            f"<div class='card'><div class='muted small'>{pick} · {r.district}</div>"
            f"<div class='site-name'>{r['name']}</div>{chip(c, COL.get(c, '#999'))}"
            f"{chip('In our plan', COL['ours']) if pick in ours else ''}"
            f"<div class='mini-grid'>"
            f"<div><small>Demand 2026</small><b>{r[f'demand_{sc}']:,.0f}</b><small>kWh/day</small></div>"
            f"<div><small>Support needed</small><b>₹{r[f'vgf_{sc}']/1e5:,.1f}</b><small>lakh</small></div>"
            f"<div><small>Profitable from</small><b>{tip}</b><small>&nbsp;</small></div>"
            f"<div><small>Confidence</small><b>{r.confidence}</b><small>{int(r.scenario_count)} of 3 scenarios</small></div>"
            f"</div></div>", unsafe_allow_html=True)
        page = site_file_html(r, sc, "VAHAN" if not proxy else "proxy (VAHAN pending)")
        st.download_button("⬇  Download site file", page, f"site_file_{pick}.html", mime="text/html", type="primary",
                           width="stretch", help="Open the file, then Print → Save as PDF")
    with b:
        st.iframe(page, height=920)

# ------------------------------------------------------------------ data & methods
with tab_data:
    st.markdown(section("Method in one minute", "From raw data to a fundable list of sites"), unsafe_allow_html=True)
    st.markdown(steps_html([
        ("Unified charger map", "OpenStreetMap + Open Charge Map + team lists, cleaned, duplicates merged, trust-scored."),
        ("Real demand", "EV stock by district and segment → kWh/day of public charging, grown to 2030 in 3 scenarios."),
        ("Gaps", "441 candidate sites (towns, cities, every 25 km on expressways) — demand vs trusted supply."),
        ("Market vs Mandate", "10-year operator NPV. Profitable = Market (enable). Unprofitable = Mandate (fund)."),
        ("Budget optimiser", "Integer programme picks Mandate sites for maximum access and energy within budget."),
    ]), unsafe_allow_html=True)

    l, rgt = st.columns(2, gap="large")
    with l:
        st.markdown(section("From messy data to a trusted map", "Charger records at each cleaning stage"), unsafe_allow_html=True)
        st.markdown(kpi_row([
            ("Raw records", f"{funnel['raw_total']:,}", "all sources", "#0b1f3a"),
            ("Inside UP", f"{funnel['valid_in_state']:,}", "valid coordinates", "#17406b"),
            ("Unique stations", f"{funnel['unique_stations']:,}", f"{funnel['duplicates_removed']} duplicates merged", "#0f9d74"),
            ("Trusted", f"{funnel['high_trust'] + funnel['medium_trust']:,}", "medium or high trust", "#34c49a"),
        ]), unsafe_allow_html=True)
        st.caption(f"Sources: {', '.join(f'{k} ({v})' for k, v in funnel['raw_by_source'].items())}")
    with rgt:
        st.markdown(section("Field check", "Does the trust score match reality?"), unsafe_allow_html=True)
        if fieldcheck.get("status") == "measured":
            fb = pd.DataFrame(fieldcheck["bands"]).T
            fig2 = go.Figure(go.Bar(x=fb.index, y=fb.working_pct, text=[f"{v:.0f}% (n={int(n)})" for v, n in zip(fb.working_pct, fb.n)],
                                    marker_color=[COL.get(i, "#0f9d74") for i in fb.index]))
            fig2.update_layout(**PLOTLY_LAYOUT, height=320, yaxis_title="% found working", margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(fig2, width="stretch", config={"displayModeBar": False})
        else:
            st.markdown("<div class='card'><div class='card-h'>In progress</div><p class='muted'>We are calling every station in "
                        "<code>fieldcheck_sample.csv</code> (every mapped charger plus fuel stations in the big cities) to test the "
                        "official 49% working rate. Results appear here automatically after the next rebuild.</p></div>",
                        unsafe_allow_html=True)

    sv = pd.DataFrame(sens["runs"])
    piv = sv.pivot_table(index="label", columns="side", values="subsidy_cr")
    piv["swing"] = (piv["high"] - piv["low"]).abs()
    piv = piv.sort_values("swing")
    base_sub = sens["base"]["subsidy_cr"]
    st.markdown(section("How sure are we?", f"Headline holds at ₹{sens['X_min']:.0f}–{sens['X_max']:.0f} of every ₹100 "
                                            f"in all {len(sv)} test runs · most sensitive to {piv.index[-1].lower()}"),
                unsafe_allow_html=True)
    fig3 = go.Figure()
    fig3.add_bar(y=piv.index, x=piv["low"] - base_sub, base=base_sub, orientation="h", name="Assumption at low value",
                 marker_color=COL["Market"])
    fig3.add_bar(y=piv.index, x=piv["high"] - base_sub, base=base_sub, orientation="h", name="Assumption at high value",
                 marker_color=COL["Mandate"])
    fig3.add_vline(x=base_sub, line_dash="dot", line_color="#64748b")
    fig3.update_layout(**PLOTLY_LAYOUT, barmode="overlay", height=380,
                       xaxis_title="Total subsidy for all Mandate sites (₹ crore)",
                       margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=-0.22))
    st.plotly_chart(fig3, width="stretch", config={"displayModeBar": False})

    with st.expander("Where every layer comes from"):
        st.dataframe(pd.DataFrame(prov), width="stretch", hide_index=True)
    with st.expander("All assumptions (low / base / high, with sources)"):
        st.dataframe(pd.read_csv(CONFIG / "assumptions.csv"), width="stretch", hide_index=True, height=360)
    st.caption("Code developed with AI assistance (Claude); data, assumptions, validation and design decisions by Team AIPANDA.")
