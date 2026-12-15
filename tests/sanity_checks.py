"""Automatic checks before code freeze. Run:  .venv/Scripts/python.exe tests/sanity_checks.py"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from common import PROC  # noqa: E402
import p5_optimise as opt  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    if not ok:
        fails.append(name)


f = json.loads((PROC / "funnel.json").read_text())
check("charger funnel shrinks", f["raw_total"] >= f["valid_in_state"] >= f["unique_stations"] >= f["high_trust"], str(f))
ch = pd.read_csv(PROC / "chargers.csv")
check("chargers inside a district", (ch.district != "Unknown").all())
off = pd.read_csv(ROOT / "data/raw/official/up_district_pcs_2025.csv")
check("official district charger counts loaded (75 districts, 2,326)", len(off) == 75 and off.pcs.sum() == 2326)
print(f"[INFO] mapped charger points: {len(ch)} (more with an Open Charge Map key or team lists)")

s = pd.read_csv(PROC / "sites.csv")
for sc in ("low", "base", "high"):
    check(f"demand not negative ({sc})", (s[f"demand_{sc}"] >= 0).all())
check("demand grows to 2030 (base)", (s.demand2030_base >= s.demand_base - 1e-6).all())
check("scenario order low <= base <= high (demand total)", s.demand_low.sum() <= s.demand_base.sum() <= s.demand_high.sum())
big = s[s.area.isin(["metro", "city"])]
check("big cities mostly Market", (big.cls == "Market").mean() >= 0.7, f"({(big.cls == 'Market').mean():.0%})")
check("subsidy only for Mandate", (s.loc[s.cls != "Mandate", "vgf_base"] == 0).all())
check("auction ceiling >= expected subsidy", (s.vgf_ceiling >= s.vgf_base - 1e-6).all())
m = s[s.cls == "Mandate"]
check("tipping years within 2026-2032 or empty", m.tipping_year.dropna().between(2026, 2032).all())
check("pessimistic tipping not earlier than base",
      ((m.tip_low.isna()) | (m.tipping_year.isna()) | (m.tip_low >= m.tipping_year)).all())

for b in (5, 20, 50, 100):
    r = opt.compare(s, b * 1e7, "base")
    check(f"optimiser stays within budget (Rs {b} cr)", r["ours_spent_cr"] <= b + 1e-6, f"(spent {r['ours_spent_cr']:.2f})")
served = [opt.compare(s, b * 1e7, "base")["ours_extra_kwh"] for b in (10, 20, 40)]
check("more budget never delivers less", served == sorted(served), str([round(x) for x in served]))

h = json.loads((PROC / "headline.json").read_text())
check("headline file has X and Y", "X_per_100" in h and "Y_new_towns" in h, f"X={h['X_per_100']} Y={h['Y_new_towns']}")
print(f"\n{len(fails)} check(s) failed: {fails}" if fails else "\nAll checks passed.")
