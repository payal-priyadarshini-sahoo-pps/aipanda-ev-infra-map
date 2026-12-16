"""One-page printable site file (HTML).

Every scenario-dependent number comes from the resolved plan row `v` (plan.plan_view) for the ACTIVE scenario and
plan, so the site file always agrees with the map, the planner table and the CSV export.
"""
import html
from datetime import date

import pandas as pd

ACTION_TEXT = {
    "Fund": "Fund through public support (reverse auction, ceiling = shortfall below)",
    "Invite": "Invite private bids: profitable without subsidy (help with land, permits, grid)",
    "Not now": "Needs support, but not within this budget",
    "Redesign": "Shortfall exceeds the build cost: redesign the site or defer (not a capital-grant case)",
    "Excluded": "Excluded by the officer (see reason)",
    "Covered": "Already served by existing public chargers",
    "Low demand": "No charger in reach, but demand is too low for a station now",
}
CLS_COLOUR = {"Market": "#3f5fbf", "Mandate": "#f26b1d", "Covered": "#9a9ea6", "Low demand": "#c3c7cd"}
SC_NAME = {"low": "low demand", "base": "base", "high": "high demand"}


def _inr(x):
    if x is None or pd.isna(x):
        return "-"
    return f"&#8377; {x/1e5:,.1f} lakh" if abs(x) < 1e7 else f"&#8377; {x/1e7:,.2f} crore"


def _yr(x):
    return "none by 2032" if pd.isna(x) else str(int(x))


def _txt(x, default="unnamed"):
    return default if (x is None or (isinstance(x, float) and pd.isna(x)) or str(x).strip() in ("", "nan")) else str(x)


def reasons(r, v, sc):
    """Three plain-language reasons for the ACTIVE scenario (shared by site file and map popups)."""
    out = []
    if r["kind"] == "corridor":
        out.append(f"Expressway point: nearest listed public charger {r['nearest_charger_km']:,.0f} km away; "
                   f"about {r['trusted_expected']:.1f} working public charger(s) expected within {r['radius_km']:.0f} km")
    else:
        out.append(f"About {r['evs_nearby_base']:,.0f} EVs in this town (estimate); about {r['trusted_expected']:.1f} working public "
                   f"charger(s) expected within {r['radius_km']:.0f} km ({int(r['chargers_in_radius'])} mapped, "
                   f"{r['official_expected']:.1f} from the official district count)")
    out.append(f"Public charging demand {v['demand']:,.0f} kWh/day in 2026 ({SC_NAME[sc]} scenario), "
               f"unmet {v['gap']:,.0f} kWh/day after today's supply")
    if v["cls"] == "Mandate":
        out.append(f"Operator NPV {_inr(v['npv'])} with the {'neighbourhood point' if v['design'] == 'small' else 'standard hub'}: "
                   f"shortfall {_inr(v['shortfall'])}; first viable opening year without support: {_yr(v['first_viable'])}")
    elif v["cls"] == "Market":
        out.append(f"Operator NPV {_inr(v['npv'])}: profitable without subsidy, so a private operator can be invited")
    elif v["cls"] == "Covered":
        out.append("Unmet demand is below the threshold for a new station: existing chargers serve it")
    else:
        out.append("Demand is below the minimum for a station now: revisit when EV numbers grow")
    return [x.replace("&#8377; ", "Rs ").replace("&#8377;", "Rs ") for x in out]


