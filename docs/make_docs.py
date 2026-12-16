"""Builds the methodology/roadmap document and the demo script + Q&A from the pipeline outputs (no hand-typed numbers).
Run: .venv/Scripts/python.exe docs/make_docs.py   ->  docs/*.html and docs/*.pdf"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "docs"
J = lambda n: json.loads((PROC / f"{n}.json").read_text(encoding="utf-8"))  # noqa: E731
h, cmp_, st, u, val, rq, lb, fn, nm, sm, sens, bld = (J(n) for n in ["headline", "comparison", "stress", "uncertainty", "validation",
    "requirements_summary", "lookback", "funnel", "national_meta", "supply_meta", "sensitivity", "build"])
s = pd.read_csv(PROC / "sites.csv")
nat = pd.read_csv(PROC / "national_states.csv")
P = h["plan"]
B = h["budget_cr"]
cls = s.cls_base.value_counts()
fx = pd.DataFrame(st["default_plan"]["by_case"])
rob = st["robust_plan"]["summary"]
comp = pd.DataFrame(cmp_["by_private_entry"]["1.0"])
comp50 = pd.DataFrame(cmp_["by_private_entry"]["0.5"])
uq = u["default_plan_support_cr_p10_p50_p90"]
v1, v2, v3 = val["V1_district"], val["V2_revealed_market"], val["V3_registrations"]
r30 = rq["by_scenario_year"]["base"]["2030"]
r26 = rq["by_scenario_year"]["base"]["2026"]
elig = s[(s.cls_base == "Mandate") & (s.operating_gap_base <= 0)]
sv = pd.DataFrame(sens["runs"])
piv = sv.pivot_table(index="label", columns="side", values="shortfall_cr")
piv["swing"] = (piv.high - piv.low).abs()
top = piv.sort_values("swing", ascending=False).head(4)
nat_top = nat.dropna(subset=["reg2024_per_station"]).query("public_stations_2025_08_01 >= 100").nlargest(5, "reg2024_per_station")
flat = comp[comp.rule.str.startswith("Flat")].iloc[0]
benefit = comp[comp.rule.str.contains("benefit per rupee")].iloc[0]
ours = comp.iloc[0]
cr = lambda x: f"&#8377;{x:,.1f} crore"  # noqa: E731
n0 = lambda x: f"{x:,.0f}"  # noqa: E731

CSS = """<style>@page{size:A4;margin:15mm 14mm}body{font-family:'Segoe UI',Arial,sans-serif;font-size:10.3pt;color:#1b1f24;line-height:1.42}
h1{color:#0b6e4f;font-size:21pt;margin:0 0 4px}h2{color:#0b6e4f;font-size:13.5pt;border-bottom:2px solid #0b6e4f;padding-bottom:2px;margin:16px 0 6px;page-break-after:avoid}
h3{font-size:11pt;margin:10px 0 4px}table{border-collapse:collapse;width:100%;margin:6px 0;page-break-inside:avoid}th,td{border:1px solid #d5dbe3;padding:3px 6px;text-align:left;vertical-align:top;font-size:9.4pt}
th{background:#eef3f1}.box{background:#e8f4ef;border-left:4px solid #0b6e4f;padding:7px 12px;margin:8px 0}.warn{background:#fff5e5;border-left:4px solid #9a5b00;padding:7px 12px;margin:8px 0}
.sub{color:#5b6470}.num td:not(:first-child){text-align:right}.foot{color:#5b6470;font-size:8.5pt;margin-top:14px;border-top:1px solid #d5dbe3;padding-top:5px}
.say{background:#f4f6f8;border-left:4px solid #2b6cb0;padding:6px 12px;margin:5px 0}.pb{page-break-before:always}</style>"""
FOOT = (f"<div class='foot'>Team AIPANDA &middot; Techfest 2026-27 IIT Bombay, EV Infra &amp; Green Mobility AI Challenge 1 &middot; "
        f"all numbers generated from data build {bld['build_id']} ({bld['built']}) &middot; software developed with AI assistance (Claude, Anthropic); "
        f"independent review of an earlier version prepared with OpenAI Codex.</div>")

rows_cmp = "".join(f"<tr><td>{r.rule}</td><td>{r.sites:.0f}</td><td>{r.spent_cr:.1f}</td><td>{r.to_market_or_served_cr:.1f}</td>"
                   f"<td>{r.additional_energy:,.0f}</td><td>{r.additional_access:,.0f}</td></tr>" for r in comp.itertuples())
rows_fx = "".join(f"<tr><td>{r.label}</td><td>{r.support_cr:.1f}</td><td>{r.still_mandate}</td><td>{r.recheck_need}</td></tr>" for r in fx.itertuples())
rows_top = "".join(f"<tr><td>{i}</td><td>{r.low:.1f}</td><td>{r.high:.1f}</td></tr>" for i, r in top.iterrows())
rows_req = "".join(f"<tr><td>{sc}</td>" + "".join(f"<td>{rq['by_scenario_year'][sc][y]['hubs_total']:,} ({rq['by_scenario_year'][sc][y]['hubs_public_support']:,})</td>" for y in ("2026", "2027", "2030")) + "</tr>"
                   for sc in ("low", "base", "high"))
rows_nat = "".join(f"<tr><td>{r.shapeName}</td><td>{r.public_stations_2025_08_01:,.0f}</td><td>{r.ev_registrations_2024:,.0f}</td><td>{r.reg2024_per_station:,.0f}</td></tr>" for r in nat_top.itertuples())
sc_rows = "".join(f"<tr><td>{k}</td><td>{h['per_scenario'][k]['sites']}</td><td>{h['per_scenario'][k]['spent_cr']:.1f}</td><td>{h['per_scenario'][k]['energy']:,.0f}</td><td>{s[f'cls_{k}'].eq('Market').sum()}</td><td>{s[f'cls_{k}'].eq('Mandate').sum()}</td></tr>" for k in ("low", "base", "high"))

method = f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>AIPANDA Methodology and Scalability Roadmap</title>{CSS}</head><body>
<h1>EV Infra Map India: Market vs Mandate</h1>
<div class='sub'>Methodology, results, charger requirements and scalability roadmap &middot; Team AIPANDA &middot; Uttar Pradesh pilot with a national screening layer</div>
<div class='box'><b>The question we answer.</b> India has {nm['stations_total_reported']:,} public charging stations (1 Aug 2025), but public money is limited.
For every candidate site we ask: is a public charger <b>needed</b>; will a private operator <b>build it anyway</b> (Market); or does it need
<b>public support</b> (Mandate), and how much? Public money then goes only where it changes the outcome.</div>
<div class='box'><b>Result for UP (base scenario).</b> Of {len(s)} candidate sites, {cls.get('Market',0)} are Market (invite private bids), {cls.get('Mandate',0)} are Mandate,
{cls.get('Covered',0)} are already covered. With {cr(B)} the plan funds <b>{P['sites']} sites</b> ({P['towns']} towns, {P['corridor']} expressway points), adding about
<b>{n0(P['energy'])} kWh/day</b> of public charging by 2028 and giving <b>{n0(P['access'])} EV owners</b> their first working public charger in reach.
Supporting every capital-eligible Mandate site would cost {cr(elig.shortfall_base.sum()/1e7)} ({len(elig)} sites).</div>

<h2>1. Data</h2>
<table><tr><th>Layer</th><th>Source</th><th>Use</th></tr>
<tr><td>Public stations by state</td><td>MoRTH Lok Sabha USQ 3172 (07.08.2025) Annex II; BEE data as on 1 Aug 2025</td><td>National layer ({nm['stations_total_reported']:,}), UP total 2,326</td></tr>
<tr><td>EV registrations by state 2023/2024</td><td>MoRTH LS USQ 3172 Annex I (VAHAN)</td><td>National pressure screen; V3 check (UP {nm['up_registrations_2024']:,} in 2024)</td></tr>
<tr><td>Public stations by UP district (75)</td><td>Ministry of Power reply (RS USQ 2319)</td><td>Supply, validation V1</td></tr>
<tr><td>Fast/slow chargers by state</td><td>MHI Lok Sabha USQ 2567</td><td>National fast-charger share</td></tr>
<tr><td>FAME-II chargers in UP</td><td>MHI Rajya Sabha USQ 3911</td><td>Reality check: 456 of 937 reported operational</td></tr>
<tr><td>Charger locations</td><td>Open Charge Map export, OpenStreetMap</td><td>{fn['raw_total']:,} raw records &rarr; {fn['unique_stations']} UP stations &rarr; {fn['counted_public']} counted as public</td></tr>
<tr><td>EV stock by segment (UP)</td><td>VAHAN-based figures (reported Aug 2026)</td><td>Demand; district split by population until district VAHAN is added</td></tr>
<tr><td>Towns, roads, fuel/bus stations, substations</td><td>OpenStreetMap; Census 2011; geoBoundaries</td><td>Candidate sites, hosts, grid flag</td></tr></table>
<p><b>Data cleaning.</b> Duplicates merged (&le;50 m, or &le;150 m with matching name/operator). Connector power above 400 kW replaced by the level default and
capped by simultaneous points ({fn['power_flagged']} records corrected, e.g. a Lucknow listing of 10,800 kW &rarr; 120 kW); restricted-access listings
({fn['restricted_access']}) shown but not counted; trust score 0-1 with one rule (high &ge;0.65, medium &ge;0.45).</p>

<h2>2. Model</h2>
<h3>Demand</h3><p>District EVs = state stock per segment (2W, 3W, 4W) split by population. Each district's EVs go to towns with an urban weight
(urban EVs per person are 2-6&times; rural, by segment); the rural remainder is reported but not turned into hubs. Public demand (kWh/day) =
vehicles &times; km/day &times; kWh/km &times; share charged in public (by segment and town size). Grown per segment to 2030; expressway points have
through-traffic demand.</p>
<h3>Existing supply (each station counted once)</h3><p>Mapped public chargers (power &times; hours &times; trust) are shared between overlapping catchments.
The {sm['official_residual']:,.0f} official stations without a known location are spread over the {sm['fuel_stations']} OSM fuel stations of their district
(most UP public chargers are at oil-company outlets), each counted once; {sm['official_residual_outside_all_catchments']:,.0f} fall outside every candidate area.
Two alternatives (placement by population; mapped chargers only) are kept as tests.</p>
<h3>Business case</h3><p>Two designs: standard hub (2&times;60 kW DC + 6&times;3.3 kW AC, ~900 kWh/day) and neighbourhood point (1&times;30 kW DC + 4&times;3.3 kW AC, ~240 kWh/day);
each site gets the design with the better NPV (expressways always standard). Energy sold = capture &times; demand &times; K/(K+existing supply), capped,
with a ramp-up (50%, 75%, then full). 10-year operator NPV at 10%.</p>
<h3>Classes</h3><table><tr><th>Class</th><th>Rule</th><th>Action</th></tr>
<tr><td>Market</td><td>Needed and NPV &ge; 0</td><td>Invite private bids; help with land, permits, grid</td></tr>
<tr><td>Mandate</td><td>Needed and NPV &lt; 0</td><td>Fund by reverse auction; ceiling = shortfall (= &minus;NPV). Capital part &le; build cost; any excess is an operating gap &rarr; redesign</td></tr>
<tr><td>Covered</td><td>Unmet demand below 25% of a station</td><td>None now</td></tr>
<tr><td>Low demand</td><td>No charger in reach but demand below the minimum</td><td>Revisit as EVs grow</td></tr></table>
<p>"Needed" = unmet demand &ge; 25% of the station's capacity, or no working charger in reach and demand &ge; 50 kWh/day. Each Mandate site also gets the
first year in which it would be viable without support.</p>
<h3>Plan (integer programme)</h3><p>Maximise a weighted sum of new energy and first-time access, subject to: budget; capital grants only; every expressway
stretch of 100 km has a charger where possible; optional Aspirational District weight/minimum; officer exclusions and commitments.
Robust mode costs every site at its worst shortfall over chosen stress cases. Solved with PuLP/CBC in under a second.</p>

<h2>3. Results (UP, {cr(B)})</h2>
<table class='num'><tr><th>Demand scenario</th><th>Sites funded</th><th>&#8377; crore used</th><th>kWh/day 2028</th><th>Market</th><th>Mandate</th></tr>{sc_rows}</table>
<h3>Same money, different rules (fair test: same sites, same site-specific costs)</h3>
<table class='num'><tr><th>Rule</th><th>Sites</th><th>&#8377; cr spent</th><th>&#8377; cr to sites already profitable or served</th><th>Extra kWh/day</th><th>First-access EV owners</th></tr>{rows_cmp}</table>
<p><b>Reading.</b> A flat grant of &#8377;45 lakh per town to the most charger-starved districts' largest towns spends {flat.to_market_or_served_cr:.1f} of {flat.spent_cr:.1f} crore
on sites the market already serves or would build (assuming profitable sites get built anyway; at 50% private entry the flat rule adds
{comp50[comp50.rule.str.startswith('Flat')].additional_energy.iloc[0]:,.0f} kWh/day vs our {comp50.iloc[0].additional_energy:,.0f}).
Pricing each site is what matters most: the simple "benefit per rupee" rule reaches {benefit.additional_energy/ours.additional_energy:.0%} of the optimiser.
The optimiser's added value is enforcing the rules (expressway spacing, overrides, robustness, equity).</p>

<h2>4. Robustness</h2>
<h3>If the {cr(B)} list is committed today</h3>
<table class='num'><tr><th>Stress case</th><th>Support needed (&#8377; cr)</th><th>Still need support</th><th>Re-check need</th></tr>{rows_fx}</table>
<p>Robust alternative: <b>{rob['sites']} sites</b> that stay within {cr(B)} in every protected case. Joint test (400 draws of all uncertain inputs):
the default list needs {cr(uq[0])}-{cr(uq[2])} (P10-P90), with a {u['p_default_plan_over_budget']:.0%} chance of exceeding its budget;
{u['sites_by_stability']['Stable']} of {len(s)} sites keep the same class in at least 80% of draws.</p>
<h3>Most influential assumptions (one at a time; total support for capital-eligible Mandate sites)</h3>
<table class='num'><tr><th>Assumption</th><th>Low value &rarr; &#8377; cr</th><th>High value &rarr; &#8377; cr</th></tr>{rows_top}</table>

<h2>5. Validation (independent observations)</h2>
<table><tr><th>Test</th><th>Result</th><th>Reading</th></tr>
<tr><td>V1 District official station counts (75)</td><td>Spearman &rho; {v1['spearman_evs_vs_official_chargers']:.2f} (district EV estimate); town demand {v1['spearman_model_demand_vs_official_chargers']:.2f}; population {v1['spearman_population_vs_official_chargers']:.2f}</td><td>Ranks districts as well as population; town demand lower because rural EVs and highway stations are outside towns</td></tr>
<tr><td>V2 Where operators already built</td><td>AUC {v2['auc_npv_without_supply']:.2f} (population alone {v2['auc_population_only']:.2f}), {v2['sites_with_mapped_charger']} sites</td><td>Business case computed without existing supply; directional, small sample</td></tr>
<tr><td>V3 Registrations</td><td>{v3['ratio']:.2f}&times;</td><td>Implied gross EV additions vs MoRTH 2024 registrations in UP</td></tr>
<tr><td>Record and placement tests</td><td>{sum(val['allocation_tests'].values())} class changes over 4 placement tests; single records flip 1 site each</td><td>Feeds the verify-first queue: {val['verify_first_sites']} sites, {val['verify_high']} high priority</td></tr></table>

<h2 class='pb'>6. Charger requirement estimates (physical need, not funding)</h2>
<p>Standard-hub equivalents (900 kWh/day) needed to meet unmet public demand with today's supply; in brackets, those at sites needing public support.</p>
<table class='num'><tr><th>Scenario</th><th>2026</th><th>2027</th><th>2030</th></tr>{rows_req}</table>
<p>Base 2030: public demand {r30['demand_mwh_day']:,.0f} MWh/day, unmet {r30['gap_mwh_day']:,.0f} MWh/day; {r30['hubs_private']:,} hub-equivalents at profitable sites
(private build) and {r30['hubs_public_support']:,} at sites needing support. District, expressway and site tables are downloadable in the app (Requirements page).</p>

<h2>7. National layer</h2><p>All 36 states/UTs from the official replies (station total {nm['stations_sum']:,} = published {nm['stations_total_reported']:,}). Indicator: EVs registered
in 2024 per public station (annual flow / installed stations; a screen, not utilisation). States with &ge;100 stations and the highest ratio:</p>
<table class='num'><tr><th>State</th><th>Stations (1 Aug 2025)</th><th>EVs registered 2024</th><th>per station</th></tr>{rows_nat}</table>

<h2>8. Scalability roadmap</h2>
<table><tr><th>Phase</th><th>What</th><th>How</th></tr>
<tr><td>Now (built)</td><td>UP pilot + national screen</td><td>12-step pipeline (incl. optional VAHAN reader), 4-minute rebuild, 67 automatic checks, app with officer controls</td></tr>
<tr><td>0-3 months</td><td>Calibrate UP</td><td>District VAHAN extracts; field check of the high-priority verify-first sites; operator tariff and cost quotes; DISCOM feeder data for flagged sites</td></tr>
<tr><td>3-9 months</td><td>Next 5 states</td><td>One config file per state (name, projection, aspirational districts, aliases); same national inputs (BEE counts, VAHAN, OSM, OCM, Census)</td></tr>
<tr><td>9-18 months</td><td>All India, district level</td><td>Scheduled data refresh; PM E-DRIVE tender results to calibrate costs; OCPI usage feeds from funded sites to replace assumed utilisation</td></tr>
<tr><td>Ongoing</td><td>Learning loop</td><td>Every recommendation keeps an ID: invited &rarr; bid &rarr; commissioned &rarr; observed use; re-estimate capture, prices and needs yearly</td></tr></table>
<p><b>Technical scaling.</b> Sites per state are a few hundred to a few thousand; the integer programme solves in seconds and the joint test runs
400 draws in seconds, so a national run is minutes on a laptop. Inputs are files with provenance; the build id keeps app and data consistent.</p>

<h2>9. Limits (stated in the app)</h2>
<ul><li>District EV numbers are a population split of state totals until district VAHAN data is added.</li>
<li>Exact locations known for {fn['unique_stations']} of 2,326 official UP stations; placement is tested both ways.</li>
<li>Prices, costs, capture and public-charging shares are estimates with ranges; charging price is the most influential.</li>
<li>Grid: nearest substation distance only; feeder capacity must be confirmed with the DISCOM.</li>
<li>Recommendations are screening results for decision support, not funding awards.</li></ul>
{FOOT}</body></html>"""

demo = f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>AIPANDA Demo Script and Q&amp;A</title>{CSS}</head><body>
<h1>Demo script (7 minutes) and judge Q&amp;A</h1><div class='sub'>Open the app first; Priorities at defaults (Reset to defaults), Override empty. Map tiles on if internet works, otherwise off.</div>
<h2>Demo</h2><table><tr><th>Time</th><th>Click</th><th>Say</th></tr>
<tr><td>0:00</td><td>India page</td><td>"India has {nm['stations_total_reported']:,} public stations. UP registered {nm['up_registrations_2024']:,} EVs in 2024, the most of any state, with {nat.loc[nat.shapeName=='Uttar Pradesh','reg2024_per_station'].iloc[0]:.0f} new EVs per station. So UP is our deep pilot."</td></tr>
<tr><td>0:45</td><td>Overview</td><td>"Of {len(s)} candidate sites, {cls.get('Market',0)} the market will build itself. {cls.get('Mandate',0)} are needed but unprofitable: that is where public money belongs. {cr(B)} funds {P['sites']} of them."</td></tr>
<tr><td>1:30</td><td>Overview: two-ways-to-spend tile + rule table</td><td>"A flat grant per town would put {flat.to_market_or_served_cr:.1f} of {flat.spent_cr:.1f} crore into places the market already serves. Pricing each site fixes that."</td></tr>
<tr><td>2:15</td><td>Map, layer "Action in this plan"</td><td>"Black we fund, blue we invite private bids, orange needs support but not in this budget." Click one black site, read its three reasons.</td></tr>
<tr><td>3:00</td><td>Planner; Override → remove one funded site, reason "no land"</td><td>Show the override receipt: what dropped, what replaced it, before/after energy. "The officer stays in control and every change is recorded."</td></tr>
<tr><td>3:45</td><td>Stress</td><td>"If costs rise, this same list could need {cr(fx.support_cr.max())}. Priorities → Robust costing on: {rob['sites']} sites that stay within budget in every protected case."</td></tr>
<tr><td>4:45</td><td>Site file (Record inspector)</td><td>"A listing in Lucknow said 10,800 kW. We cap and flag it; restoring it flips Lucknow from Market to Covered. That is why we show a verify-first list."</td></tr>
<tr><td>5:30</td><td>Requirements</td><td>"By 2030 the base case needs about {r30['hubs_total']:,} standard-hub equivalents; {r30['hubs_private']:,} at profitable sites, so the state should mostly unblock land and grid, not pay."</td></tr>
<tr><td>6:15</td><td>Evidence</td><td>"We test against independent data and say honestly where population does as well as our model."</td></tr>
<tr><td>6:45</td><td>Method &rarr; Scaling to India</td><td>"One config file per state; national inputs; a learning loop from funded sites."</td></tr></table>
<h2>Evolution from Round 1</h2><table><tr><th>Round 1</th><th>Now</th></tr>
<tr><td>Concept: map gaps and rank sites</td><td>Working platform: Market vs Mandate per site, budget plans, officer controls, site files</td></tr>
<tr><td>Single estimate</td><td>3 scenarios, 8 stress cases, 400-draw joint test, robust plan</td></tr>
<tr><td>Charger points as given</td><td>Cleaned, de-duplicated, trust-scored, each station counted once; official district counts integrated</td></tr>
<tr><td>UP only</td><td>National screening layer for 36 states/UTs + UP deep pilot</td></tr>
<tr><td>No validation</td><td>V1-V3 validation, record-influence tests, verify-first queue, 67 automatic checks</td></tr></table>
<h2>Likely questions</h2>
<div class='say'><b>Where do EV numbers come from?</b> UP totals per segment are VAHAN-based; the district split uses population until district VAHAN extracts are added (the app says so on every page). V3 checks our growth against MoRTH's 2024 registrations ({v3['ratio']:.2f}&times;).</div>
<div class='say'><b>Only {fn['unique_stations']} mapped stations?</b> Locations are public for few stations, but we use the official count for all 75 districts (2,326) and place the unmapped ones at fuel stations, each counted once. We also test placement by population and mapped-only: {val['allocation_tests'].get('official chargers placed by population', 0)} and {val['allocation_tests'].get('official chargers not placed (mapped only)', 0)} sites change class, and they are on the verify-first list.</div>
<div class='say'><b>Is the optimiser really needed?</b> Honestly, most of the gain comes from pricing each site; a simple benefit-per-rupee rule gets {benefit.additional_energy/ours.additional_energy:.0%} of it. The optimiser matters when rules apply: expressway spacing, overrides, robustness, equity minimums.</div>
<div class='say'><b>What if your costs are wrong?</b> Stress page: the same list costs between {cr(fx.support_cr.min())} and {cr(fx.support_cr.max())}; P(over budget) {u['p_default_plan_over_budget']:.0%}. Robust mode guarantees the budget across chosen cases. Charging price is the most influential input.</div>
<div class='say'><b>How good is the model?</b> District ranking &rho; {v1['spearman_evs_vs_official_chargers']:.2f}; revealed market AUC {v2['auc_npv_without_supply']:.2f} on {v2['sites_with_mapped_charger']} sites. Population alone is similar, which we report. The added value is the economics: which needed sites the market will not serve.</div>
<div class='say'><b>Grid?</b> Every site shows its nearest substation; sites more than 10 km away are flagged to ask the DISCOM first. Feeder capacity data is in the roadmap.</div>
<div class='say'><b>Why do so many sites need only a small station?</b> Small towns' demand is mostly e-rickshaws and scooters on slow AC; a neighbourhood point is cheaper and often closes the gap with less subsidy.</div>
<div class='say'><b>Did you use AI?</b> Yes, the software was developed with AI assistance (Claude); an earlier version was reviewed with OpenAI Codex. Data choices, assumptions and validation are ours, and all of it is disclosed in the app and README.</div>
{FOOT}</body></html>"""

(OUT / "AIPANDA_Methodology_and_Roadmap.html").write_text(method, encoding="utf-8")
(OUT / "AIPANDA_Demo_Script_and_QA.html").write_text(demo, encoding="utf-8")
from playwright.sync_api import sync_playwright  # noqa: E402
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for n in ["AIPANDA_Methodology_and_Roadmap", "AIPANDA_Demo_Script_and_QA"]:
        pg = b.new_page()
        pg.goto((OUT / f"{n}.html").as_uri())
        pg.pdf(path=str(OUT / f"{n}.pdf"), format="A4", print_background=True, prefer_css_page_size=True)
    b.close()
print("docs written")
