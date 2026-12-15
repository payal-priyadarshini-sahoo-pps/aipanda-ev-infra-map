"""Step 8: joint uncertainty (Monte Carlo).

The one-at-a-time tornado (step 7) misses combinations. Here all uncertain inputs move TOGETHER:
each draw samples every parameter from a triangular distribution (low, base, high from assumptions.csv),
plus the number of EVs (x0.6-1.4) and the working share of unmapped official chargers. For every draw the
economics of all sites are recomputed.
Per site:  P(Market), P(Mandate), P(not needed), shortfall P10 / P50 / P90
Per plan:  support the default plan's sites would need (P10-P90) and the chance it exceeds the budget
The draws are not forecasts of probability in a strict sense: they express how often a conclusion survives when
every assumption is allowed to vary within its documented range.
Output: processed/uncertainty.json, processed/sites.csv (columns p_market, p_mandate, p_notneeded, short_p10/50/90, stability)
"""
import numpy as np
import pandas as pd

from common import PROC, A, assumptions_table, cfg, write_json
import p4_viability

N_DRAWS = 400
PARAMS = ["hub_capture_share", "tariff", "energy_cost", "station_capex", "small_capex", "opex_per_year",
          "small_opex_per_year", "growth_2w", "growth_3w", "growth_4w"]


def tri(rng, lo, mode, hi, n):
    if hi <= lo:
        return np.full(n, mode)
    return rng.triangular(lo, min(max(mode, lo), hi), hi, n)


def main():
    rng = np.random.default_rng(2026)
    tab = assumptions_table()
    s = pd.read_csv(PROC / "sites.csv")
    budget = cfg()["default_budget_crore"] * 1e7
    chosen = s.action_base.eq("Fund").values
    draws = {k: tri(rng, tab.loc[k, "low"], tab.loc[k, "base"], tab.loc[k, "high"], N_DRAWS) for k in PARAMS}
    draws["ev_scale"] = tri(rng, 0.6, 1.0, 1.4, N_DRAWS)
    draws["avail"] = tri(rng, 0.25, A("official_station_trust"), 0.75, N_DRAWS)
    draws["corridor"] = tri(rng, tab.loc["corridor_kwh_day_2025", "low"], tab.loc["corridor_kwh_day_2025", "base"],
                            tab.loc["corridor_kwh_day_2025", "high"], N_DRAWS)
    kw_h = A("official_station_kw") * A("existing_hours")
    cls_m = np.empty((N_DRAWS, len(s)), dtype=object)
    short_m = np.zeros((N_DRAWS, len(s)))
    plan_cost, total_short = np.zeros(N_DRAWS), np.zeros(N_DRAWS)
    for i in range(N_DRAWS):
        d = s.copy()
        for c in [c for c in d.columns if c.startswith(("d_2w_", "d_3w_", "evs_"))] + ["d_4w_base", "d_4w_low", "d_4w_high"]:
            if c.startswith("d_4w_"):
                d[c] = np.where(d.kind == "corridor", draws["corridor"][i], d[c] * draws["ev_scale"][i])
            else:
                d[c] = d[c] * draws["ev_scale"][i]
        d["supply_kwh_day"] = d.mapped_supply_kwh_day + d.official_capacity_share * kw_h * draws["avail"][i]
        d["trusted_expected"] = d.mapped_working_expected + d.official_expected * draws["avail"][i]
        e = p4_viability.evaluate(d, "base", over={k: draws[k][i] for k in PARAMS}, tipping=False)
        cls_m[i] = e.cls.values
        short_m[i] = e.shortfall.values
        plan_cost[i] = e.shortfall.values[chosen].sum()
        total_short[i] = e.shortfall.values[(e.operating_gap.values <= 0)].sum()
    s["p_market"] = (cls_m == "Market").mean(axis=0)
    s["p_mandate"] = (cls_m == "Mandate").mean(axis=0)
    s["p_notneeded"] = np.isin(cls_m, ["Covered", "Low demand"]).mean(axis=0)
    s["short_p10"], s["short_p50"], s["short_p90"] = np.percentile(short_m, [10, 50, 90], axis=0)
    p_top = np.maximum.reduce([s.p_market, s.p_mandate, s.p_notneeded])
    s["stability"] = np.select([p_top >= 0.8, p_top >= 0.6], ["Stable", "Mostly stable"], "Uncertain")
    s.to_csv(PROC / "sites.csv", index=False)
    q = lambda x: [float(v) for v in np.percentile(x, [10, 50, 90])]  # noqa: E731
    out = {
        "draws": N_DRAWS, "params": PARAMS + ["ev_scale (0.6-1.4)", "availability of unmapped official chargers (0.25-0.75)",
                                              "expressway demand"],
        "default_plan_support_cr_p10_p50_p90": [v / 1e7 for v in q(plan_cost)],
        "p_default_plan_over_budget": float((plan_cost > budget).mean()),
        "total_capital_shortfall_cr_p10_p50_p90": [v / 1e7 for v in q(total_short)],
        "sites_by_stability": s.stability.value_counts().to_dict(),
        "funded_sites_by_stability": s[chosen].stability.value_counts().to_dict(),
        "funded_sites_p_mandate_median": float(s[chosen].p_mandate.median()) if chosen.any() else None,
    }
    write_json("uncertainty.json", out)
    print(f"uncertainty: {N_DRAWS} joint draws; default plan support P10-P90 Rs "
          f"{out['default_plan_support_cr_p10_p50_p90'][0]:.1f}-{out['default_plan_support_cr_p10_p50_p90'][2]:.1f} cr "
          f"(P over budget {out['p_default_plan_over_budget']:.0%}); stability {out['sites_by_stability']}")


if __name__ == "__main__":
    main()