def site_file_html(r, v, plan, data_source, build_id=""):
    """r = full site record (sites.csv row), v = resolved plan row for this site, plan = plan dict."""
    e = html.escape
    sc = plan["sc"]
    colour = CLS_COLOUR.get(v["cls"], "#333")
    tips = " &middot; ".join(f"{SC_NAME[k]}: {_yr(r[f'first_viable_{k}']) if r[f'cls_{k}'] == 'Mandate' else ('now' if r[f'cls_{k}'] == 'Market' else 'n/a')}"
                             for k in ("low", "base", "high"))
    design = ("Neighbourhood point: 1 &times; 30 kW DC + 4 &times; 3.3 kW AC (about 240 kWh/day)" if v["design"] == "small"
              else "Standard hub: 2 &times; 60 kW DC + 6 &times; 3.3 kW AC (about 900 kWh/day)")
    alt = "" if pd.isna(r[f"npv_small_{sc}"]) else (f" &middot; NPV of the other design: "
                                                    f"{_inr(r[f'npv_standard_{sc}'] if v['design'] == 'small' else r[f'npv_small_{sc}'])}")
    ac_share = v["demand"] and (r[f"demand_ac_{sc}"] / v["demand"])
    support = (_inr(v["support_allocated"]) + f" ({e(v['cost_basis'])})") if v["action"] == "Fund" else "None in this plan"
    rows = [
        ("Location", f"{e(str(r['name']))}, {e(str(r['district']))} district &middot; {r['lat']:.5f}, {r['lon']:.5f} &middot; "
                     f"<a href='https://www.openstreetmap.org/?mlat={r['lat']:.5f}&mlon={r['lon']:.5f}#map=14/{r['lat']:.5f}/{r['lon']:.5f}'>map</a>"),
        ("Area type", f"{e(str(r['area'])).title()}{' &middot; Aspirational District' if r['aspirational'] else ''}"),
        ("Station design (best business case)", design),
        ("Public charging demand", f"2026: {v['demand']:,.0f} kWh/day &middot; 2030: {v['demand2030']:,.0f} kWh/day &middot; "
                                   f"slow-AC (2W/3W) share {100 * (ac_share or 0):.0f}%"),
        ("Unmet demand 2026", f"{v['gap']:,.0f} kWh/day (existing usable supply {r['supply_kwh_day']:,.0f} kWh/day)"),
        ("Energy a new station would sell", f"{v['served']:,.0f} kWh/day in 2028 (third year, full use)"),
        ("EV owners gaining first nearby access", f"{v['new_access']:,.0f}"),
        ("Existing public chargers in reach", f"{int(r['chargers_in_radius'])} mapped + {r['official_expected']:.1f} from the official "
                                              f"district count (location modelled) &middot; {r['trusted_expected']:.1f} expected working "
                                              f"&middot; radius {r['radius_km']:.0f} km"),
        ("Operator NPV (10 years)", _inr(v["npv"]) + alt),
        ("Class", f"<b style='color:{colour}'>{e(str(v['cls']))}</b>"),
        ("Shortfall (support to break even)", "None" if v["shortfall"] <= 0 else
         f"{_inr(v['shortfall'])} &middot; capital part {_inr(v['capital_support'])}"
         + (f" &middot; <b>operating part {_inr(v['operating_gap'])}: not a capital-grant case</b>" if v["operating_gap"] > 0 else "")),
        ("Support allocated in this plan", support),
        ("First viable opening year without support", tips),
        ("Scenario check (default settings)", f"Recommended in {int(r['scenario_count'])} of 3 demand scenarios &middot; "
                                              f"{e(_txt(r['group'], 'not recommended'))}"),
        ("Joint uncertainty test (400 draws)", f"P(Market) {r['p_market']:.0%} &middot; P(Mandate) {r['p_mandate']:.0%} &middot; "
                                               f"P(not needed) {r['p_notneeded']:.0%} &middot; shortfall P10-P90 "
                                               f"{_inr(r['short_p10'])} - {_inr(r['short_p90'])} &middot; <b>{e(str(r['stability']))}</b>"),
        ("Evidence", f"Chargers: {e(str(r['ev_local_chargers']))} &middot; Population: {e(str(r['ev_population']))} "
                     f"({e(_txt(r.get('pop_note'), ''))}) &middot; EVs: {e(str(r['ev_vehicles']))}"),
        ("Verify first", (f"<b>{e(str(r['verify_level']))} priority</b>: {e(str(r['verify_reasons']))}" if r["verify_first"]
                          else "No test changed this recommendation")),
        ("Nearest substation", f"{e(_txt(r['substation_name']))} &middot; {r['substation_km']:,.1f} km"
                               f"{' &middot; <b>more than 10 km: ask the DISCOM about connection first</b>' if r['grid_flag'] else ''}"),
        ("Possible host sites", f"Fuel station: {e(_txt(r['fuel_name']))} ({r['fuel_km']:,.1f} km) &middot; "
                                f"Bus station: {e(_txt(r['bus_name']))} ({r['bus_km']:,.1f} km)"),
        ("Potential CO<sub>2</sub> saving", f"{r[f'co2_t_year_{sc}']:,.0f} t/year if the energy replaces petrol, diesel or CNG km "
                                            f"(upper bound: some users switch from other chargers)"),
    ]
    trs = "".join(f"<tr><th>{k}</th><td>{val}</td></tr>" for k, val in rows)
    kpis = [("Demand 2026", f"{v['demand']:,.0f} kWh/day"),
            ("Support needed", _inr(v["shortfall"]) if v["cls"] == "Mandate" else "None"),
            ("Viable without support", "Now" if v["cls"] == "Market" else _yr(v["first_viable"]) if v["cls"] == "Mandate" else "&ndash;"),
            ("Stability (400 draws)", f"{e(str(r['stability']))} &middot; {int(r['scenario_count'])}/3")]
    strip = "".join(f"<div><small>{k}</small><b>{val}</b></div>" for k, val in kpis)
    why = "".join(f"<li>{e(x)}</li>" for x in reasons(r, v, sc))
    excl = ""
    if v["action"] == "Excluded":
        excl = f"<div class='warn'><b>Excluded by officer.</b> {e(plan.get('reasons', {}).get(r['site_id'], ''))}</div>"
    settings = (f"budget &#8377;{plan['budget']/1e7:g} crore &middot; {SC_NAME[sc]} scenario &middot; cost basis: {e(v['cost_basis'])} "
                f"&middot; expressway gap &le; {plan['max_gap_km']} km &middot; capital-only rule {'on' if plan['capital_only'] else 'off'}")
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>Site file {e(str(r['site_id']))}</title>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
 @page {{ size: A4; margin: 12mm; }}
 * {{ box-sizing: border-box; }}
 body {{ font-family: Manrope, 'Segoe UI', Arial, sans-serif; color:#0f172a; font-size: 9.6pt; margin: 0; padding: 22px 26px; background:#fff; }}
 .top {{ display:flex; justify-content:space-between; align-items:center; font-size:8.5pt; color:#64748b; font-weight:700; padding-bottom:10px; border-bottom:1px solid #e6e9ef; }}
 .top .brand {{ color:#141414; }}
 h1 {{ margin: 16px 0 4px; font-size: 22pt; font-weight:800; letter-spacing:-.02em; }}
 .sub {{ color:#64748b; margin-bottom: 14px; display:flex; gap:10px; align-items:center; flex-wrap:wrap; }}
 .badge {{ display:inline-block; color:#fff; background:{colour}; padding:3px 11px; border-radius:99px; font-weight:700; font-size:9pt; }}
 .act {{ color:#0f172a; font-weight:600; }}
 .strip {{ display:grid; grid-template-columns: repeat(4, 1fr); gap:8px; margin: 4px 0 14px; }}
 .strip div {{ background:#f6f7f9; border-radius:10px; padding:9px 11px; }}
 .strip small {{ display:block; color:#64748b; font-size:8pt; font-weight:500; }}
 .strip b {{ display:block; font-size:12.5pt; font-weight:800; margin-top:2px; }}
 .why {{ background:#f3f4f5; border-radius: 10px; padding: 10px 14px; margin-bottom: 12px; }}
 .why ol {{ margin: 6px 0 0; padding-left: 18px; }} .why li {{ margin: 2px 0; }}
 .warn {{ background:#fff3e6; border-radius:10px; padding: 8px 12px; margin:6px 0; }}
 table {{ width:100%; border-collapse: collapse; }}
 th, td {{ padding: 6px 4px; text-align:left; vertical-align: top; border-bottom: 1px solid #eef0f3; }}
 th {{ color:#64748b; width: 30%; font-weight:500; }}
 a {{ color:#141414; }}
 .foot {{ color:#64748b; font-size: 7.5pt; margin-top:14px; padding-top:8px; border-top:1px solid #e6e9ef; line-height:1.5; }}
</style></head><body>
<div class='top'><span class='brand'>EV Infra Map &middot; Site file</span><span>Screening recommendation &middot; {e(str(r['site_id']))}</span></div>
<h1>{e(str(r['name']))}</h1>
<div class='sub'>{e(str(r['district']))} district, Uttar Pradesh <span class='badge'>{e(str(v['cls']))}</span>
<span class='act'>{ACTION_TEXT.get(v['action'], '')}</span></div>
<div class='strip'>{strip}</div>
{excl}
<div class='why'><b>Why</b><ol>{why}</ol></div>
<table>{trs}</table>
<div class='foot'>Generated {date.today()} &middot; {settings} &middot; EV data: {e(data_source)} &middot; data build {e(build_id)}.<br>
Screening output for decision support, not a funding award: verify land, grid connection, equipment quotes and actual local
charging use before tendering. Sources: BEE/MoP and MoRTH replies to Parliament, OpenStreetMap, Open Charge Map, Census 2011,
assumptions listed in Data &amp; methods. Team AIPANDA.</div>
</body></html>"""
