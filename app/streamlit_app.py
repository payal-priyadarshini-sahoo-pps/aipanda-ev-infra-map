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

st.set_page_config(page_title="EV Infra Map India - Market vs Mandate", page_icon="⚡", layout="wide")

COL = {"Market": "#2b6cb0", "Mandate": "#dd6b20", "Covered": "#a0aec0",
       "Build now": "#2f855a", "Depends on assumptions": "#d69e2e", "Wait and watch": "#a0aec0", "": "#cbd5e0",
       "ours": "#2f855a", "naive": "#c53030", "high": "#2f855a", "medium": "#d69e2e", "low": "#c53030"}

st.markdown("""<style>
 .block-container {padding-top: 1.2rem;}
 .hero {background:#0b6e4f; color:#fff; border-radius:10px; padding:16px 20px; margin-bottom:10px;}
 .hero .big {font-size:2.2rem; font-weight:800; line-height:1.1;}
 .hero p {margin:4px 0 0; font-size:1.05rem;}
 .note {background:#fff5e5; border-left:4px solid #9a5b00; padding:8px 12px; border-radius:4px; font-size:0.92rem;}
</style>""", unsafe_allow_html=True)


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
    return s, ch, d, dd, rd("funnel.json"), rd("headline.json"), rd("provenance.json"), rd("fieldcheck_summary.json"), rd("demand_meta.json")


@st.cache_data
def run_compare(budget_cr, sc, w_energy, w_equity, exclude, force, reserve):
    s = pd.read_csv(PROC / "sites.csv")
    return opt.compare(s, budget_cr * 1e7, sc, w_energy, list(exclude), list(force), w_equity, reserve)


s, ch, districts, dd, funnel, headline, prov, fieldcheck, meta = load()
proxy = meta["stock_source"] != "VAHAN"

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("### ⚡ EV Infra Map India")
    st.caption("Market vs Mandate · Uttar Pradesh pilot · Team AIPANDA")
    budget = st.slider("Public budget (₹ crore)", 5, 100, int(headline["budget_cr"]), step=5)
    sc = st.radio("Demand scenario", ["low", "base", "high"], index=1, horizontal=True)
    w_energy = st.slider("Priority: new access ⟷ energy served", 0.0, 1.0, 0.5, 0.1,
                         help="0 = maximise EV owners who get their first nearby charger; 1 = maximise kWh delivered")
    w_equity = st.slider("Extra priority for Aspirational Districts", 0.0, 1.0, 0.0, 0.25)
    reserve = st.slider("Budget reserved for expressways (%)", 0, 60, 25, 5,
                        help="Policy choice: chargers at regular spacing on highways (MoP guidelines)") / 100
    st.divider()
    st.markdown("**Officer override**")
    names = s.set_index("site_id")["name"].to_dict()
    label = lambda i: f"{names[i]} ({i})"  # noqa: E731
    exclude = st.multiselect("Remove sites (e.g. no land / no grid)", list(s.site_id), format_func=label)
    force = st.multiselect("Keep sites (already committed)", list(s[s[f"cls_{sc}"] == "Mandate"].site_id), format_func=label)
    st.divider()
    online_tiles = st.toggle("Background map (needs internet)", value=True)

res = run_compare(budget, sc, w_energy, w_equity, tuple(exclude), tuple(force), reserve)
default = run_compare(budget, sc, w_energy, w_equity, (), (), reserve)
ours, naive = set(res["ours"]), set(res["naive"])

if proxy:
    st.markdown("<div class='note'><b>Data status:</b> UP EV totals by segment come from VAHAN-based reports; the split across districts "
                "is <b>estimated</b> from population and density until district-level VAHAN data is added. Charger counts are official "
                "(Ministry of Power, 75 districts). Costs, tariffs and usage are sourced assumptions listed in Data &amp; methods.</div>",
                unsafe_allow_html=True)

tab_over, tab_map, tab_plan, tab_file, tab_data = st.tabs(["Overview", "Map", "Budget planner", "Site file", "Data & methods"])

