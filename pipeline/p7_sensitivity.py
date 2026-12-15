"""Step 7: one-at-a-time sensitivity analysis (validation test V4).

Each key assumption is set to its low and its high value (all else at base). For each run we
record the headline X (ratio-plan money going where the market builds anyway, per Rs 100), the
number of Mandate sites and the total subsidy needed. Output: processed/sensitivity.json
"""
import numpy as np
import pandas as pd

import common
from common import PROC, A, assumptions_table, cfg, write_json
import p4_viability
import p5_optimise

PARAMS = {
    "hub_capture_share": "Share of local demand a new hub attracts",
    "tariff": "Charging price (Rs/kWh)",
    "energy_cost": "Electricity cost (Rs/kWh)",
    "station_capex": "Station cost",
    "opex_per_year": "Running cost per year",
    "growth_4w": "Car EV growth rate",
    "growth_2w": "Scooter EV growth rate",
    "corridor_kwh_day_2025": "Expressway demand",
}
DEMAND_SCALE = {"low": 0.6, "high": 1.4}   # EV numbers +-40 % (stand-in for VAHAN uncertainty)


def run(base_sites, budget):
    s = p4_viability.compute(base_sites)
    r = p5_optimise.compare(s, budget, "base")
    return dict(X=r["wasted_per_100"], mandate=int((s.cls_base == "Mandate").sum()),
                subsidy_cr=float(s.vgf_base.sum() / 1e7), new_towns=r["new_towns"], extra_kwh=r["ours_extra_kwh"])


def main():
    base_sites = pd.read_csv(PROC / "sites_base.csv")
    budget = cfg()["default_budget_crore"] * 1e7
    common.OVERRIDES.clear()
    base = run(base_sites, budget)
    rows = []
    tab = assumptions_table()
    for key, label in PARAMS.items():
        for side in ("low", "high"):
            common.OVERRIDES.clear()
            sites = base_sites
            if key == "corridor_kwh_day_2025":      # applied in step 3, so change the site table directly
                sites = base_sites.copy()
                for sc in ("low", "base", "high"):
                    sites.loc[sites.kind == "corridor", f"d_4w_{sc}"] = tab.loc[key, side]
            else:
                common.OVERRIDES[key] = tab.loc[key, side]
            rows.append(dict(param=key, label=label, side=side, value=float(tab.loc[key, side]), **run(sites, budget)))
    for side, f in DEMAND_SCALE.items():
        common.OVERRIDES.clear()
        scaled = base_sites.copy()
        for c in [c for c in scaled.columns if c.startswith("d_")]:
            scaled[c] = scaled[c] * f
        rows.append(dict(param="ev_numbers", label="Number of EVs (+-40 %)", side=side, value=f, **run(scaled, budget)))
    common.OVERRIDES.clear()
    df = pd.DataFrame(rows)
    df["swing_X"] = df.groupby("param").X.transform(lambda x: x.max() - x.min())
    write_json("sensitivity.json", {"base": base, "runs": df.to_dict(orient="records"),
                                    "X_min": float(df.X.min()), "X_max": float(df.X.max())})
    print(f"sensitivity: base X={base['X']:.0f}, X across all runs {df.X.min():.0f}-{df.X.max():.0f}; "
          f"Mandate sites {df.mandate.min()}-{df.mandate.max()}; biggest driver of subsidy: "
          f"{df.assign(sw=df.groupby('param').subsidy_cr.transform(lambda x: x.max()-x.min())).sort_values('sw').param.iloc[-1]}")


if __name__ == "__main__":
    main()
