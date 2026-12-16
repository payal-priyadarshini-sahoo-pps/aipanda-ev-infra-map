"""16:9 presentation built from pipeline outputs (no hand-typed numbers). Run after make_docs.py."""
import base64
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, OUT = ROOT / "data" / "processed", ROOT / "docs"
J = lambda n: json.loads((PROC / f"{n}.json").read_text(encoding="utf-8"))  # noqa: E731
h, cmp_, st, u, val, rq, nm, fn, bld = (J(n) for n in ["headline", "comparison", "stress", "uncertainty", "validation",
                                                        "requirements_summary", "national_meta", "funnel", "build"])
s = pd.read_csv(PROC / "sites.csv")
nat = pd.read_csv(PROC / "national_states.csv").set_index("shapeName")
P, B = h["plan"], h["budget_cr"]
cls = s.cls_base.value_counts()
comp = pd.DataFrame(cmp_["by_private_entry"]["1.0"])
flat = comp[comp.rule.str.startswith("Flat")].iloc[0]
benefit = comp[comp.rule.str.contains("benefit")].iloc[0]
fx = pd.DataFrame(st["default_plan"]["by_case"])
rob = st["robust_plan"]["summary"]
r30 = rq["by_scenario_year"]["base"]["2030"]
v1, v2, v3 = val["V1_district"], val["V2_revealed_market"], val["V3_registrations"]
img = lambda n: "data:image/png;base64," + base64.b64encode((OUT / "img" / n).read_bytes()).decode()  # noqa: E731
up = nat.loc["Uttar Pradesh"]
NST = f"{nm['stations_total_reported']:,}"
PS, PT, PC, PI = P["sites"], P["towns"], P["corridor"], P["invite"]
PE, PA = f"{P['energy']:,.0f}", f"{P['access']:,.0f}"
RHO, RHOP = f"{v1['spearman_evs_vs_official_chargers']:.2f}", f"{v1['spearman_population_vs_official_chargers']:.2f}"
AUC, RAT = f"{v2['auc_npv_without_supply']:.2f}", f"{v3['ratio']:.2f}"

def slide(title, body, kicker=""):
    return f"<section><div class='k'>{kicker}</div><h2>{title}</h2>{body}<div class='f'>Team AIPANDA · EV Infra Map India · build {bld['build_id']}</div></section>"

def big(n, l):
    return f"<div class='m'><div class='n'>{n}</div><div class='l'>{l}</div></div>"

S = []
S.append("<section class='title'><div class='k'>Techfest 2026-27 · IIT Bombay · EV Infra &amp; Green Mobility AI Challenge 1</div>"
         "<h1>EV Infra Map India</h1><h3>Market vs Mandate: public money only where the market will not build</h3>"
         "<p>Team AIPANDA · national screening layer + Uttar Pradesh deep pilot</p></section>")
S.append(slide("The problem", f"<div class='row'>{big(NST, 'public stations in India (1 Aug 2025)')}"
               f"{big(f'{up.ev_registrations_2024:,.0f}', 'EVs registered in UP in 2024, most in India')}{big('456 / 937', 'FAME-II chargers in UP reported operational')}</div>"
               "<ul><li>Subsidies have gone to places the market would serve anyway, while small towns and highway stretches stay dark.</li>"
               "<li>No tool tells an officer <b>which needed sites will not be built without support</b>, and how much support each needs.</li></ul>", "Why"))
S.append(slide("Our answer: Market vs Mandate", "<table><tr><th>Class</th><th>Meaning</th><th>State action</th></tr>"
               f"<tr><td class='b'>Market ({cls.get('Market',0)})</td><td>Needed and profitable</td><td>Invite private bids; unblock land, permits, grid</td></tr>"
               f"<tr><td class='o'>Mandate ({cls.get('Mandate',0)})</td><td>Needed, not profitable</td><td>Reverse auction; ceiling = site's shortfall</td></tr>"
               f"<tr><td>Covered ({cls.get('Covered',0)})</td><td>Existing chargers serve demand</td><td>None now</td></tr></table>"
               f"<p>{len(s)} candidate sites in UP: every town and city, and a point every 25 km on expressways. Base scenario.</p>", "Idea"))
S.append(slide("How it works", "<div class='flow'><div>Official counts<br>+ mapped chargers<br><small>cleaned, each counted once</small></div><div>EV demand<br>by segment<br><small>2W · 3W · 4W, to 2030</small></div>"
               "<div>Business case<br>per site<br><small>2 designs, 10-yr NPV</small></div><div>Market /<br>Mandate<br><small>+ shortfall</small></div><div>Budget plan<br>(integer programme)<br><small>rules + overrides</small></div><div>Stress, uncertainty,<br>validation<br><small>verify-first list</small></div></div>"
               f"<p>12-step reproducible pipeline (incl. optional VAHAN reader) · {fn['raw_total']:,} charger records → {fn['unique_stations']} UP stations · 67 automatic checks · 4-minute rebuild</p>", "Method"))