# ------------------------------------------------------------------ overview
with tab_over:
    x100 = round(res["wasted_per_100"])
    st.markdown(f"""<div class='hero'><div class='big'>₹{x100} of every ₹100</div>
    <p>that a ratio-based plan spends would go to sites the private market already serves or will build.
    With the same ₹{budget} crore, Market vs Mandate funds <b>{res['ours_sites']} sites</b>, including
    <b>{res['new_towns']} towns</b> the ratio plan never reaches. <span style='opacity:.8'>({sc} scenario)</span></p></div>""",
                unsafe_allow_html=True)
    c = st.columns(5)
    c[0].metric("Public chargers in UP (official)", f"{int(dd.chargers_official.sum()):,}", f"{funnel['unique_stations']} mapped points", delta_color="off")
    c[1].metric("EVs in UP (2025)", f"{dd[f'stock_2w_{sc}'].sum() + dd[f'stock_3w_{sc}'].sum() + dd[f'stock_4w_{sc}'].sum():,.0f}", "VAHAN-based total · district split estimated" if proxy else "VAHAN by district", delta_color="off")
    c[2].metric("Candidate sites", f"{len(s):,}", f"{(s.kind=='corridor').sum()} on expressways", delta_color="off")
    c[3].metric("Market sites (no subsidy needed)", f"{(s[f'cls_{sc}']=='Market').sum():,}")
    c[4].metric("Mandate sites (need support)", f"{(s[f'cls_{sc}']=='Mandate').sum():,}")

    lb = json.loads((PROC / "lookback.json").read_text(encoding="utf-8"))
    st.subheader("Reality check: what happened to past public charging")
    r1, r2, r3 = st.columns(3)
    r1.metric("FAME-II chargers in UP actually working", f"{100*lb['fame2_up_operational']/lb['fame2_up_approved']:.0f}%",
              f"{lb['fame2_up_operational']} of {lb['fame2_up_approved']} approved", delta_color="off")
    r2.metric("Today's chargers in areas the market already serves", f"{100*lb['share_in_market_or_covered']:.0f}%",
              "Market or Covered sites (model)", delta_color="off")
    r3.metric("Mandate sites with no working charger nearby", f"{lb['mandate_sites_without_working_charger']} of {lb['mandate_sites']}",
              "where public money is really needed", delta_color="off")
    st.caption(f"Sources: {lb['fame2_source']}; MoP district counts via MHI USQ 2319 (01.08.2025). MHI states no utilisation assessment of installed chargers has been done.")

    st.subheader(f"Same budget, two plans (₹{budget} crore)")
    comp = pd.DataFrame({
        "Ratio-based plan": [res["naive_sites"], f"₹{res['naive_spent_cr']:.1f} cr", f"₹{res['naive_wasted_cr']:.1f} cr",
                             f"{res['naive_extra_kwh']:,.0f}", f"{res['naive_new_access']:,.0f}", f"{100*res['naive_aspirational_share']:.0f}%"],
        "Market vs Mandate (ours)": [res["ours_sites"], f"₹{res['ours_spent_cr']:.1f} cr", "₹0.0 cr",
                                     f"{res['ours_extra_kwh']:,.0f}", f"{res['ours_new_access']:,.0f}", f"{100*res['ours_aspirational_share']:.0f}%"],
    }, index=["Sites funded", "Public money spent", "…spent where the market builds anyway",
              "Extra charging that would not exist otherwise (kWh/day)", "EV owners gaining first nearby access",
              "Share of money in Aspirational Districts"])
    st.table(comp.astype(str))
    g1, g2, g3 = st.columns(3)
    grp = s.scenario_count
    g1.metric("🟢 Build now (recommended in all 3 scenarios)", int((grp == 3).sum()))
    g2.metric("🟡 Depends on assumptions (2 of 3)", int((grp == 2).sum()))
    g3.metric("⚪ Wait and watch (1 of 3)", int((grp == 1).sum()))
    st.caption("Recommended = the market will build it (Enable) or our plan funds it (Fund). " + headline["definition"])

