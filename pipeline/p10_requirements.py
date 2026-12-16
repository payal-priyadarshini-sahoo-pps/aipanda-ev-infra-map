"""Step 10: charger requirement estimates (official deliverable) for districts, cities/towns and expressways.

For each site, year (2026, 2027, 2030) and demand scenario:
  unmet energy  gap(y) = max(0, public demand(y) - usable existing supply)      [supply frozen at today's level]
  requirement   standard-hub equivalents = ceil(gap / 900 kWh/day)              [physical capacity, not a funding claim]
Requirements are split by who should meet them (class in the base year of the scenario):
  Market sites -> private operators (invite bids); Mandate sites -> public support; Covered / Low demand -> none now.
Plug mix: slow AC (e-2W, e-3W) vs fast DC (e-cars, expressways) energy share.
EVs outside every candidate town (rural / dispersed) are reported per district and are not turned into hubs.
Charger counts by type (requirements_types.csv, requirements_types.json): the unmet energy of every site is split by
vehicle segment (share of that year's segment demand) and turned into physical chargers at the SAME per-charger
throughput the standard hub assumes (hub AC pool / 6 points, DC pool / 2 chargers), so counts and hubs agree:
  slow AC points (3.3 kW)  <- e-2W + e-3W energy in towns
  fast DC chargers (60 kW) <- e-car energy in towns; all expressway energy
  battery-swap stations    <- an ALTERNATIVE for a share of e-rickshaw energy (shown separately, never added)
Outputs: requirements_district.csv, requirements_sites.csv, requirements_corridor.csv, requirements_summary.json,
         requirements_types.csv, requirements_types.json
"""
import numpy as np
import pandas as pd

from common import PROC, SCENARIOS, SEGMENTS, A, write_json
from p4_viability import growth_factors

YEARS = {2026: "gap", 2027: "gap2027", 2030: "gap2030"}
AC_POINTS_PER_HUB, DC_CHARGERS_PER_HUB = 6, 2


def charger_types(s):
    """District x scenario x year counts of each charger type, from the per-segment share of each site's unmet energy."""
    ac_kwh = A("ac_pool_kwh_day") / AC_POINTS_PER_HUB          # kWh/day one 3.3 kW point delivers in the hub design
    dc_kwh = A("dc_pool_kwh_day") / DC_CHARGERS_PER_HUB        # kWh/day one 60 kW charger delivers in the hub design
    corridor = (s.kind == "corridor").values
    rows, seg_tot = [], {}
    for sc in SCENARIOS:
        gf = growth_factors(sc)
        swap_share, swap_kwh = A("swap_share_3w", sc), A("swap_station_kwh_day", sc)
        for y, col in YEARS.items():
            seg = {g: s[f"d_{g}_{sc}"].values * gf[g][y] for g in SEGMENTS}
            tot = sum(seg.values())
            gap = s[f"{col}_{sc}"].values
            share = {g: np.divide(seg[g], tot, out=np.zeros_like(tot), where=tot > 0) for g in SEGMENTS}
            seg_tot.setdefault(sc, {})[str(y)] = {
                **{g: dict(demand_kwh_day=float(seg[g][~corridor].sum()), unmet_kwh_day=float((gap * share[g])[~corridor].sum()))
                   for g in SEGMENTS},
                "expressway": dict(demand_kwh_day=float(tot[corridor].sum()), unmet_kwh_day=float(gap[corridor].sum()))}
            e_ac = gap * (share["2w"] + share["3w"])
            e_3w = gap * share["3w"]
            e_dc = gap * share["4w"]
            rows.append(pd.DataFrame({
                "district": s.district, "scenario": sc, "year": y, "class": s[f"cls_{sc}"],
                "ac_kwh": np.where(corridor, 0, e_ac), "dc_town_kwh": np.where(corridor, 0, e_dc),
                "dc_expressway_kwh": np.where(corridor, gap, 0), "swap_kwh": np.where(corridor, 0, e_3w * swap_share),
                "swap_station_kwh": swap_kwh}))
    r = pd.concat(rows, ignore_index=True)
    r["who"] = r["class"].map({"Market": "private", "Mandate": "support"}).fillna("none")

    def counts(g):
        sk = g.swap_station_kwh.iloc[0]
        return pd.Series({
            "slow_ac_points": int(np.ceil(g.ac_kwh.sum() / ac_kwh)),
            "fast_dc_town": int(np.ceil(g.dc_town_kwh.sum() / dc_kwh)),
            "fast_dc_expressway": int(np.ceil(g.dc_expressway_kwh.sum() / dc_kwh)),
            "slow_ac_points_private": int(np.ceil(g.loc[g.who == "private", "ac_kwh"].sum() / ac_kwh)),
            "fast_dc_private": int(np.ceil(g.loc[g.who == "private", ["dc_town_kwh", "dc_expressway_kwh"]].sum().sum() / dc_kwh)),
            "swap_stations_alternative": int(np.ceil(g.swap_kwh.sum() / sk)),
            "ac_points_replaced_by_swap": int(np.floor(g.swap_kwh.sum() / ac_kwh))})

    dist = r.groupby(["district", "scenario", "year"]).apply(counts, include_groups=False).reset_index()
    dist["fast_dc_total"] = dist.fast_dc_town + dist.fast_dc_expressway
    dist.to_csv(PROC / "requirements_types.csv", index=False)
    # state totals = sum of the district counts (each district rounds up its own chargers), so the tables add up
    num = [c for c in dist.columns if c not in ("district", "scenario", "year")]
    tot = {sc: {str(y): {k: int(v) for k, v in g[num].sum().items()} for y, g in dist[dist.scenario == sc].groupby("year")}
           for sc in SCENARIOS}
    write_json("requirements_types.json", {
        "by_scenario_year": tot, "segments": seg_tot, "ac_point_kwh_day": ac_kwh, "dc_charger_kwh_day": dc_kwh,
        "types": {"slow_ac_points": "Slow AC point, 3.3 kW (LEV AC / Bharat AC-001): e-scooters, e-bikes, e-rickshaws, e-autos",
                  "fast_dc_town": "Fast DC charger, 60 kW (CCS2): e-cars and taxis in towns and cities",
                  "fast_dc_expressway": "Fast DC charger, 60 kW (CCS2): expressway through-traffic",
                  "swap_stations_alternative": "Battery-swap station: alternative for part of e-rickshaw demand (not added to the plug counts)"},
        "note": (f"Unmet energy split by vehicle type, divided by what one charger delivers in the hub design "
                 f"({ac_kwh:.0f} kWh/day per 3.3 kW point, {dc_kwh:.0f} kWh/day per 60 kW charger), so these counts and the "
                 f"hub-equivalents describe the same capacity. Swap stations are an option for part of e-rickshaw demand, shown "
                 f"separately. Buses and goods vehicles are not modelled.")})
    b = tot["base"]["2030"]
    print(f"charger types (base 2030): {b['slow_ac_points']:,} slow AC points, {b['fast_dc_total']:,} fast DC "
          f"({b['fast_dc_expressway']:,} on expressways); or {b['swap_stations_alternative']:,} swap stations for "
          f"part of e-rickshaw demand")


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
    charger_types(s)
    b = summ["base"]
    print("requirements (base): " + "; ".join(f"{y}: {v['hubs_total']} hub-equivalents "
                                              f"({v['hubs_private']} private, {v['hubs_public_support']} public-support), "
                                              f"gap {v['gap_mwh_day']:.0f} MWh/day" for y, v in b.items()))


if __name__ == "__main__":
    main()