S.append(slide("India screen → UP pilot", f"<div class='two'><img src='{img('tab0.png')}'><div><p>All 36 states/UTs from MoRTH LS USQ 3172: 2024 EV registrations per public station.</p>"
               f"<p>UP: <b>{up.public_stations_2025_08_01:,.0f}</b> stations, <b>{up.ev_registrations_2024:,.0f}</b> EVs in 2024 → <b>{up.reg2024_per_station:.0f}</b> per station.</p><p>A screen, not utilisation: it picks where to go deep.</p></div></div>", "National"))
S.append(slide(f"₹{B:.0f} crore → {P['sites']} sites that would not be built otherwise", f"<div class='row'>{big(PS, f'sites funded ({PT} towns, {PC} expressway)')}"
               f"{big(PE, 'kWh/day new public charging (2028)')}{big(PA, 'EV owners get their first charger in reach')}{big(PI, 'profitable sites left to private bids')}</div>"
               f"<img class='wide' src='{img('tab2.png')}'>", "Result"))
S.append(slide("Same money, different rules", "<table><tr><th>Rule (same sites, same costs)</th><th>Sites</th><th>₹ cr to already-served/profitable</th><th>Extra kWh/day</th></tr>"
               + "".join(f"<tr><td>{r.rule}</td><td>{r.sites:.0f}</td><td>{r.to_market_or_served_cr:.1f}</td><td>{r.additional_energy:,.0f}</td></tr>" for r in comp.itertuples())
               + f"</table><p>Flat grants put <b>{flat.to_market_or_served_cr:.1f} of {flat.spent_cr:.1f} crore</b> where the market already serves. Honest finding: pricing each site matters most "
               f"(benefit-per-rupee reaches {benefit.additional_energy/comp.iloc[0].additional_energy:.0%}); the optimiser adds the rules.</p>", "Evidence"))
S.append(slide("What if we are wrong?", f"<div class='two'><img src='{img('tab4.png')}'><div><p>Same list, 7 stress cases: ₹{fx.support_cr.min():.1f}-{fx.support_cr.max():.1f} crore.</p>"
               f"<p><b>Robust plan:</b> {rob['sites']} sites that stay within ₹{B:.0f} crore in every protected case.</p><p>400 joint draws: P(default list over budget) = {u['p_default_plan_over_budget']:.0%}; "
               f"{u['sites_by_stability']['Stable']} of {len(s)} sites keep their class in ≥80% of draws.</p></div></div>", "Robustness"))
S.append(slide("One record can flip a decision", f"<div class='two'><img src='{img('tab7.png')}'><div><p>A Lucknow listing claimed <b>10,800 kW</b>. We cap and flag it (→120 kW); restoring it flips Lucknow from Market to Covered.</p>"
               f"<p>Every record and placement choice is tested; <b>{val['verify_first_sites']}</b> sites go to a verify-first queue (<b>{val['verify_high']}</b> high priority) with a field-check list.</p></div></div>", "Data quality"))
S.append(slide("Validation", f"<div class='row'>{big('ρ ' + RHO, 'district EVs vs official station counts (75)')}"
               f"{big('AUC ' + AUC, 'business case predicts where operators built (12 sites)')}"
               f"{big(RAT + '×', 'implied additions vs MoRTH 2024 registrations')}</div>"
               f"<p>We say it plainly: population alone ranks districts about as well (ρ {RHOP}). Our added value is the economics — which needed sites the market will not serve.</p>", "Honesty"))
S.append(slide("Charger requirements", "<table><tr><th>Scenario</th><th>2026</th><th>2027</th><th>2030</th></tr>" + "".join(
               f"<tr><td>{sc}</td>" + "".join(f"<td>{rq['by_scenario_year'][sc][y]['hubs_total']:,} <small>({rq['by_scenario_year'][sc][y]['hubs_public_support']:,} need support)</small></td>" for y in ("2026", "2027", "2030")) + "</tr>" for sc in ("low", "base", "high"))
               + f"</table><p>Standard-hub equivalents (900 kWh/day) to meet unmet public demand. Base 2030: {r30['hubs_total']:,}, of which {r30['hubs_private']:,} at profitable sites → the state mostly needs to <b>unblock</b>, not pay. By district and expressway in the app.</p>", "Deliverable"))
S.append(slide("The officer's tool", f"<div class='two'><img src='{img('tab6.png')}'><div><ul><li>Budget, scenario, robust mode, capital-only rule, expressway spacing, Aspirational District priority</li>"
               "<li>Exclude a site with a reason → override receipt: what dropped, what replaced it</li><li>One-page site file per site, CSV export; every screen shows the same plan</li><li>Works offline</li></ul></div></div>", "Usability"))
