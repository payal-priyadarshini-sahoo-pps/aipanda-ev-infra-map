"""Planning engine shared by the pipeline and the app.

ONE function (`make_plan`) produces ONE plan object; the map, tables, site files, CSV exports and
documents all read the same resolved rows (`plan_view`). This is what keeps every screen consistent.

Optimiser (integer programme, PuLP + CBC):
  choose Mandate sites x_i in {0,1} for the active demand scenario
  maximise   sum_i x_i * benefit_i         benefit = w * energy_i/mean + (1-w) * access_i/mean, x (1 + equity weight if Aspirational)
  subject to sum_i x_i * cost_i <= budget
             cost_i = shortfall in the active scenario      (mode "scenario")
                    = largest shortfall across chosen stress cases (mode "robust": same sites stay affordable)
             capital-only rule (default on): sites whose shortfall exceeds the build cost are not grant cases
             expressway rule: on every expressway, no stretch longer than max_gap_km without a charger
                 (a point counts as served if the market builds it, it is already covered, or it is funded)
             optional minimum number of funded sites in Aspirational Districts
             officer overrides: excluded sites cannot be chosen, committed sites must be chosen
"""
import re

import numpy as np
import pandas as pd
import pulp

from common import PROC, SCENARIOS, A, cfg

ACTION_LABELS = {
    "Fund": "Fund (public support, by reverse auction)",
    "Invite": "Invite private bid (no subsidy needed)",
    "Not now": "Needs support, not in this budget",
    "Redesign": "Needs more than a capital grant: redesign or defer",
    "Excluded": "Excluded by officer",
    "Covered": "Already served",
    "Low demand": "No charger, demand too low for now",
}


def corridor_order(s):
    """(corridor name, km) for expressway points, from the site name '... Expressway km N'."""
    km = s.name.str.extract(r"km (\d+)")[0].astype(float)
    return s.get("corridor"), km


def site_cost(s, sc, mode, cases):
    if mode == "robust":
        cols = [f"case_{k}_shortfall" for k in cases]
        return s[cols + [f"shortfall_{sc}"]].max(axis=1)
    return s[f"shortfall_{sc}"]