# ------------------------------------------------------------------ map
with tab_map:
    mode = st.radio("Show", ["Market vs Mandate", "No-regret groups", "Our plan vs ratio plan", "Chargers by trust"], horizontal=True)
    m = folium.Map(location=[26.9, 80.6], zoom_start=7, tiles="OpenStreetMap" if online_tiles else None, control_scale=True)
    vmax = districts.evs_per_charger.quantile(0.95)
    folium.GeoJson(
        districts[["district", "evs_base", "chargers_all", "evs_per_charger", "geometry"]].to_json(),
        name="Districts",
        style_function=lambda f: {"fillColor": "#c53030", "color": "#718096", "weight": 0.6,
                                  "fillOpacity": 0.05 + 0.35 * min(f["properties"]["evs_per_charger"] / vmax, 1)},
        tooltip=folium.GeoJsonTooltip(["district", "evs_base", "chargers_all", "evs_per_charger"],
                                      aliases=["District", "EVs", "Chargers listed", "EVs per charger"], localize=True),
    ).add_to(m)

    def popup(r):
        tip = f"{int(r.tipping_year)}" if pd.notna(r.tipping_year) else "-"
        return folium.Popup(f"<b>{r['name']}</b> ({r.site_id})<br>{r.district} · {r.area}<br>"
                            f"Class: <b>{r[f'cls_{sc}']}</b> · Action: {r.get(f'action_{sc}', '')}<br>"
                            f"Demand 2026: {r[f'demand_{sc}']:,.0f} kWh/day<br>Operator NPV: ₹{r[f'npv_{sc}']/1e5:,.1f} lakh<br>"
                            f"Support (VGF): ₹{r[f'vgf_{sc}']/1e5:,.1f} lakh · ceiling ₹{r.vgf_ceiling/1e5:,.1f} lakh<br>"
                            f"Tipping year: {tip} · Confidence: {r.confidence}<br>Group: {r.group or '-'}", max_width=320)

    if mode == "Chargers by trust":
        for _, r in ch.iterrows():
            folium.CircleMarker([r.lat, r.lon], radius=6, color=COL[r.trust_band], fill=True, fill_opacity=0.9,
                                tooltip=f"{r['name']} · trust {r.trust} ({r.trust_band}) · {r.sources}").add_to(m)
        legend = "🟢 high trust · 🟡 medium · 🔴 low"
    else:
        for _, r in s.iterrows():
            if mode == "Market vs Mandate":
                colour, show = COL.get(r[f"cls_{sc}"], "#999"), True
            elif mode == "No-regret groups":
                colour, show = COL.get(r.group if isinstance(r.group, str) else "", "#cbd5e0"), isinstance(r.group, str) and r.group != ""
            else:
                show = r.site_id in ours or r.site_id in naive
                colour = COL["ours"] if r.site_id in ours else COL["naive"]
            if not show:
                continue
            rad = 4 + min(r[f"demand_{sc}"] / 1500, 10)
            folium.CircleMarker([r.lat, r.lon], radius=rad, color=colour, weight=1, fill=True, fill_opacity=0.8,
                                tooltip=f"{r['name']} · {r[f'cls_{sc}']}", popup=popup(r)).add_to(m)
        for _, r in ch.iterrows():
            folium.CircleMarker([r.lat, r.lon], radius=2.5, color="#1a202c", fill=True, fill_opacity=1,
                                tooltip=f"Existing charger: {r['name']}").add_to(m)
        legend = {"Market vs Mandate": "🔵 Market (private will build) · 🟠 Mandate (needs support) · ⚪ Covered · ⚫ existing charger",
                  "No-regret groups": "🟢 Build now · 🟡 Depends on assumptions · ⚪ Wait and watch",
                  "Our plan vs ratio plan": f"🟢 Our plan ({len(ours)} sites) · 🔴 Ratio-based plan ({len(naive)} sites), same ₹{budget} crore"}[mode]
    st.caption(legend + " · District shading = EVs per listed charger (darker = worse). Circle size = demand.")
    st_folium(m, height=620, width="stretch", returned_objects=[])

