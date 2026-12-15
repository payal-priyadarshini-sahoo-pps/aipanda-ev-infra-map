"""Step 6: extras on top of the plan.

confidence label, carbon per rupee, nearest substation, possible host land (fuel stations,
bus stations), top-3 reasons per site, data provenance, field-check sample and summary.
Outputs: processed/sites.csv (updated), provenance.json, fieldcheck_sample.csv, fieldcheck_summary.json
"""
import json
from datetime import date

import numpy as np
import pandas as pd

from common import PROC, RAW, SEGMENTS, A, haversine_km, read_json, write_json


def osm_points(name):
    f = RAW / f"{name}.json"
    if not f.exists():
        return pd.DataFrame(columns=["name", "lat", "lon"])
    rows = []
    for e in json.loads(f.read_text(encoding="utf-8"))["elements"]:
        lat = e.get("lat") or e.get("center", {}).get("lat")
        lon = e.get("lon") or e.get("center", {}).get("lon")
        t = e.get("tags", {})
        if lat:
            rows.append(dict(name=t.get("name") or t.get("operator") or t.get("brand") or "", lat=lat, lon=lon,
                             voltage=t.get("voltage", "")))
    return pd.DataFrame(rows)


def nearest(s, pts):
    if pts.empty:
        return np.full(len(s), np.nan), [""] * len(s), np.zeros((len(s), 0))
    d = haversine_km(s.lat.values[:, None], s.lon.values[:, None], pts.lat.values[None, :], pts.lon.values[None, :])
    i = d.argmin(axis=1)
    return d.min(axis=1), pts.name.values[i], d


def fmt_inr(x):
    return f"Rs {x/1e5:,.1f} lakh" if abs(x) < 1e7 else f"Rs {x/1e7:,.2f} crore"


def reasons(r):
    out = []
    if r.kind == "corridor":
        out.append(f"Expressway point on {r['name'].split(' km')[0]}: nearest listed charger {r.nearest_charger_km:,.0f} km away (OSM/OCM)")
    else:
        out.append(f"About {r.evs_nearby_base:,.0f} EVs in the catchment; about {r.trusted_expected:,.1f} working public charger(s) expected within {r.radius_km:.0f} km "
                   f"({int(r.chargers_in_radius)} mapped + {r.official_expected:,.1f} from the official district count)")
    out.append(f"Public charging demand {r.demand_base:,.0f} kWh/day in 2026, unmet {r.gap_base:,.0f} kWh/day (model)")
    if r.cls == "Mandate":
        tip = f"; profitable without support from {int(r.tipping_year)}" if pd.notna(r.tipping_year) else "; not profitable before 2033"
        out.append(f"Operator NPV {fmt_inr(r.npv_base)}: needs {fmt_inr(r.vgf_base)} support{tip}")
    elif r.cls == "Market":
        out.append(f"Operator NPV {fmt_inr(r.npv_base)}: profitable, the private market can build it")
    else:
        out.append("Existing chargers already cover demand")
    return out