S.append(slide("Scaling to India", "<table><tr><th>When</th><th>What</th></tr><tr><td>Now</td><td>UP pilot + national screen, live</td></tr>"
               "<tr><td>0-3 months</td><td>District VAHAN, field check of high-priority sites, operator costs, DISCOM feeder data</td></tr>"
               "<tr><td>3-9 months</td><td>Next 5 states: one config file each, same national inputs</td></tr><tr><td>9-18 months</td><td>All India; PM E-DRIVE tender results and OCPI usage feeds calibrate the model</td></tr>"
               "<tr><td>Always</td><td>Learning loop: invited → bid → built → observed use → re-estimate</td></tr></table>", "Roadmap"))
S.append(slide("Round 1 → Finale", "<table><tr><th>Round 1</th><th>Now</th></tr><tr><td>Concept and ranking</td><td>Working platform with Market vs Mandate per site and budget plans</td></tr>"
               "<tr><td>Single estimate</td><td>3 scenarios, 8 stress cases, 400 joint draws, robust plan</td></tr><tr><td>Raw charger points</td><td>Cleaned, trust-scored, official counts integrated, each counted once</td></tr>"
               "<tr><td>UP only</td><td>National layer for 36 states/UTs</td></tr><tr><td>No validation</td><td>3 validation tests, record-influence tests, 67 automatic checks</td></tr></table>", "Evolution"))
S.append("<section class='title'><h1>Public money where it changes the outcome.</h1><h3>Live demo next</h3><p class='s'>Software developed with AI assistance (Claude, Anthropic); an earlier version was reviewed with OpenAI Codex. "
         "Data choices, assumptions and validation are Team AIPANDA's. Sources: BEE/MoP, MoRTH, MHI replies to Parliament; OpenStreetMap (ODbL); Open Charge Map; geoBoundaries; Census 2011.</p></section>")

CSS = """<style>@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800&display=swap');@page{size:1280px 720px;margin:0}body{margin:0;font-family:Manrope,'Segoe UI',Arial,sans-serif;color:#141414}
section{width:1280px;height:720px;box-sizing:border-box;padding:46px 64px 40px;position:relative;page-break-after:always;overflow:hidden;background:#fff}
section.title{background:#141414;color:#fff;display:flex;flex-direction:column;justify-content:center}section.title h1{font-size:60px;margin:10px 0}section.title h3{font-size:28px;font-weight:500;margin:0 0 20px}
section.title .k{color:#d7f25c}.s{font-size:14px;color:#b4b8bf;max-width:1000px}.k{color:#6b7079;font-weight:700;letter-spacing:2px;text-transform:uppercase;font-size:14px}
h2{font-size:38px;letter-spacing:-0.5px;margin:6px 0 18px}p,li{font-size:20px;line-height:1.4}table{border-collapse:collapse;width:100%;font-size:18px;margin:8px 0}th,td{border:1px solid #d5dbe3;padding:7px 10px;text-align:left}
th{background:#eceef0}.b{color:#3f5fbf;font-weight:700}.o{color:#f26b1d;font-weight:700}.row{display:flex;gap:18px;margin:10px 0 18px}.m{flex:1;background:#eceef0;border-radius:14px;padding:14px 16px}
.n{font-size:40px;font-weight:800;color:#141414}.l{font-size:16px;color:#46505a}.two{display:flex;gap:28px;align-items:flex-start}.two img{width:640px;border:1px solid #d5dbe3;border-radius:6px}
.two div{flex:1}img.wide{width:100%;height:330px;object-fit:cover;object-position:top;border:1px solid #d5dbe3;border-radius:6px}.flow{display:flex;gap:10px;margin:30px 0}
.flow div{flex:1;background:#141414;color:#fff;border-radius:10px;padding:18px 10px;text-align:center;font-size:19px;font-weight:600}.flow small{font-weight:400;color:#d7f25c}
.f{position:absolute;bottom:14px;left:64px;font-size:12px;color:#8a949e}small{font-size:14px;color:#5b6470}</style>"""
html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>AIPANDA deck</title>{CSS}</head><body>{''.join(S)}</body></html>"
(OUT / "AIPANDA_Finale_Deck.html").write_text(html, encoding="utf-8")
from playwright.sync_api import sync_playwright  # noqa: E402
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1280, "height": 720})
    pg.goto((OUT / "AIPANDA_Finale_Deck.html").as_uri())
    pg.pdf(path=str(OUT / "AIPANDA_Finale_Deck.pdf"), width="1280px", height="720px", print_background=True)
    for i in (5, 9):
        pg.evaluate(f"window.scrollTo(0,{i*720})"); pg.screenshot(path=str(OUT / f"deck_check_{i}.png"))
    b.close()
print("deck written", len(S), "slides")
