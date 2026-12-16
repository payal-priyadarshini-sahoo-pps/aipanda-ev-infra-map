"""Automatic checks before code freeze.   Run:  .venv/Scripts/python.exe tests/sanity_checks.py

Groups: data integrity, model logic, plan engine, scenario consistency (every screen and every site file shows the
ACTIVE scenario's numbers), national layer, and outputs used by the app.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "app"))
from common import PROC, RAW  # noqa: E402
import plan as P  # noqa: E402
from sitefile import site_file_html  # noqa: E402

fails = []
SC = ("low", "base", "high")
SC_NAME = {"low": "low demand", "base": "base", "high": "high demand"}


def check(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    if not ok:
        fails.append(name)


rd = lambda n: json.loads((PROC / n).read_text(encoding="utf-8"))  # noqa: E731

# ------------------------------------------------------------------ data integrity
f = rd("funnel.json")
check("charger funnel shrinks", f["raw_total"] >= f["valid_in_state"] >= f["unique_stations"] >= f["counted_public"])
ch = pd.read_csv(PROC / "chargers.csv")
check("chargers inside a district", (ch.district != "Unknown").all())
check("no implausible station power after cleaning", ch.power_kw.max() < 1000, f"(max {ch.power_kw.max():.0f} kW)")
luck = ch[ch.name.str.contains("Janeshwar", case=False, na=False)]
check("Lucknow 10,800 kW listing corrected and flagged", len(luck) == 0 or (luck.power_kw.max() < 1000 and luck.power_flag.any()))
check("restricted listings not counted as public", not (ch.access.eq("restricted") & ch.counts_as_public).any())
tb = np.where(ch.trust >= 0.65, "high", np.where(ch.trust >= 0.45, "medium", "low"))
check("trust bands follow one rule (0.45 / 0.65)", (tb == ch.trust_band).all())
off = pd.read_csv(RAW / "official/up_district_pcs_2025.csv")
check("official district counts: 75 districts, 2,326 stations", len(off) == 75 and off.pcs.sum() == 2326)

s = pd.read_csv(PROC / "sites.csv")
sm = rd("supply_meta.json")
inside = s.official_capacity_share.sum()
acc = inside + sm["official_residual_outside_all_catchments"]
check("official residual stations counted once (inside + outside = residual)", abs(acc - sm["official_residual"]) < 1.0,
      f"({inside:.1f} + {sm['official_residual_outside_all_catchments']:.1f} vs {sm['official_residual']:.0f})")
check("mapped stations counted once", s.mapped_station_share.sum() <= sm["mapped_public_stations"] - sm["mapped_outside_all_catchments"] + 1e-6,
      f"({s.mapped_station_share.sum():.1f})")
split = pd.read_csv(PROC / "district_ev_split.csv")
check("district EVs = towns + rural/dispersed", np.allclose(split.evs_total_base, split.evs_in_candidate_towns + split.evs_rural_dispersed, rtol=1e-6))

# ------------------------------------------------------------------ model logic
for sc in SC:
    check(f"demand not negative ({sc})", (s[f"demand_{sc}"] >= 0).all())
    check(f"shortfall only for Mandate ({sc})", (s.loc[s[f"cls_{sc}"] != "Mandate", f"shortfall_{sc}"] <= 1e-6).all())
    m = s[s[f"cls_{sc}"] == "Mandate"]
    check(f"capital part <= build cost and parts add up ({sc})",
          (m[f"capital_support_{sc}"] <= m[f"capex_{sc}"] + 1).all()
          and np.allclose(m[f"capital_support_{sc}"] + m[f"operating_gap_{sc}"], m[f"shortfall_{sc}"], atol=1))
    check(f"Market sites have NPV >= 0 ({sc})", (s.loc[s[f"cls_{sc}"] == "Market", f"npv_{sc}"] >= 0).all())
    check(f"first viable year within horizon or empty ({sc})", m[f"first_viable_{sc}"].dropna().between(2026, 2035).all())
check("demand grows to 2030 (base)", (s.demand2030_base >= s.demand_base - 1e-6).all())
check("scenario order low <= base <= high (total demand)", s.demand_low.sum() <= s.demand_base.sum() <= s.demand_high.sum())
check("joint-test probabilities sum to 1", np.allclose(s.p_market + s.p_mandate + s.p_notneeded, 1, atol=1e-6))

# ------------------------------------------------------------------ plan engine
prev = -1
for b in (2, 5, 10, 20, 30):
    p = P.make_plan(s, b * 1e7, "base")
    v = P.plan_view(s, p)
    sm_ = P.summarise(v, p)
    check(f"plan feasible and within budget, Rs {b} cr", sm_["spent_cr"] <= b + 1e-6 and p["status"] == "Optimal",
          f"(spent {sm_['spent_cr']:.2f}, {sm_['sites']} sites)")
    check(f"plan funds only capital-eligible Mandate sites, Rs {b} cr",
          (v.loc[v.action == "Fund", "cls"] == "Mandate").all() and (v.loc[v.action == "Fund", "operating_gap"] <= 0).all())
    check(f"more budget never delivers less energy (Rs {b} cr)", sm_["energy"] >= prev - 1, f"({sm_['energy']:,.0f} kWh/day)")
    prev = sm_["energy"]
cases = ("base", "slow_3w", "low_3w_public", "acdc_split", "combined")
pr = P.make_plan(s, 10e7, "base", mode="robust", cases=cases)
fx = P.fixed_plan_stress(s, pr["chosen"], list(cases[1:]))
check("robust plan stays within budget in every protected case", (fx.support_cr <= 10 + 1e-6).all(), str(fx.support_cr.round(2).tolist()))
p10 = P.make_plan(s, 10e7, "base")
ex = p10["chosen"][:3]
pe = P.make_plan(s, 10e7, "base", exclude=ex)
check("excluded sites are never funded", not set(ex) & set(pe["chosen"]))
check("excluded sites show as Excluded", (P.plan_view(s, pe).set_index("site_id").loc[ex, "action"] == "Excluded").all())
si = s.set_index("site_id")
forced = [i for i in s[s.cls_base == "Mandate"].site_id if i not in p10["chosen"] and si.loc[i, "operating_gap_base"] <= 0][:2]
pf = P.make_plan(s, 10e7, "base", force=forced)
check("committed sites are funded", set(forced) <= set(pf["chosen"]))
big5 = list(s[(s.cls_base == "Mandate") & (s.operating_gap_base <= 0)].nlargest(5, "shortfall_base").site_id)
pi = P.make_plan(s, 0.1e7, "base", force=big5)
check("impossible commitments reported as infeasible", pi["status"] != "Optimal", f"({pi['status']})")
comp, _ = P.comparison(s, 10e7, "base", 1.0, p10)
p_free = P.make_plan(s, 10e7, "base", max_gap_km=0)
ours = P.summarise(P.plan_view(s, p_free), p_free)["energy"]
check("fair comparison: optimiser (no spacing rule, like the simple rules) >= every simple rule on energy",
      ours >= comp.iloc[1:].additional_energy.max() - 1, str(comp.additional_energy.round(0).to_dict()))
cost = 1 - comp.iloc[0].additional_energy / max(ours, 1e-9)
check("expressway spacing rule costs under 5% of energy", cost < 0.05, f"({100 * cost:.1f}%)")

# ------------------------------------------------------------------ scenario consistency (GPT review: site files used base numbers)
bad, n = 0, 0
for sc in SC:
    p = P.make_plan(s, 10e7, sc)
    v = P.plan_view(s, p).set_index("site_id")
    for c in ["cls", "demand", "npv", "shortfall", "design"]:
        a, b = v[c].values, s[f"{c}_{sc}"].values
        bad += int((~((a == b) | (pd.isna(a) & pd.isna(b)))).sum())
    for sid in s.site_id:
        r = si.loc[sid].copy()
        r["site_id"] = sid
        row = v.loc[sid]
        page = site_file_html(r, row, dict(p, reasons={}), "test", "test")
        n += 1
        if (f">{row.cls}</b>" not in page or f"2026: {row.demand:,.0f} kWh/day" not in page
                or f"{SC_NAME[sc]} scenario" not in page):
            bad += 1
check(f"site files and plan rows match the active scenario ({n} site files checked)", bad == 0, f"({bad} mismatches)")

# ------------------------------------------------------------------ national layer
nat = pd.read_csv(PROC / "national_states.csv").set_index("shapeName")
nm = rd("national_meta.json")
check("national: 36 states/UTs, stations sum to 29,277", len(nat) == 36 and nat.public_stations_2025_08_01.sum() == 29277)
check("national: UP 2,326 stations and 378,400 registrations (2024)",
      nat.loc["Uttar Pradesh", "public_stations_2025_08_01"] == 2326 and nm["up_registrations_2024"] == 378400)
check("national: Telangana registrations missing, not zero", pd.isna(nat.loc["Telangana", "ev_registrations_2024"]))

# ------------------------------------------------------------------ outputs used by the app
for fname in ["headline.json", "comparison.json", "stress.json", "uncertainty.json", "validation.json", "requirements_summary.json",
              "lookback.json", "build.json", "budget_curve.json", "sensitivity.json"]:
    check(f"output exists: {fname}", (PROC / fname).exists())
rq = pd.read_csv(PROC / "requirements_district.csv")
check("requirements: 75 districts x 3 scenarios x 3 years", len(rq) == 75 * 9 and rq.groupby(["scenario", "year"]).district.nunique().eq(75).all())
lb = rd("lookback.json")
check("look-back accounts for all 2,326 official stations",
      abs(lb["in_market_sites"] + lb["in_covered_sites"] + lb["in_mandate_sites"] + lb["in_low_demand_sites"]
          + lb["outside_candidate_catchments"] - 2326) < 2)
txt = (ROOT / "app/streamlit_app.py").read_text(encoding="utf-8")
check("app discloses AI assistance", "AI assistance" in txt)
keyhits = [p.name for p in ROOT.rglob("*") if p.is_file() and ".venv" not in p.parts and ".git" not in p.parts and p.suffix in (".py", ".yaml", ".toml", ".md", ".csv", ".json")
           and re.search(r"(?i)(api[_-]?key|key)\s*[=:]\s*['\"]?[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}", p.read_text(encoding="utf-8", errors="ignore")[:2_000_000])]
check("no API key in repository files", not keyhits, str(keyhits))

print(f"\n{len(fails)} check(s) failed: {fails}" if fails else "\nAll checks passed.")
sys.exit(1 if fails else 0)