def make_plan(s, budget, sc="base", w_energy=0.5, exclude=(), force=(), w_equity=0.0, max_gap_km=None,
              mode="scenario", cases=("base", "slow_3w", "low_3w_public", "acdc_split", "combined"),
              capital_only=True, min_asp_sites=0):
    """Return the plan object: chosen site ids, status, cost vector and settings."""
    if max_gap_km is None:
        max_gap_km = cfg().get("corridor_max_gap_km", 100)
    exclude, force = set(exclude), set(force)
    cost_all = site_cost(s, sc, mode, cases)
    mandate = s[f"cls_{sc}"] == "Mandate"
    redesign = mandate & (s[f"operating_gap_{sc}"] > 0) if capital_only else pd.Series(False, index=s.index)
    elig = mandate & ~redesign & ~s.site_id.isin(exclude)
    cand = s[elig | (s.site_id.isin(force) & mandate)]
    info = dict(budget=budget, sc=sc, w_energy=w_energy, w_equity=w_equity, max_gap_km=max_gap_km, mode=mode,
                cases=list(cases), capital_only=capital_only, min_asp_sites=min_asp_sites,
                exclude=sorted(exclude), force=sorted(force))
    if cand.empty:
        return dict(chosen=[], status="Optimal", note="No eligible sites", cost=cost_all, **info)
    en = cand[f"served_{sc}"]
    ac = cand[f"new_access_{sc}"]
    benefit = w_energy * en / max(en.mean(), 1e-9) + (1 - w_energy) * ac / max(ac.mean(), 1e-9)
    benefit = benefit * (1 + w_equity * cand.aspirational.astype(float))
    cost = cost_all.loc[cand.index]
    prob = pulp.LpProblem("plan", pulp.LpMaximize)
    x = {k: pulp.LpVariable(f"x_{k}", cat="Binary") for k in cand.index}
    # tiny cost penalty breaks ties in favour of cheaper sites (stable, reproducible choice)
    prob += pulp.lpSum((benefit[k] - 1e-9 * cost[k]) * x[k] for k in cand.index)
    spend = pulp.lpSum(cost[k] * x[k] for k in cand.index)
    prob += spend <= budget
    for k in cand.index:
        if s.at[k, "site_id"] in force:
            prob += x[k] == 1
    if min_asp_sites > 0:
        prob += pulp.lpSum(x[k] for k in cand.index if cand.at[k, "aspirational"]) >= min_asp_sites
    unmet_windows = []
    if max_gap_km and max_gap_km > 0:
        spacing = A("corridor_spacing_km")
        w = max(int(max_gap_km // spacing), 1)
        served_now = s[f"cls_{sc}"].isin(["Market", "Covered"])
        cor = s[s.kind == "corridor"].assign(km=corridor_order(s)[1])
        for name, g in cor.groupby("corridor"):
            g = g.sort_values("km")
            idx = list(g.index)
            for i in range(0, max(len(idx) - w + 1, 0)):
                win = idx[i:i + w]
                if served_now.loc[win].any():
                    continue
                vars_ = [x[k] for k in win if k in x]
                if not vars_:
                    unmet_windows.append(f"{name} km {g.at[win[0], 'km']:.0f}-{g.at[win[-1], 'km']:.0f}")
                    continue
                prob += pulp.lpSum(vars_) >= 1
    prob.solve(pulp.PULP_CBC_CMD(msg=0, timeLimit=20, gapRel=0.0005))
    status = pulp.LpStatus[prob.status]
    chosen = [s.at[k, "site_id"] for k, v in x.items() if (v.value() or 0) > 0.5] if status == "Optimal" else []
    note = ""
    if status != "Optimal":
        note = ("No plan satisfies all rules within this budget (expressway spacing, committed sites or minimum number of "
                "Aspirational-District sites). Raise the budget, relax the expressway gap or remove a commitment.")
    elif unmet_windows:
        note = "Expressway stretches that cannot meet the spacing rule (no eligible site): " + "; ".join(unmet_windows[:6])
    return dict(chosen=chosen, status=status, note=note, cost=cost_all, unmet_windows=unmet_windows, **info)


def plan_view(s, plan):
    """Resolved rows for the active scenario and plan: every screen reads these columns."""
    sc = plan["sc"]
    v = pd.DataFrame({"site_id": s.site_id, "name": s.name, "district": s.district, "kind": s.kind, "area": s.area,
                      "lat": s.lat, "lon": s.lon, "aspirational": s.aspirational})
    for c in ["cls", "design", "demand", "demand2030", "gap", "served", "npv", "shortfall", "capital_support",
              "operating_gap", "first_viable", "new_access", "capex"]:
        v[c] = s[f"{c}_{sc}"].values
    chosen, excl = set(plan["chosen"]), set(plan["exclude"])
    funded = v.site_id.isin(chosen)
    redesign = (v.cls == "Mandate") & (v.operating_gap > 0) & plan["capital_only"]
    v["action"] = np.select(
        [funded, v.site_id.isin(excl) & v.cls.isin(["Mandate", "Market"]), v.cls == "Market", redesign,
         v.cls == "Mandate", v.cls == "Covered"],
        ["Fund", "Excluded", "Invite", "Redesign", "Not now", "Covered"], "Low demand")
    v["support_allocated"] = np.where(funded, plan["cost"].values, 0.0)
    v["cost_basis"] = "worst of stress cases" if plan["mode"] == "robust" else f"{sc} scenario"
    return v


def summarise(v, plan):
    f = v[v.action == "Fund"]
    spent = float(f.support_allocated.sum())
    return dict(sites=int(len(f)), towns=int((f.kind == "town").sum()), corridor=int((f.kind == "corridor").sum()),
                spent_cr=spent / 1e7, energy=float(f.served.sum()), access=float(f.new_access.sum()),
                asp_share=float(f[f.aspirational].support_allocated.sum() / spent) if spent else 0.0,
                asp_sites=int(f.aspirational.sum()),
                asp_access_share=float(f[f.aspirational].new_access.sum() / max(f.new_access.sum(), 1e-9)),
                invite=int((v.action == "Invite").sum()), not_now=int((v.action == "Not now").sum()),
                redesign=int((v.action == "Redesign").sum()), status=plan["status"], note=plan["note"])


# ------------------------------------------------------------------ corridor coverage
def corridor_gaps(s, v):
    """Longest stretch (km) on each expressway without a charger, before and after the plan."""
    cor = s[s.kind == "corridor"].assign(km=corridor_order(s)[1])
    vi = v.set_index("site_id")
    out = []
    for name, g in cor.groupby("corridor"):
        g = g.sort_values("km")
        cls = vi.loc[g.site_id, "cls"].values
        act = vi.loc[g.site_id, "action"].values
        before = np.isin(cls, ["Market", "Covered"])
        after = before | (act == "Fund")
        L = float(g.corridor_len_km.iloc[0])

        def longest(mask):
            pos = [0.0] + list(g.km.values[mask]) + [L]
            return max(np.diff(pos)) if len(pos) > 1 else L
        out.append(dict(corridor=name, length_km=round(L), points=len(g), gap_before_km=round(longest(before)),
                        gap_after_km=round(longest(after))))
    return pd.DataFrame(out)


# ------------------------------------------------------------------ fair comparison (same candidates, same rules)
def rule_plan(s, budget, sc, rule, cost):
    """Simple rules applied to the SAME eligible Mandate candidates and the SAME site-specific support."""
    cand = s[(s[f"cls_{sc}"] == "Mandate") & (s[f"operating_gap_{sc}"] <= 0)].copy()
    cand["cost"] = cost.loc[cand.index]
    if rule == "benefit_per_rupee":
        en, ac = cand[f"served_{sc}"], cand[f"new_access_{sc}"]
        b = 0.5 * en / en.mean() + 0.5 * ac / ac.mean()
        cand = cand.assign(k=b / cand.cost.clip(lower=1)).sort_values("k", ascending=False)
    elif rule == "largest_deficit":
        cand = cand.sort_values(f"gap_{sc}", ascending=False)
    elif rule == "district_ratio":
        dd = pd.read_csv(PROC / "district_demand.csv").set_index("district").evs_per_charger
        cand = cand.assign(k=cand.district.map(dd), p=cand["pop"]).sort_values(["k", "p"], ascending=False)
    elif rule == "population":
        cand = cand.sort_values("pop", ascending=False)
    chosen, spent = [], 0.0
    for _, r in cand.iterrows():
        if spent + r.cost <= budget:
            chosen.append(r.site_id)
            spent += r.cost
    return chosen


def flat_grant_ratio_plan(s, budget):
    """The ratio rule as typically applied: a flat capital grant (share of capex) to the largest towns in districts
    with the most EVs per listed charger, one town per district per round."""
    dd = pd.read_csv(PROC / "district_demand.csv").sort_values("evs_per_charger", ascending=False)
    unit = A("station_capex") * A("baseline_subsidy_share")
    towns = s[s.kind == "town"].sort_values("pop", ascending=False)
    queues = {d: list(towns[towns.district == d].site_id) for d in dd.district}
    chosen, spent = [], 0.0
    while spent + unit <= budget and any(queues.values()):
        for d in dd.district:
            if queues[d] and spent + unit <= budget:
                chosen.append(queues[d].pop(0))
                spent += unit
    return chosen, unit


def comparison(s, budget, sc="base", private_entry=1.0, plan=None):
    """Compare our optimiser with simple rules under identical candidates, costs and budget, plus the flat-grant
    ratio rule. private_entry = probability that a profitable (Market) site gets built WITHOUT a grant; additional
    energy from a grant at a Market site = (1 - private_entry) x its energy. Applied identically to every rule."""
    plan = plan or make_plan(s, budget, sc, max_gap_km=0)
    cost = plan["cost"]
    si = s.set_index("site_id")

    def score(ids, grant=None):
        r = si.loc[ids]
        g = pd.Series(grant if grant is not None else cost.set_axis(s.site_id).loc[ids].values, index=r.index)
        cls = r[f"cls_{sc}"]
        add = np.where(cls == "Mandate", 1.0, np.where(cls == "Market", 1 - private_entry, 0.0))
        en = float((r[f"served_{sc}"] * add).sum())
        acc = float((r[f"new_access_{sc}"] * add).sum())
        spent = float(g.sum())
        return dict(sites=len(ids), towns=int((r.kind == "town").sum()), spent_cr=spent / 1e7,
                    to_market_or_served_cr=float(g[cls.isin(["Market", "Covered", "Low demand"])].sum() / 1e7),
                    additional_energy=en, additional_access=acc,
                    energy_per_crore=en / max(spent / 1e7, 1e-9),
                    asp_share=float(g[r.aspirational].sum() / spent) if spent else 0.0,
                    asp_sites=int(r.aspirational.sum()))
    rows = {"Our optimiser": score(plan["chosen"])}
    for rule, label in [("benefit_per_rupee", "Simple rule: benefit per rupee"),
                        ("largest_deficit", "Simple rule: largest unmet demand first"),
                        ("district_ratio", "Simple rule: worst EV-per-charger district first"),
                        ("population", "Simple rule: biggest town first")]:
        rows[label] = score(rule_plan(s, budget, sc, rule, cost))
    flat, unit = flat_grant_ratio_plan(s, budget)
    rows["Flat-grant ratio rule (₹45 lakh per town)"] = score(flat, grant=[unit] * len(flat))
    return pd.DataFrame(rows).T, flat


# ------------------------------------------------------------------ stress test of a FIXED list of sites
def fixed_plan_stress(s, chosen, cases):
    """Support the same committed sites would need in each stress case (sites that turn profitable need 0;
    sites that no longer look needed are flagged for a re-check, not dropped)."""
    from p4_viability import stress_cases
    si = s.set_index("site_id").loc[chosen]
    out = []
    for k, c in stress_cases().items():
        if k not in cases and k != "base":
            continue
        cls = si[f"case_{k}_cls"]
        out.append(dict(case=k, label=c["label"], support_cr=float(si[f"case_{k}_shortfall"].sum() / 1e7),
                        still_mandate=int((cls == "Mandate").sum()), turn_market=int((cls == "Market").sum()),
                        recheck_need=int(cls.isin(["Covered", "Low demand"]).sum())))
    return pd.DataFrame(out)


def no_regret(s, budget, **kw):
    """A site is recommended in a scenario if the market builds it (Market) or the plan funds it."""
    count = pd.Series(0, index=s.site_id)
    for sc in SCENARIOS:
        p = make_plan(s, budget, sc, **kw)
        rec = set(p["chosen"]) | set(s.loc[s[f"cls_{sc}"] == "Market", "site_id"])
        count.loc[list(rec)] += 1
    return count
