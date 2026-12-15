"""Step 5: default plans, fair comparison, fixed-plan stress test, robust plan, equity frontier, budget curve.

All plans come from plan.make_plan (one engine for pipeline and app).
Outputs: processed/sites.csv, headline.json, comparison.json, stress.json, frontier.json, budget_curve.json
"""
import pandas as pd

import plan as P
from common import PROC, SCENARIOS, cfg, write_json
from p4_viability import stress_cases

ALL_CASES = [k for k in stress_cases() if k != "base"]


def main():
    s = pd.read_csv(PROC / "sites_viability.csv")
    budget = cfg()["default_budget_crore"] * 1e7

    # ---- default plan in each demand scenario (same settings) -> actions per scenario + no-regret groups
    plans, views, summ = {}, {}, {}
    for sc in SCENARIOS:
        plans[sc] = P.make_plan(s, budget, sc)
        views[sc] = P.plan_view(s, plans[sc])
        summ[sc] = P.summarise(views[sc], plans[sc])
        s[f"action_{sc}"] = views[sc].action.values
        s[f"support_{sc}"] = views[sc].support_allocated.values
    rec = sum(s[f"action_{sc}"].isin(["Fund", "Invite"]).astype(int) for sc in SCENARIOS)
    s["scenario_count"] = rec
    s["group"] = rec.map({3: "Build now", 2: "Depends on assumptions", 1: "Wait and watch", 0: ""})
    s["in_plan_base"] = s.action_base == "Fund"
    flat, unit = P.flat_grant_ratio_plan(s, budget)
    s["in_flat_ratio_plan"] = s.site_id.isin(flat)
    s.to_csv(PROC / "sites.csv", index=False)

    # ---- fair comparison (base), with the private-entry assumption at 100% and 50%
    comp = {}
    for pe in (1.0, 0.5):
        df, _ = P.comparison(s, budget, "base", private_entry=pe, plan=plans["base"])
        comp[str(pe)] = df.reset_index(names="rule").to_dict(orient="records")
    write_json("comparison.json", {"budget_cr": budget / 1e7, "by_private_entry": comp,
                                   "note": ("All simple rules use the same eligible candidates (Mandate, capital-only) and the same "
                                            "site-specific support as our optimiser. The flat-grant ratio rule gives Rs 45 lakh to the "
                                            "largest towns of the districts with most EVs per listed charger. 'Additional' energy counts "
                                            "Mandate sites fully, Market sites by (1 - private entry) and already-served sites as zero.")})

    # ---- stress test of the FIXED default plan, and the robust alternative
    fixed = P.fixed_plan_stress(s, plans["base"]["chosen"], ALL_CASES)
    robust = P.make_plan(s, budget, "base", mode="robust")
    rv = P.plan_view(s, robust)
    robust_stress = P.fixed_plan_stress(s, robust["chosen"], ALL_CASES)
    write_json("stress.json", {
        "budget_cr": budget / 1e7,
        "cases": {k: c["label"] for k, c in stress_cases().items()},
        "default_plan": {"summary": summ["base"], "by_case": fixed.to_dict(orient="records")},
        "robust_plan": {"summary": P.summarise(rv, robust), "cases_used": robust["cases"],
                        "by_case": robust_stress.to_dict(orient="records"), "chosen": robust["chosen"]},
    })

    # ---- equity frontier: what extra priority for Aspirational Districts costs in energy and access.
    # Measured in sites and first-time access (a money share is misleading because small sites are cheap).
    fr = []
    for cap_only in (True, False):
        for w in [0, 0.5, 1, 2, 4]:
            p = P.make_plan(s, budget, "base", w_equity=w, capital_only=cap_only)
            m = P.summarise(P.plan_view(s, p), p)
            fr.append(dict(w_equity=w, capital_only=cap_only, status=m["status"], sites=m["sites"], energy=m["energy"],
                           access=m["access"], asp_sites=m["asp_sites"], asp_access_share=m["asp_access_share"]))
    asp = s[s.aspirational]
    write_json("frontier.json", {"runs": fr, "aspirational_sites": int(len(asp)),
                                 "aspirational_by_class": asp.cls_base.value_counts().to_dict(),
                                 "aspirational_redesign": int(((asp.cls_base == "Mandate") & (asp.operating_gap_base > 0)).sum())})

    # ---- budget curve: what each extra crore buys
    bc = []
    for b in [2, 4, 6, 8, 10, 12, 15, 20, 25, 30]:
        p = P.make_plan(s, b * 1e7, "base")
        m = P.summarise(P.plan_view(s, p), p)
        bc.append(dict(budget_cr=b, sites=m["sites"], energy=m["energy"], access=m["access"], spent_cr=m["spent_cr"],
                       status=m["status"]))
    write_json("budget_curve.json", bc)

    # ---- headline (all numbers from the same default plan objects)
    v = views["base"]
    cg = P.corridor_gaps(s, v)
    comp_df = pd.DataFrame(comp["1.0"]).set_index("rule")
    flat_row = comp_df.loc[[r for r in comp_df.index if r.startswith("Flat-grant")][0]]
    headline = {
        "budget_cr": budget / 1e7,
        "plan": summ["base"],
        "per_scenario": summ,
        "classes": {sc: s[f"cls_{sc}"].value_counts().to_dict() for sc in SCENARIOS},
        "total_shortfall_cr": {sc: float(s[f"shortfall_{sc}"].sum() / 1e7) for sc in SCENARIOS},
        "capital_eligible_shortfall_cr": {sc: float(s.loc[s[f"operating_gap_{sc}"] <= 0, f"shortfall_{sc}"].sum() / 1e7)
                                          for sc in SCENARIOS},
        "flat_rule": {"sites": int(flat_row.sites), "spent_cr": float(flat_row.spent_cr),
                      "to_market_or_served_cr": float(flat_row.to_market_or_served_cr),
                      "additional_energy": float(flat_row.additional_energy)},
        "corridor_gaps": cg.to_dict(orient="records"),
        "groups": {"build_now": int((rec == 3).sum()), "depends": int((rec == 2).sum()), "wait": int((rec == 1).sum())},
        "fixed_plan_worst_case": fixed.sort_values("support_cr").iloc[-1].to_dict(),
    }
    write_json("headline.json", headline)
    b = summ["base"]
    print(f"plan @ Rs {budget/1e7:.0f} cr (base): {b['sites']} sites ({b['towns']} towns, {b['corridor']} expressway), "
          f"Rs {b['spent_cr']:.2f} cr, {b['energy']:,.0f} kWh/day (2028), {b['access']:,.0f} EV owners first access | "
          f"flat-grant rule: {headline['flat_rule']['sites']} towns, Rs {headline['flat_rule']['to_market_or_served_cr']:.1f} cr "
          f"of Rs {headline['flat_rule']['spent_cr']:.1f} cr to Market/served sites | groups {headline['groups']} | "
          f"fixed plan worst case Rs {headline['fixed_plan_worst_case']['support_cr']:.1f} cr ({headline['fixed_plan_worst_case']['case']})")


if __name__ == "__main__":
    main()
