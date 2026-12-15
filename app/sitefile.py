"""One-page printable site file (HTML) for a recommended site."""
import html
from datetime import date

import pandas as pd


def _inr(x):
    if pd.isna(x):
        return "-"
    return f"&#8377; {x/1e5:,.1f} lakh" if abs(x) < 1e7 else f"&#8377; {x/1e7:,.2f} crore"


def _yr(x):
    return "after 2032" if pd.isna(x) else str(int(x))


def _txt(x, default="unnamed"):
    return default if (x is None or (isinstance(x, float) and pd.isna(x)) or str(x).strip() in ("", "nan")) else str(x)


def site_file_html(r, scenario, data_source):
    e = html.escape
    cls_colour = {"Market": "#3b6fd9", "Mandate": "#f08c00", "Covered": "#a3adbb"}.get(r.cls, "#333")
    action = {"Fund": "Fund through public support (VGF)", "Enable": "Enable private build (permits, land, grid)",
              "Not now": "Not in the current plan"}.get(r.get(f"action_{scenario}", ""), "")
    tip = (f"{_yr(r.tipping_year)} &middot; optimistic scenario: {_yr(r.tipping_high)} &middot; pessimistic: {_yr(r.tipping_low)}"
           if r.cls == "Mandate" else "Already profitable" if r.cls == "Market" else "Not applicable")
    rows = [
        ("Location", f"{e(str(r['name']))}, {e(str(r.district))} district &middot; {r.lat:.5f}, {r.lon:.5f} "
                     f"&middot; <a href='https://www.openstreetmap.org/?mlat={r.lat:.5f}&mlon={r.lon:.5f}#map=14/{r.lat:.5f}/{r.lon:.5f}'>map</a>"),
        ("Area type", f"{e(str(r.area)).title()}{' (Aspirational District)' if r.aspirational else ''}"),
        ("Recommended station", "Standard hub: 2 &times; 60 kW DC (cars) + 6 &times; 3.3 kW AC (scooters, e-rickshaws)"),
        ("Public charging demand (2026)", f"{r.demand_base:,.0f} kWh/day &middot; unmet {r.gap_base:,.0f} kWh/day &middot; 2030: {r.demand2030_base:,.0f} kWh/day"),
        ("Expected use of a new hub", f"{r.served_base:,.0f} kWh/day in its first full year"),
        ("EV owners gaining first nearby access", f"{r.new_access_evs:,.0f}"),
        ("Existing chargers in catchment", f"{int(r.chargers_in_radius)} listed, {int(r.trusted_in_radius)} trusted, within {r.radius_km:.0f} km"),
        ("Operator profit (NPV, 10 yrs)", _inr(r.npv_base)),
        ("Class", f"<b style='color:{cls_colour}'>{e(str(r.cls))}</b>"),
        ("Public support needed (VGF)", _inr(r.vgf_base) if r.cls == "Mandate" else "None"),
        ("Reverse-auction ceiling", _inr(r.vgf_ceiling) if r.cls == "Mandate" else "Not applicable"),
        ("Profitable without support from", tip),
        ("Scenario check", f"Recommended in {int(r.scenario_count)} of 3 scenarios &middot; {e(_txt(r.group, '-'))} &middot; confidence {e(str(r.confidence))}"),
        ("Nearest substation", f"{e(_txt(r.substation_name))} &middot; {r.substation_km:,.1f} km"
                               f"{' &middot; <b>check grid capacity with discom first</b>' if r.grid_flag else ''}"),
        ("Possible host sites nearby", f"Fuel station: {e(_txt(r.fuel_name))} ({r.fuel_km:,.1f} km) &middot; "
                                       f"Bus station: {e(_txt(r.bus_name))} ({r.bus_km:,.1f} km)"),
        ("Carbon", f"{r.co2_t_per_year:,.0f} t CO<sub>2</sub> avoided per year"
                   + (f" &middot; {r.co2_t_per_crore:,.0f} t per &#8377; crore of support" if pd.notna(r.co2_t_per_crore) else "")),
    ]
    trs = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in rows)
    why = "".join(f"<li>{e(str(r[f'reason_{i}']))}</li>" for i in (1, 2, 3) if isinstance(r.get(f"reason_{i}"), str))
    kpis = [("Demand 2026", f"{r.demand_base:,.0f} kWh/day"),
            ("Support needed", _inr(r.vgf_base) if r.cls == "Mandate" else "None"),
            ("Profitable from", "Now" if r.cls == "Market" else _yr(r.tipping_year) if r.cls == "Mandate" else "&ndash;"),
            ("Confidence", f"{e(str(r.confidence))} &middot; {int(r.scenario_count)}/3")]
    strip = "".join(f"<div><small>{k}</small><b>{v}</b></div>" for k, v in kpis)
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>Site file {e(str(r.site_id))}</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
 @page {{ size: A4; margin: 12mm; }}
 * {{ box-sizing: border-box; }}
 body {{ font-family: Inter, 'Segoe UI', Arial, sans-serif; color:#0f172a; font-size: 10pt; margin: 0; padding: 22px 26px; background:#fff; }}
 .top {{ display:flex; justify-content:space-between; align-items:center; font-size:8pt; letter-spacing:.12em; text-transform:uppercase;
        color:#64748b; font-weight:700; padding-bottom:10px; border-bottom:1px solid #e6e9ef; }}
 .top .brand {{ color:#0f9d74; }}
 h1 {{ margin: 16px 0 4px; font-size: 22pt; font-weight:800; letter-spacing:-.02em; }}
 .sub {{ color:#64748b; margin-bottom: 14px; display:flex; gap:10px; align-items:center; flex-wrap:wrap; }}
 .badge {{ display:inline-block; color:#fff; background:{cls_colour}; padding:3px 11px; border-radius:99px; font-weight:700; font-size:9pt; }}
 .act {{ color:#0f172a; font-weight:600; }}
 .strip {{ display:grid; grid-template-columns: repeat(4, 1fr); gap:8px; margin: 4px 0 14px; }}
 .strip div {{ background:#f6f7f9; border-radius:10px; padding:9px 11px; }}
 .strip small {{ display:block; color:#64748b; font-size:7.5pt; text-transform:uppercase; letter-spacing:.06em; font-weight:600; }}
 .strip b {{ display:block; font-size:12.5pt; font-weight:800; margin-top:2px; }}
 .why {{ background:#ecf8f3; border-radius: 10px; padding: 10px 14px; margin-bottom: 12px; }}
 .why b {{ color:#0b6e52; }}
 .why ol {{ margin: 6px 0 0; padding-left: 18px; }} .why li {{ margin: 2px 0; }}
 table {{ width:100%; border-collapse: collapse; }}
 th, td {{ padding: 7px 4px; text-align:left; vertical-align: top; border-bottom: 1px solid #eef0f3; }}
 th {{ color:#64748b; width: 34%; font-weight:500; }}
 a {{ color:#0f9d74; }}
 .foot {{ color:#64748b; font-size: 7.5pt; margin-top:14px; padding-top:8px; border-top:1px solid #e6e9ef; line-height:1.5; }}
</style></head><body>
<div class='top'><span class='brand'>&#9889; EV Infra Map &middot; Site file</span><span>Draft for planning &middot; {e(str(r.site_id))}</span></div>
<h1>{e(str(r['name']))}</h1>
<div class='sub'>{e(str(r.district))} district, Uttar Pradesh <span class='badge'>{e(str(r.cls))}</span> <span class='act'>{action}</span></div>
<div class='strip'>{strip}</div>
<div class='why'><b>Why this site</b><ol>{why}</ol></div>
<table>{trs}</table>
<div class='foot'>Generated {date.today()} &middot; scenario: {e(scenario)} &middot; EV data: {e(data_source)} &middot;
Model outputs for decision support; verify land, grid connection and costs on site before tendering.
Sources: OpenStreetMap, Open Charge Map, VAHAN, Census 2011, team assumptions (see Data &amp; methods). Team AIPANDA.</div>
</body></html>"""
