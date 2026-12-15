"""Step 6: evidence badges, carbon, grid and host land, the look-back diagnostic and data provenance.

Evidence is kept in separate badges (GPT review): local charger evidence, population evidence, EV-data evidence,
grid distance. Model stability (P(Market)) and the verify-first flag are added by steps 8 and 9.
Outputs: processed/sites.csv (updated), lookback.json, provenance.json
"""
import json

import numpy as np
import pandas as pd

from common import PROC, RAW, SCENARIOS, SEGMENTS, A, haversine_km, read_json, write_json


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


def main():
    s = pd.read_csv(PROC / "sites.csv")
    meta = read_json("demand_meta.json")
    vahan = meta["stock_source"] == "VAHAN"

    # ---- evidence badges (kept separate on purpose)
    s["ev_local_chargers"] = np.select(
        [s.chargers_in_radius > 0, s.official_expected > 0.05],
        ["Mapped public charger in reach", "Official district count only (location modelled)"], "No charger evidence in reach")
    s["ev_population"] = np.where(s.kind == "corridor", "Expressway point (traffic assumption)",
                                  np.where(s.pop_source == "OSM", "OSM population tag", "Default population (no reliable tag)"))
    s["ev_vehicles"] = "VAHAN by district" if vahan else "State total (VAHAN-based) split by population (estimate)"

    # ---- carbon per scenario: potential operational CO2 savings if the energy displaces petrol/diesel/CNG km
    for sc in SCENARIOS:
        tot = sum(s[f"d_{seg}_{sc}"] for seg in SEGMENTS).replace(0, np.nan)
        co2 = np.zeros(len(s))
        for seg in SEGMENTS:
            km = s[f"served_{sc}"] * (s[f"d_{seg}_{sc}"] / tot).fillna(0) / A(f"kwh_km_{seg}")
            co2 += 365 * km * (A(f"ice_co2_km_{seg}") - A(f"kwh_km_{seg}") * A("grid_ef"))
        s[f"co2_t_year_{sc}"] = co2 / 1000

    # ---- grid and host land
    sub = osm_points("osm_substations")
    s["substation_km"], s["substation_name"], _ = nearest(s, sub)
    fuel, bus = osm_points("osm_fuel"), osm_points("osm_bus")
    s["fuel_km"], s["fuel_name"], dfu = nearest(s, fuel)
    s["bus_km"], s["bus_name"], _ = nearest(s, bus)
    s["fuel_within_2km"] = (dfu <= 2).sum(axis=1) if dfu.size else 0
    s["grid_flag"] = s.substation_km > 10

    # ---- look-back (INTERNAL DIAGNOSTIC, not validation): where do today's public chargers sit relative to our classes?
    # Every station is counted once: mapped stations and the official residual are shared between overlapping
    # catchments (step 3) and those outside every catchment are reported separately.
    sm = read_json("supply_meta.json")
    owned = s.mapped_station_share + s.official_capacity_share
    by_cls = owned.groupby(s.cls_base).sum()
    total = float(sm["official_total"])
    outside = total - float(owned.sum())
    look = {
        "denominator": "official public stations in UP (2,326); each counted once",
        "official_total": total,
        "in_market_sites": float(by_cls.get("Market", 0)), "in_covered_sites": float(by_cls.get("Covered", 0)),
        "in_mandate_sites": float(by_cls.get("Mandate", 0)), "in_low_demand_sites": float(by_cls.get("Low demand", 0)),
        "outside_candidate_catchments": outside,
        "mandate_sites_without_working_charger": int(((s.cls_base == "Mandate") & (s.trusted_expected < 0.5)).sum()),
        "mandate_sites": int((s.cls_base == "Mandate").sum()),
        "fame2_up_approved": 937, "fame2_up_operational": 456,
        "fame2_statement": "456 of 937 approved FAME-II chargers in UP were reported operational (MHI, Rajya Sabha USQ 3911, data as on 1 Mar 2026). "
                           "This is a programme statistic, not an uptime measure of all stations.",
        "caveat": "Model-dependent: existing supply also helps decide the class, so this is a diagnostic, not independent validation.",
    }
    write_json("lookback.json", look)
    s.to_csv(PROC / "sites.csv", index=False)

    fetched = {}
    for n in ["osm_chargers", "osm_places", "osm_substations", "osm_fuel", "osm_bus", "osm_expressways"]:
        f = RAW / f"{n}.json"
        if f.exists():
            fetched[n] = json.loads(f.read_text(encoding="utf-8")).get("_fetched", "")
    prov = [
        {"layer": "Public chargers - district counts (UP)", "source": "BEE/MoP data in MHI Rajya Sabha USQ 2319 (08.08.2025), Annexure B: 2,326 PCS by district, as on 01.08.2025", "date": "2025-08-01", "licence": "Government of India", "type": "measured (count)"},
        {"layer": "Public chargers - state counts (India)", "source": "MoRTH Lok Sabha USQ 3172 (07.08.2025), Annexure II: 29,277 PCS by state/UT, as on 01.08.2025 (BEE)", "date": "2025-08-01", "licence": "Government of India", "type": "measured (count)"},
        {"layer": "EV registrations by state (India)", "source": "MoRTH Lok Sabha USQ 3172 (07.08.2025), Annexure I: EVs registered in 2023 and 2024 (VAHAN; Telangana not on VAHAN)", "date": "2025-08-07", "licence": "Government of India", "type": "measured (annual flow)"},
        {"layer": "Fast / slow split", "source": "MHI Lok Sabha USQ 2567: 29,151 EVCS installed in 5 years, 8,805 fast / 20,346 slow; UP 2,316 (540 fast / 1,776 slow)", "date": "2025-12", "licence": "Government of India", "type": "measured"},
        {"layer": "FAME-II operational rate (UP)", "source": "MHI Rajya Sabha USQ 3911 (27.03.2026): 456 operational of 937 approved", "date": "2026-03-01", "licence": "Government of India", "type": "measured (programme)"},
        {"layer": "OMC charger installations", "source": "MHI Rajya Sabha USQ 3910 (27.03.2026), Annexure: oil-company EVPCS by state and year", "date": "2026-03-01", "licence": "Government of India", "type": "measured"},
        {"layer": "Charger locations (OpenStreetMap)", "source": "OpenStreetMap via Overpass API", "date": fetched.get("osm_chargers", ""), "licence": "ODbL", "type": "measured (sample)"},
        {"layer": "Charger locations (Open Charge Map)", "source": "Open Charge Map export (github.com/openchargemap/ocm-export), India folder", "date": "2026-04-22", "licence": "per data provider (see reference data)", "type": "measured (sample)"},
        {"layer": "EV stock UP (state totals)", "source": "Down To Earth 'India on e-wheels' (Aug 2026, citing VAHAN) and AutocarPro VAHAN-based sales (CY2024); back-cast to 2025", "date": "2026-08", "licence": "press (cited)", "type": "derived"},
        {"layer": "EV stock by district", "source": "VAHAN by district" if vahan else "ESTIMATE: state totals split by population and density (VAHAN district data pending)", "date": "", "licence": "", "type": "measured" if vahan else "estimated"},
        {"layer": "District boundaries", "source": "geoBoundaries gbOpen IND ADM1/ADM2", "date": "", "licence": "ODbL 1.0", "type": "measured"},
        {"layer": "District population", "source": "Census 2011 (via Wikipedia list of UP districts)", "date": "2011", "licence": "CC BY-SA", "type": "measured"},
        {"layer": "Towns and cities", "source": "OpenStreetMap place=city/town (placeholder population tags replaced by defaults and flagged)", "date": fetched.get("osm_places", ""), "licence": "ODbL", "type": "measured"},
        {"layer": "Expressways", "source": "OpenStreetMap highway=motorway", "date": fetched.get("osm_expressways", ""), "licence": "ODbL", "type": "measured"},
        {"layer": "Substations, fuel and bus stations", "source": "OpenStreetMap", "date": fetched.get("osm_substations", ""), "licence": "ODbL", "type": "measured (incomplete)"},
        {"layer": "Demand, viability, shortfall, plans", "source": "Our model (pipeline steps 2-10)", "date": "", "licence": "own", "type": "modelled"},
        {"layer": "Costs, tariffs, usage, growth", "source": "config/assumptions.csv (each row: low/base/high, source, note)", "date": "", "licence": "", "type": "assumed"},
    ]
    write_json("provenance.json", prov)
    print(f"extras: grid flags {int(s.grid_flag.sum())}; local evidence {s.ev_local_chargers.value_counts().to_dict()}; "
          f"look-back: of {total:,.0f} official stations, {look['in_market_sites']:.0f} in Market, {look['in_covered_sites']:.0f} Covered, "
          f"{look['in_mandate_sites']:.0f} Mandate sites, {outside:.0f} outside all candidate catchments")


if __name__ == "__main__":
    main()