# ------------------------------------------------------------------ planner
with tab_plan:
    st.subheader(f"Recommended plan: ₹{budget} crore · {sc} scenario")
    p = s[s.site_id.isin(ours)].copy()
    p["support_lakh"] = p[f"vgf_{sc}"] / 1e5
    p["ceiling_lakh"] = p.vgf_ceiling / 1e5
    p = p.sort_values("support_lakh")
    cols = {"site_id": "Site", "name": "Name", "district": "District", "kind": "Type", "support_lakh": "Support ₹ lakh",
            "ceiling_lakh": "Auction ceiling ₹ lakh", "tipping_year": "Profitable from", f"served_{sc}": "kWh/day served",
            "new_access_evs": "EV owners gaining access", "group": "Group", "confidence": "Confidence"}
    st.dataframe(p[list(cols)].rename(columns=cols).round(1), width="stretch", hide_index=True, height=380)
    a, b, c3 = st.columns(3)
    a.metric("Sites funded", res["ours_sites"], f"{res['ours_towns']} towns · {res['ours_corridor']} expressway points", delta_color="off")
    b.metric("Budget used", f"₹{res['ours_spent_cr']:.1f} cr")
    c3.metric("Extra charging (kWh/day)", f"{res['ours_extra_kwh']:,.0f}")
    if exclude or force:
        added = set(res["ours"]) - set(default["ours"])
        removed = set(default["ours"]) - set(res["ours"])
        st.markdown("#### What the override changed")
        st.write(f"Removed: {', '.join(label(i) for i in removed) or '-'}")
        st.write(f"Added instead: {', '.join(label(i) for i in added) or '-'}")
        st.write(f"Extra charging: {default['ours_extra_kwh']:,.0f} → {res['ours_extra_kwh']:,.0f} kWh/day · "
                 f"new access: {default['ours_new_access']:,.0f} → {res['ours_new_access']:,.0f} EV owners")
    st.download_button("Download plan (CSV)", p[list(cols)].rename(columns=cols).to_csv(index=False), f"plan_{budget}cr_{sc}.csv")
    with st.expander(f"Market sites: {(s[f'cls_{sc}']=='Market').sum()} sites the private sector can build (no subsidy, enable with permits)"):
        mk = s[s[f"cls_{sc}"] == "Market"].sort_values(f"npv_{sc}", ascending=False)
        st.dataframe(mk[["site_id", "name", "district", "area", f"demand_{sc}", f"npv_{sc}", "hubs_needed"]]
                     .rename(columns={f"demand_{sc}": "Demand kWh/day", f"npv_{sc}": "Operator NPV ₹", "hubs_needed": "Hubs needed"}).round(0),
                     width="stretch", hide_index=True)

# ------------------------------------------------------------------ site file
with tab_file:
    order = list(p.site_id) + [i for i in s.site_id if i not in ours]
    pick = st.selectbox("Choose a site", order, format_func=label)
    r = s.set_index("site_id").loc[pick].copy()
    r["site_id"] = pick
    page = site_file_html(r, sc, "VAHAN" if not proxy else "proxy (VAHAN pending)")
    st.download_button("⬇ Download site file (open, then Print → Save as PDF)", page, f"site_file_{pick}.html", mime="text/html")
    st.iframe(page, height=900)

