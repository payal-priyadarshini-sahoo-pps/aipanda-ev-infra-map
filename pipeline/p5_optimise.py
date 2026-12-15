"""Step 5: budget optimiser, ratio-based baseline, no-regret groups and the headline number.

Our plan (Market vs Mandate):
  Market sites need no public money (enable with permits / land); the budget pays the
  subsidy (VGF) of Mandate sites only. Choose Mandate sites x_s in {0,1} to
      maximise  sum x_s * benefit_s      subject to  sum x_s * VGF_s <= budget
  benefit = w_energy * served / mean(served) + w_access * new_access / mean(new_access)

Ratio-based plan (what a simple EV-per-charger rule would do):
  Rank districts by EVs per charger (worst first); in each round give the largest
  not-yet-funded town in each district a capital subsidy (share of capex), until the budget is used.

Headline: money the ratio plan puts into sites the market already serves or will build
(Market or Covered), and towns our plan reaches that the ratio plan does not.
Outputs: processed/sites.csv, processed/headline.json, processed/plans.json
"""
import numpy as np
import pandas as pd
import pulp

from common import PROC, SCENARIOS, A, cfg, write_json


def load_sites():
    return pd.read_csv(PROC / "sites_viability.csv")


def optimise(s, budget, sc="base", w_energy=0.5, exclude=(), force=(), w_equity=0.0, corridor_reserve=None):
    """Return list of site_ids funded by our plan."""
    cand = s[(s[f"cls_{sc}"] == "Mandate") & ~s.site_id.isin(exclude)]
    if cand.empty:
        return []
    srv = cand[f"served_{sc}"]
    acc = cand.new_access_evs
    benefit = w_energy * srv / max(srv.mean(), 1e-9) + (1 - w_energy) * acc / max(acc.mean(), 1e-9)
    benefit = benefit * (1 + w_equity * cand.aspirational.astype(float))   # optional priority for Aspirational Districts
    cost = cand[f"vgf_{sc}"]
    prob = pulp.LpProblem("plan", pulp.LpMaximize)
    x = {i: pulp.LpVariable(f"x_{i}", cat="Binary") for i in cand.site_id}
    prob += pulp.lpSum(benefit.loc[k] * x[i] for k, i in zip(cand.index, cand.site_id))
    prob += pulp.lpSum(cost.loc[k] * x[i] for k, i in zip(cand.index, cand.site_id)) <= budget
    # policy choice: reserve a share of the budget for expressway coverage (MoP guidelines: chargers at regular spacing on highways)
    if corridor_reserve is None:
        corridor_reserve = cfg().get("corridor_reserve", 0.0)
    cor = cand[cand.kind == "corridor"]
    if corridor_reserve > 0 and len(cor):
        target = min(corridor_reserve * budget, cost.loc[cor.index].sum()) - cost.loc[cor.index].max()
        if target > 0:
            prob += pulp.lpSum(cost.loc[k] * x[i] for k, i in zip(cor.index, cor.site_id)) >= target
    for i in force:
        if i in x:
            prob += x[i] == 1
    prob.solve(pulp.PULP_CBC_CMD(msg=0, timeLimit=20))
    return [i for i, v in x.items() if (v.value() or 0) > 0.5]


def ratio_plan(s, budget):
    """Return list of (site_id, cost) funded by the EV-per-charger ratio rule."""
    dd = pd.read_csv(PROC / "district_demand.csv").sort_values("evs_per_charger", ascending=False)
    cost = A("station_capex") * A("baseline_subsidy_share")
    towns = s[s.kind == "town"].sort_values("pop", ascending=False)
    queues = {d: list(towns[towns.district == d].site_id) for d in dd.district}
    chosen, spent = [], 0.0
    while spent + cost <= budget and any(queues.values()):
        for d in dd.district:
            if queues[d] and spent + cost <= budget:
                chosen.append(queues[d].pop(0))
                spent += cost
    return chosen, cost