def main():
    s = pd.read_csv(PROC / "sites.csv")
    ch = pd.read_csv(PROC / "chargers.csv")
    meta = read_json("demand_meta.json")

    # confidence: scenario agreement x data quality
    trust_near = []
    for _, r in s.iterrows():
        d = haversine_km(r.lat, r.lon, ch.lat.values, ch.lon.values) if len(ch) else np.array([])
        near = ch.trust.values[d <= r.radius_km] if len(d) else np.array([])
        trust_near.append(near.mean() if len(near) else np.nan)
    s["data_trust"] = trust_near
    data_ok = meta["stock_source"] == "VAHAN"
    s["confidence"] = np.select(
        [(s.scenario_count == 3) & data_ok, s.scenario_count >= 2],
        ["High", "Medium"], "Low")

    # carbon: CO2 avoided per year by the energy a new hub delivers, split by segment shares
    co2 = np.zeros(len(s))
    tot = sum(s[f"d_{seg}_base"] for seg in SEGMENTS).replace(0, np.nan)
    for seg in SEGMENTS:
        share = (s[f"d_{seg}_base"] / tot).fillna(0)
        km = s.served_base * share / A(f"kwh_km_{seg}")
        co2 += 365 * km * (A(f"ice_co2_km_{seg}") - A(f"kwh_km_{seg}") * A("grid_ef"))
    s["co2_t_per_year"] = co2 / 1000
    life = A("station_life")
    s["co2_t_per_crore"] = np.where(s.vgf_base > 0, s.co2_t_per_year * life / (s.vgf_base / 1e7), np.nan)

    # grid and host land
    sub = osm_points("osm_substations")
    s["substation_km"], s["substation_name"], _ = nearest(s, sub)
    fuel, bus = osm_points("osm_fuel"), osm_points("osm_bus")
    s["fuel_km"], s["fuel_name"], dfu = nearest(s, fuel)
    s["bus_km"], s["bus_name"], _ = nearest(s, bus)
    s["fuel_within_2km"] = (dfu <= 2).sum(axis=1) if dfu.size else 0
    s["grid_flag"] = s.substation_km > 10

    # look-back: where do today's public chargers sit, compared with our Market / Mandate map?
    off_total = float(pd.read_csv(RAW / "official" / "up_district_pcs_2025.csv").pcs.sum())
    existing = s.official_expected + s.chargers_in_radius
    by_cls = existing.groupby(s.cls).sum()
    look = {"official_total": off_total,
            "share_in_market_or_covered": float((by_cls.get("Market", 0) + by_cls.get("Covered", 0)) / max(existing.sum(), 1)),
            "share_in_mandate": float(by_cls.get("Mandate", 0) / max(existing.sum(), 1)),
            "mandate_sites_without_working_charger": int(((s.cls == "Mandate") & (s.trusted_expected < 0.5)).sum()),
            "mandate_sites": int((s.cls == "Mandate").sum()),
            "fame2_up_approved": 937, "fame2_up_operational": 456,
            "fame2_source": "MHI Rajya Sabha USQ 3911 (27.03.2026)"}
    write_json("lookback.json", look)

    rs = s.apply(reasons, axis=1)
    for i in range(3):
        s[f"reason_{i+1}"] = rs.str[i]
    s.to_csv(PROC / "sites.csv", index=False)

    # field check: every mapped charger + named fuel stations in the biggest cities (tests the 49% working rate
    # used for official chargers placed at fuel stations). Call using the phone number on Google Maps.
    mapped = ch[["station_id", "name", "operator", "district", "lat", "lon", "trust", "trust_band"]].assign(kind="mapped charger")
    fuel_pts = osm_points("osm_fuel")
    fuel_pts = fuel_pts[fuel_pts.name.str.len() > 2]
    big = s[s.area == "metro"][["name", "lat", "lon", "district"]]
    near = haversine_km(fuel_pts.lat.values[:, None], fuel_pts.lon.values[:, None], big.lat.values[None, :], big.lon.values[None, :])
    fuel_pts = fuel_pts.assign(district=big.district.values[near.argmin(axis=1)])[near.min(axis=1) <= 10]
    fuel_pick = fuel_pts.groupby("district", group_keys=False).head(2).head(max(0, 30 - len(mapped)) + 4)
    fuel_pick = fuel_pick.assign(station_id=[f"FUEL-{i:03d}" for i in range(len(fuel_pick))], operator="",
                                 trust=A("official_station_trust"), trust_band="official (fuel station)",
                                 kind="fuel station - ask: working EV charger?")
    sample = pd.concat([mapped, fuel_pick[mapped.columns]], ignore_index=True)
    sample.assign(result="", charger_type_found="", method="", date_time="", notes="").to_csv(
        PROC / "fieldcheck_sample.csv", index=False)
    fc = RAW / "fieldcheck.csv"
    if fc.exists():
        f = pd.read_csv(fc)
        f = f[f.result.notna() & (f.result != "No answer")]
        summ = {band: {"n": int(len(g)), "working_pct": round(100 * (g.result == "Working").mean(), 1)}
                for band, g in f.groupby("trust_band")}
        write_json("fieldcheck_summary.json", {"bands": summ, "n_total": int(len(f)), "status": "measured"})
    else:
        write_json("fieldcheck_summary.json", {"status": "pending", "note": "Fill data/raw/fieldcheck.csv"})

    fetched = {}
    for n in ["osm_chargers", "osm_places", "osm_substations", "osm_fuel", "osm_bus", "osm_expressways"]:
        f = RAW / f"{n}.json"
        if f.exists():
            fetched[n] = json.loads(f.read_text(encoding="utf-8")).get("_fetched", "")
    prov = [
        {"layer": "Chargers (OpenStreetMap)", "source": "OpenStreetMap via Overpass API", "date": fetched.get("osm_chargers", ""), "licence": "ODbL", "type": "measured"},
        {"layer": "Chargers (Open Charge Map)", "source": "openchargemap.io API", "date": str(date.today()) if (RAW / 'ocm_chargers.json').exists() else "not yet added", "licence": "CC BY 4.0", "type": "measured"},
        {"layer": "Chargers (official district counts)", "source": "MoP data via MHI Rajya Sabha USQ 2319 (08.08.2025): 2,326 public chargers in UP by district; unmapped ones placed at OSM fuel stations of the district", "date": "2025-08-01", "licence": "Government of India", "type": "measured (count) / modelled (location)"},
        {"layer": "Charger reliability", "source": "MHI Rajya Sabha USQ 3911 (27.03.2026): UP FAME-II 456 operational of 937 approved = 49%", "date": "2026-03-01", "licence": "Government of India", "type": "measured"},
        {"layer": "Chargers (team lists)", "source": "Operator apps, collected by team", "date": "see files", "licence": "own collection", "type": "measured"},
        {"layer": "EV registrations", "source": "VAHAN dashboard (MoRTH)" if data_ok else "PROXY: state totals in assumptions.csv split by population and density", "date": "", "licence": "public", "type": "measured" if data_ok else "assumed"},
        {"layer": "District boundaries", "source": "geoBoundaries gbOpen IND ADM2", "date": "", "licence": "ODbL 1.0", "type": "measured"},
        {"layer": "District population", "source": "Census 2011 (via Wikipedia list of UP districts)", "date": "2011", "licence": "CC BY-SA", "type": "measured"},
        {"layer": "Towns and cities", "source": "OpenStreetMap place=city/town", "date": fetched.get("osm_places", ""), "licence": "ODbL", "type": "measured"},
        {"layer": "Expressways", "source": "OpenStreetMap highway=motorway", "date": fetched.get("osm_expressways", ""), "licence": "ODbL", "type": "measured"},
        {"layer": "Substations", "source": "OpenStreetMap power=substation", "date": fetched.get("osm_substations", ""), "licence": "ODbL", "type": "measured"},
        {"layer": "Fuel / bus stations", "source": "OpenStreetMap", "date": fetched.get("osm_fuel", ""), "licence": "ODbL", "type": "measured"},
        {"layer": "Demand, profit, subsidy, tipping year", "source": "Our model (pipeline p2-p5)", "date": str(date.today()), "licence": "own", "type": "modelled"},
        {"layer": "Costs, tariffs, usage, growth", "source": "config/assumptions.csv (each row has a source column)", "date": "", "licence": "", "type": "assumed"},
    ]
    write_json("provenance.json", prov)
    print(f"extras: confidence {s.confidence.value_counts().to_dict()}, grid flags {int(s.grid_flag.sum())}, "
          f"field-check sample {len(sample)} stations")


if __name__ == "__main__":
    main()
