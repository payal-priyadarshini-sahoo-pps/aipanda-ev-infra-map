"""Step 7: one-at-a-time sensitivity (tornado).

Each assumption is moved to its low and its high value (everything else at base); the whole chain is recomputed
(sites -> economics -> default plan). Recorded for each run: number of Mandate sites, total shortfall (capital-eligible),
and what the default budget buys (sites, energy, first-time access).
Output: processed/sensitivity.json
"""
import pandas as pd

import common
import p3_sites
import p4_viability
import plan as P
from common import PROC, assumptions_table, cfg, write_json

# parameters used in the economics only (step 4)
ECON = {
    "hub_capture_share": "Share of local demand a new hub attracts",
    "tariff": "Charging price (Rs/kWh)",
    "energy_cost": "Electricity cost (Rs/kWh)",
    "station_capex": "Standard hub cost",
    "small_capex": "Neighbourhood point cost",
    "opex_per_year": "Standard hub running cost",
    "growth_3w": "E-rickshaw growth rate",
    "growth_2w": "E-scooter growth rate",
    "growth_4w": "E-car growth rate",
}
# parameters that change the site table (step 3) - the table is rebuilt
SITES = {
    "official_station_trust": "Working share of unmapped official chargers",
    "urban_ev_multiplier_3w": "E-rickshaws concentrated in towns",
    "corridor_kwh_day_2025": "Expressway charging demand",
}


def run(base_sites, budget):
    s = p4_viability.compute(base_sites, cases=False)
    p = P.make_plan(s, budget, "base")
    m = P.summarise(P.plan_view(s, p), p)
    elig = s.operating_gap_base <= 0
    return dict(mandate=int((s.cls_base == "Mandate").sum()), market=int((s.cls_base == "Market").sum()),
                shortfall_cr=float(s.loc[elig, "shortfall_base"].sum() / 1e7),
                plan_sites=m["sites"], plan_energy=m["energy"], plan_access=m["access"])


def main():
    budget = cfg()["default_budget_crore"] * 1e7
    tab = assumptions_table()
    common.OVERRIDES.clear()
    base_sites = pd.read_csv(PROC / "sites_base.csv")
    base = run(base_sites, budget)
    rows = []
    for key, label in {**ECON, **SITES}.items():
        for side in ("low", "high"):
            common.OVERRIDES.clear()
            if key == "corridor_kwh_day_2025":
                sites = base_sites.copy()
                for sc in ("low", "base", "high"):
                    sites.loc[sites.kind == "corridor", f"d_4w_{sc}"] = tab.loc[key, side]
            elif key in SITES:
                common.OVERRIDES[key] = tab.loc[key, side]
                sites, _ = p3_sites.build()
            else:
                sites = base_sites
                common.OVERRIDES[key] = tab.loc[key, side]
            rows.append(dict(param=key, label=label, side=side, value=float(tab.loc[key, side]), **run(sites, budget)))
            common.OVERRIDES.clear()
    for side, f in {"low": 0.6, "high": 1.4}.items():   # EV numbers +-40% (stand-in for district VAHAN uncertainty)
        scaled = base_sites.copy()
        for c in [c for c in scaled.columns if c.startswith(("d_", "evs_"))]:
            scaled[c] = scaled[c] * f
        rows.append(dict(param="ev_numbers", label="Number of EVs (+-40%)", side=side, value=f, **run(scaled, budget)))
    df = pd.DataFrame(rows)
    write_json("sensitivity.json", {"base": base, "runs": df.to_dict(orient="records")})
    sw = df.groupby("label").shortfall_cr.agg(lambda x: x.max() - x.min()).sort_values()
    print(f"sensitivity: {len(df)} runs; Mandate {df.mandate.min()}-{df.mandate.max()} (base {base['mandate']}); "
          f"shortfall Rs {df.shortfall_cr.min():.1f}-{df.shortfall_cr.max():.1f} cr (base {base['shortfall_cr']:.1f}); "
          f"biggest driver: {sw.index[-1]}")


if __name__ == "__main__":
    main()