def compare(s, budget, sc="base", w_energy=0.5, exclude=(), force=(), w_equity=0.0, corridor_reserve=None):
    ours = optimise(s, budget, sc, w_energy, exclude, force, w_equity, corridor_reserve)
    naive, unit = ratio_plan(s, budget)
    si = s.set_index("site_id")
    o, n = si.loc[ours], si.loc[naive]
    wasted = n[n[f"cls_{sc}"].isin(["Market", "Covered"])]
    extra = n[n[f"cls_{sc}"] == "Mandate"]          # ratio-plan sites that would NOT exist without public money
    new_towns = set(o[o.kind == "town"].index) - set(n.index)
    return dict(
        budget_cr=budget / 1e7, scenario=sc, ours=ours, naive=naive,
        ours_spent_cr=float(o[f"vgf_{sc}"].sum() / 1e7), naive_spent_cr=len(naive) * unit / 1e7,
        naive_wasted_cr=len(wasted) * unit / 1e7,
        wasted_per_100=100 * len(wasted) / max(len(naive), 1),
        ours_sites=len(ours), naive_sites=len(naive),
        ours_towns=int((o.kind == "town").sum()), ours_corridor=int((o.kind == "corridor").sum()),
        new_towns=len(new_towns),
        # additional = charging that would not exist without the public money (Market/Covered sites happen anyway)
        ours_extra_kwh=float(o[f"served_{sc}"].sum()),
        naive_extra_kwh=float(extra[f"served_{sc}"].sum()),
        ours_new_access=float(o.new_access_evs.sum()),
        naive_new_access=float(extra.new_access_evs.sum()),
        naive_gross_kwh=float(n[f"served_{sc}"].sum()),
        ours_aspirational_share=float(o[o.aspirational][f"vgf_{sc}"].sum() / max(o[f"vgf_{sc}"].sum(), 1)),
        naive_aspirational_share=float(n.aspirational.mean()) if len(n) else 0.0,
    )


def main():
    s = load_sites()
    budget = cfg()["default_budget_crore"] * 1e7
    results = {sc: compare(s, budget, sc) for sc in SCENARIOS}
    # a site is "recommended" in a scenario if the market will build it (Market) or our plan funds it
    count = pd.Series(0, index=s.site_id)
    for sc in SCENARIOS:
        rec = set(results[sc]["ours"]) | set(s.loc[s[f"cls_{sc}"] == "Market", "site_id"])
        count.loc[list(rec)] += 1
        s[f"action_{sc}"] = np.where(s.site_id.isin(results[sc]["ours"]), "Fund",
                                     np.where(s[f"cls_{sc}"] == "Market", "Enable", "Not now"))
    s["scenario_count"] = s.site_id.map(count).fillna(0).astype(int)
    s["group"] = s.scenario_count.map({3: "Build now", 2: "Depends on assumptions", 1: "Wait and watch", 0: ""})
    s["in_our_plan"] = s.site_id.isin(results["base"]["ours"])
    s["in_naive_plan"] = s.site_id.isin(results["base"]["naive"])
    s.to_csv(PROC / "sites.csv", index=False)

    b = results["base"]
    headline = {
        "budget_cr": b["budget_cr"],
        "X_per_100": round(b["wasted_per_100"]),
        "X_range": [round(results[sc]["wasted_per_100"]) for sc in SCENARIOS],
        "naive_wasted_cr": b["naive_wasted_cr"],
        "Y_new_towns": b["new_towns"],
        "Y_range": [results[sc]["new_towns"] for sc in SCENARIOS],
        "build_now": int((s.scenario_count == 3).sum()),
        "build_now_fund": int(((s.scenario_count == 3) & (s.action_base == "Fund")).sum()),
        "build_now_enable": int(((s.scenario_count == 3) & (s.action_base == "Enable")).sum()),
        "depends": int((s.scenario_count == 2).sum()),
        "wait": int((s.scenario_count == 1).sum()),
        "market_sites": int((s.cls == "Market").sum()), "mandate_sites": int((s.cls == "Mandate").sum()),
        "definition": ("Same budget and scenario for both plans. Ratio plan = capital subsidy for the largest towns "
                       "in districts ranked by EVs per charger. X = share of ratio-plan money that goes to sites "
                       "classed Market (profitable without subsidy) or Covered (already served). Y = towns funded "
                       "by our plan that the ratio plan does not reach."),
        "per_scenario": {sc: {k: v for k, v in r.items() if k not in ("ours", "naive")} for sc, r in results.items()},
    }
    write_json("headline.json", headline)
    print(f"plan @ Rs {b['budget_cr']:.0f} cr: ours {b['ours_sites']} sites ({b['ours_towns']} towns, {b['ours_corridor']} expressway), "
          f"ratio plan {b['naive_sites']} sites; X = {headline['X_per_100']} per 100 (range {headline['X_range']}); "
          f"Y = {b['new_towns']} towns; groups: {headline['build_now']}/{headline['depends']}/{headline['wait']}")


if __name__ == "__main__":
    main()