# ------------------------------------------------------------------ data & methods
with tab_data:
    l, rgt = st.columns(2)
    with l:
        st.subheader("From messy data to a trusted map")
        steps = ["Raw records", "Inside the state", "Unique stations", "Medium or high trust", "High trust"]
        vals = [funnel["raw_total"], funnel["valid_in_state"], funnel["unique_stations"],
                funnel["high_trust"] + funnel["medium_trust"], funnel["high_trust"]]
        fig = go.Figure(go.Funnel(y=steps, x=vals, marker_color="#0b6e4f"))
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, width="stretch")
        st.caption(f"Sources: {', '.join(f'{k} ({v})' for k, v in funnel['raw_by_source'].items())}")
    with rgt:
        st.subheader("Field check: does the trust score match reality?")
        if fieldcheck.get("status") == "measured":
            fb = pd.DataFrame(fieldcheck["bands"]).T
            fig2 = go.Figure(go.Bar(x=fb.index, y=fb.working_pct, text=[f"{v:.0f}% (n={int(n)})" for v, n in zip(fb.working_pct, fb.n)],
                                    marker_color=[COL.get(i, "#0b6e4f") for i in fb.index]))
            fig2.update_layout(height=320, yaxis_title="% found working", margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(fig2, width="stretch")
        else:
            st.info("Field check in progress: we are calling the 34 stations in data/processed/fieldcheck_sample.csv "
                    "(every mapped charger + fuel stations in the big cities, to test the official 49% working rate).")
    sens = json.loads((PROC / "sensitivity.json").read_text(encoding="utf-8"))
    st.subheader("How sure are we? Sensitivity of the results (test V4)")
    sv = pd.DataFrame(sens["runs"])
    piv = sv.pivot_table(index="label", columns="side", values="subsidy_cr")
    piv["swing"] = (piv["high"] - piv["low"]).abs()
    piv = piv.sort_values("swing")
    base_sub = sens["base"]["subsidy_cr"]
    fig3 = go.Figure()
    fig3.add_bar(y=piv.index, x=piv["low"] - base_sub, base=base_sub, orientation="h", name="assumption at LOW value", marker_color="#2b6cb0")
    fig3.add_bar(y=piv.index, x=piv["high"] - base_sub, base=base_sub, orientation="h", name="assumption at HIGH value", marker_color="#dd6b20")
    fig3.add_vline(x=base_sub, line_dash="dot")
    fig3.update_layout(barmode="overlay", height=360, xaxis_title="Total subsidy needed for all Mandate sites (₹ crore)",
                       margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=-0.25))
    st.plotly_chart(fig3, width="stretch")
    st.markdown(f"**Headline stays at ₹{sens['X_min']:.0f}–{sens['X_max']:.0f} of every ₹100 in all {len(sv)} test runs.** "
                f"Mandate sites range {sv.mandate.min()}–{sv.mandate.max()}; the subsidy total is most sensitive to "
                f"**{piv.index[-1].lower()}**, so that is the first number to pin down with real data.")
    st.subheader("Where every layer comes from")
    st.dataframe(pd.DataFrame(prov), width="stretch", hide_index=True)
    st.subheader("Assumptions (low / base / high)")
    st.dataframe(pd.read_csv(CONFIG / "assumptions.csv"), width="stretch", hide_index=True, height=300)
    st.subheader("Method in one minute")
    st.markdown("""
1. **Unified charger map**: OpenStreetMap + Open Charge Map + team lists → cleaned, duplicates merged (≤50 m, or ≤150 m with matching name/operator) → trust score from number of sources, completeness, verification date and status.
2. **Real demand**: EV stock by district and segment (VAHAN, or proxy) → kWh/day = vehicles × km/day × kWh/km × *public share* (the part people can't charge at home, by area type) → grown to 2030+ in low / base / high scenarios.
3. **Gaps**: 441 candidate sites (every town and city + points every 25 km on expressways); demand vs trust-weighted existing supply in each catchment.
4. **Market vs Mandate**: Huff-lite usage of a new hub → 10-year operator NPV. Needed + profitable = **Market** (enable, no subsidy). Needed + unprofitable = **Mandate** (subsidy = −NPV; auction ceiling = subsidy in the low scenario; tipping year = first year NPV ≥ 0).
5. **Budget optimiser**: integer programme (PuLP/CBC) choosing Mandate sites to maximise new access and energy served within the budget; compared with a ratio-based plan at the same budget; run in 3 scenarios → no-regret groups.

*Code developed with AI assistance (Claude); data, assumptions, validation and design decisions by Team AIPANDA.*
""")
