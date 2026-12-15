"""Step 10: charger requirement estimates (official deliverable) for districts, cities/towns and expressways.

For each site, year (2026, 2027, 2030) and demand scenario:
  unmet energy  gap(y) = max(0, public demand(y) - usable existing supply)      [supply frozen at today's level]
  requirement   standard-hub equivalents = ceil(gap / 900 kWh/day)              [physical capacity, not a funding claim]
Requirements are split by who should meet them (class in the base year of the scenario):
  Market sites -> private operators (invite bids); Mandate sites -> public support; Covered / Low demand -> none now.
Plug mix: slow AC (e-2W, e-3W) vs fast DC (e-cars, expressways) energy share.
EVs outside every candidate town (rural / dispersed) are reported per district and are not turned into hubs.
Outputs: requirements_district.csv, requirements_sites.csv, requirements_corridor.csv, requirements_summary.json
"""
import numpy as np
import pandas as pd

from common import PROC, SCENARIOS, A, write_json

YEARS = {2026: "gap", 2027: "gap2027", 2030: "gap2030"}


def main():
    s = pd.read_csv(PROC / "sites.csv")
    K = A("station_capacity_kwh_day")
    rows = []
    for sc in SCENARIOS:
        for y, col in YEARS.items():
            g = s[f"{col}_{sc}"]
            rows.append(pd.DataFrame({
                "site_id": s.site_id, "name": s.name, "district": s.district, "kind": s.kind, "area": s.area,
                "scenario": sc, "year": y, "class": s[f"cls_{sc}"],
                "demand_kwh_day": s[{2026: f"demand_{sc}", 2027: f"demand2027_{sc}", 2030: f"demand2030_{sc}"}[y]],
                "supply_kwh_day": s.supply_kwh_day, "gap_kwh_day": g, "hub_equivalents": np.ceil(g / K).astype(int),
                "ac_share_2026": (s[f"demand_ac_{sc}"] / s[f"demand_{sc}"].replace(0, np.nan)).fillna(0)}))
    r = pd.concat(rows, ignore_index=True)
    r["met_by"] = r["class"].map({"Market": "Private (invite bids)", "Mandate": "Public support needed"}).fillna("None now")
    r.to_csv(PROC / "requirements_sites.csv", index=False)

    split = pd.read_csv(PROC / "district_ev_split.csv").set_index("district")
    dist = (r.groupby(["district", "scenario", "year"])
              .apply(lambda g: pd.Series({
                  "demand_mwh_day": g.demand_kwh_day.sum() / 1000, "gap_mwh_day": g.gap_kwh_day.sum() / 1000,
                  "hubs_total": int(g.hub_equivalents.sum()),
                  "hubs_private": int(g.loc[g["class"] == "Market", "hub_equivalents"].sum()),
                  "hubs_public_support": int(g.loc[g["class"] == "Mandate", "hub_equivalents"].sum()),
                  "sites_needing_capacity": int((g.hub_equivalents > 0).sum()),
                  "ac_energy_share": float((g.demand_kwh_day * g.ac_share_2026).sum() / max(g.demand_kwh_day.sum(), 1e-9))}),
                     include_groups=False)
              .reset_index())
    dist["evs_rural_dispersed_2025"] = dist.district.map(split.evs_rural_dispersed)
    dist.to_csv(PROC / "requirements_district.csv", index=False)

    cor = r[r.kind == "corridor"].assign(corridor=lambda x: x.name.str.replace(r" km \d+", "", regex=True))
    cor = cor.groupby(["corridor", "scenario", "year"]).agg(points=("site_id", "count"),
                                                             points_needing_capacity=("hub_equivalents", lambda x: int((x > 0).sum())),
                                                             hubs=("hub_equivalents", "sum"),
                                                             gap_mwh_day=("gap_kwh_day", lambda x: x.sum() / 1000)).reset_index()
    cor.to_csv(PROC / "requirements_corridor.csv", index=False)

    summ = {}
    for (sc, y), g in r.groupby(["scenario", "year"]):
        summ.setdefault(sc, {})[str(y)] = dict(
            demand_mwh_day=float(g.demand_kwh_day.sum() / 1000), gap_mwh_day=float(g.gap_kwh_day.sum() / 1000),
            hubs_total=int(g.hub_equivalents.sum()),
            hubs_private=int(g.loc[g["class"] == "Market", "hub_equivalents"].sum()),
            hubs_public_support=int(g.loc[g["class"] == "Mandate", "hub_equivalents"].sum()))
    write_json("requirements_summary.json", {"by_scenario_year": summ, "hub_kwh_day": K,
                                             "note": "Hub equivalents of 900 kWh/day (2 x 60 kW DC + 6 x 3.3 kW AC). Existing "
                                                     "supply held at today's level. Physical need, not a funding commitment."})
    b = summ["base"]
    print("requirements (base): " + "; ".join(f"{y}: {v['hubs_total']} hub-equivalents "
                                              f"({v['hubs_private']} private, {v['hubs_public_support']} public-support), "
                                              f"gap {v['gap_mwh_day']:.0f} MWh/day" for y, v in b.items()))


if __name__ == "__main__":
    main()
