"""Step 4: Market vs Mandate economics, for every site, demand scenario and stress case.

Definitions (used everywhere: map, planner, site file, exports, documents):
  D(y)        public charging demand at the site in year y (kWh/day), grown per vehicle segment
  S           usable existing public supply in the catchment (kWh/day, shared, from step 3)
  h           capture factor of a new standard hub:  h = capture * K / (K + S)      (Huff-lite competition)
  q(y)        energy a new hub sells:  pooled design   q = min(K, h * D)
                                       AC/DC split     q = min(K, min(AC, h*(D2W+D3W)) + min(DC, h*D4W))
  NPV(Y)      -capex + sum_{t=1..10} [365 * q(Y+t-1) * ramp_t * (tariff - power cost) - opex] / (1+r)^t
  designs     standard hub (K = 900 kWh/day, 2 x 60 kW DC + 6 x 3.3 kW AC) or small neighbourhood point
              (240 kWh/day, 1 x 30 kW DC + 4 x 3.3 kW AC). Towns get the design with the better business case;
              expressway points always get the standard hub (fast charging for cars).
  needed      2026 unmet demand >= need_gap_share * K_design
              OR (< 0.5 working public chargers expected in reach AND demand >= min_access_demand)
  class       Market (needed, NPV >= 0) | Mandate (needed, NPV < 0) | Covered (not needed: served already)
              | Low demand (no charger in reach but demand below the threshold: not a funding case now)
  shortfall   max(0, -NPV) for Mandate sites  = public support that makes the operator break even
              split into capital part (<= capex) and operating part (> capex: needs redesign, not a grant)
  first viable opening year: first year 2026-2032 in which opening a NEW hub has NPV >= 0 (blank = none by 2032)
  energy (reported): kWh/day in 2028, the third year of operation (full use, no ramp)

Demand scenarios low / base / high change EV numbers, growth, public-charging share, urban share and capture.
Costs and prices stay at base in these scenarios; they are varied in the STRESS CASES below and in step 8.
Output: processed/sites_viability.csv
"""
import numpy as np
import pandas as pd

import common
from common import PROC, SCENARIOS, SEGMENTS, A, assumptions_table, cfg

YEARS = list(range(2025, 2050))
ENERGY_YEAR = 2028


def _tab(key, side):
    return float(assumptions_table().loc[key, side])


def stress_cases():
    """Named stress cases (each = demand scenario + assumption overrides + options). Values come from assumptions.csv."""
    return {
        "base":           dict(label="Base", sc="base"),
        "demand_low":     dict(label="Low demand scenario", sc="low"),
        "slow_3w":        dict(label=f"Slower e-rickshaw growth ({_tab('growth_3w','low'):.0%}/yr)", sc="base",
                               over={"growth_3w": _tab("growth_3w", "low")}),
        "low_3w_public":  dict(label="Fewer e-rickshaws charge in public", sc="base", share3w="low"),
        "acdc_split":     dict(label="Slow and fast plugs cannot be shared (AC/DC split)", sc="base", acdc=True),
        "cost_high":      dict(label="Higher build and running cost", sc="base",
                               over={"station_capex": _tab("station_capex", "high"), "opex_per_year": _tab("opex_per_year", "high"),
                                     "small_capex": _tab("small_capex", "high"), "small_opex_per_year": _tab("small_opex_per_year", "high")}),
        "margin_low":     dict(label="Lower charging margin (price down, power cost up)", sc="base",
                               over={"tariff": _tab("tariff", "low"), "energy_cost": _tab("energy_cost", "high")}),
        "combined":       dict(label="Combined: slower e-rickshaw growth + fewer public + AC/DC split", sc="base",
                               over={"growth_3w": _tab("growth_3w", "low")}, share3w="low", acdc=True),
    }


def growth_factors(sc):
    out = {}
    for seg in SEGMENTS:
        g, f, fac = A(f"growth_{seg}", sc), 1.0, {}
        for y in YEARS:
            fac[y] = f
            f *= 1 + (g if y < 2032 else g * A("ev_growth_after_2032_factor"))
        out[seg] = fac
    return out


def seg_demand(s, sc, share3w=None):
    """2025 demand per segment (Series), optionally with the 3W public share moved to its low value."""
    d = {seg: s[f"d_{seg}_{sc}"].copy() for seg in SEGMENTS}
    if share3w:
        ratio = s.area.map(lambda a: _tab(f"public_share_3w_{a}", share3w) / _tab(f"public_share_3w_{a}", sc)
                           if a != "corridor" else 1.0)
        d["3w"] = d["3w"] * ratio
    return d


def demand_table(d, gf):
    """sites x years, per segment."""
    return {seg: pd.DataFrame({y: d[seg] * gf[seg][y] for y in YEARS}, index=d[seg].index) for seg in SEGMENTS}


DESIGNS = {
    "standard": dict(K="station_capacity_kwh_day", capex="station_capex", opex="opex_per_year",
                     ac="ac_pool_kwh_day", dc="dc_pool_kwh_day", label="Standard hub (2 x 60 kW DC + 6 x 3.3 kW AC)"),
    "small": dict(K="small_capacity_kwh_day", capex="small_capex", opex="small_opex_per_year",
                  ac="small_ac_pool_kwh_day", dc="small_dc_pool_kwh_day", label="Neighbourhood point (1 x 30 kW DC + 4 x 3.3 kW AC)"),
}


def served(Dseg, s, sc, supply, acdc=False, design="standard"):
    d = DESIGNS[design]
    K = A(d["K"])
    capture = np.where(s.kind == "corridor", 1.0, A("hub_capture_share", sc))
    h = capture * K / (K + supply)
    if not acdc:
        D = Dseg["2w"] + Dseg["3w"] + Dseg["4w"]
        return D.mul(h, axis=0).clip(upper=K)
    ac = (Dseg["2w"] + Dseg["3w"]).mul(h, axis=0).clip(upper=A(d["ac"]))
    dc = Dseg["4w"].mul(h, axis=0).clip(upper=A(d["dc"]))
    return (ac + dc).clip(upper=K)


def npv_open_in(q, year, design="standard"):
    d = DESIGNS[design]
    L, r = int(A("station_life")), A("discount_rate")
    margin = A("tariff") - A("energy_cost")
    total = -A(d["capex"]) * np.ones(len(q))
    for t in range(1, L + 1):
        ramp = A("ramp_year1") if t == 1 else A("ramp_year2") if t == 2 else 1.0
        total += (365 * q[year + t - 1].values * ramp * margin - A(d["opex"])) / (1 + r) ** t
    return total


def evaluate(s, sc="base", over=None, share3w=None, acdc=False, supply_col="supply_kwh_day",
             access_col="trusted_expected", tipping=True):
    """Economics of every site for one demand scenario / stress case. Returns a DataFrame indexed like s."""
    saved = dict(common.OVERRIDES)
    common.OVERRIDES.update(over or {})
    try:
        plan = cfg()["plan_year"]
        gf = growth_factors(sc)
        Dseg = demand_table(seg_demand(s, sc, share3w), gf)
        D = Dseg["2w"] + Dseg["3w"] + Dseg["4w"]
        supply = s[supply_col].values
        corridor = (s.kind == "corridor").values
        q = {k: served(Dseg, s, sc, supply, acdc, k) for k in DESIGNS}
        npv = {k: npv_open_in(q[k], plan, k) for k in DESIGNS}
        small_ok = (~corridor) & (npv["small"] > npv["standard"])
        design = np.where(small_ok, "small", "standard")
        K = np.where(small_ok, A("small_capacity_kwh_day"), A("station_capacity_kwh_day"))
        capex = np.where(small_ok, A("small_capex"), A("station_capex"))
        qq = q["standard"].where(~pd.Series(small_ok, index=s.index), q["small"], axis=0)
        n = np.where(small_ok, npv["small"], npv["standard"])
        gap = (D[plan] - supply).clip(lower=0)
        no_access = s[access_col].values < 0.5
        big_gap = gap.values >= A("need_gap_share") * K
        needed = big_gap | (no_access & (D[plan].values >= A("min_access_demand_kwh_day")))
        cls = np.where(needed, np.where(n >= 0, "Market", "Mandate"), np.where(no_access, "Low demand", "Covered"))
        short = np.where(cls == "Mandate", -n, 0.0)
        out = pd.DataFrame(index=s.index)
        out["design"] = design
        out["demand"] = D[plan]
        out["demand2027"], out["demand2030"] = D[2027], D[2030]
        out["demand_ac"] = (Dseg["2w"] + Dseg["3w"])[plan]
        out["demand_dc"] = Dseg["4w"][plan]
        out["gap"] = gap
        out["gap2027"] = (D[2027] - supply).clip(lower=0)
        out["gap2030"] = (D[2030] - supply).clip(lower=0)
        out["served"] = qq[ENERGY_YEAR]
        out["served_open"] = qq[plan] * A("ramp_year1")
        out["npv"] = n
        out["npv_standard"], out["npv_small"] = npv["standard"], np.where(corridor, np.nan, npv["small"])
        out["cls"] = cls
        out["needed"] = needed
        out["shortfall"] = short
        out["capex"] = capex
        out["capital_support"] = np.minimum(short, capex)
        out["operating_gap"] = np.maximum(short - capex, 0.0)
        if tipping:
            tip = pd.Series(np.nan, index=s.index)
            for y in reversed(cfg()["tipping_years"]):
                ny = np.where(small_ok, npv_open_in(q["small"], y, "small"), npv_open_in(q["standard"], y, "standard"))
                tip = tip.where(~(ny >= 0), y)
            out["first_viable"] = np.where(cls == "Market", plan, np.where(cls == "Mandate", tip, np.nan))
        # EV owners gaining their first nearby working public charger
        veh_kwh_4w = A("km_day_4w") * A("kwh_km_4w")
        evs = sum(s[f"evs_{seg}_{sc}"] for seg in SEGMENTS) if f"evs_2w_{sc}" in s else s.evs_nearby_base
        out["new_access"] = np.where(corridor, qq[ENERGY_YEAR] / veh_kwh_4w, np.where(no_access, evs, 0.0))
        return out
    finally:
        common.OVERRIDES.clear()
        common.OVERRIDES.update(saved)


SCEN_COLS = ["design", "capex", "npv_standard", "npv_small", "demand", "demand2027", "demand2030", "demand_ac", "demand_dc", "gap", "gap2027", "gap2030", "served",
             "served_open", "npv", "cls", "needed", "shortfall", "capital_support", "operating_gap", "first_viable", "new_access"]
CASE_COLS = ["cls", "shortfall", "npv", "served", "needed", "design"]


def compute(s, supply_col="supply_kwh_day", access_col="trusted_expected", cases=True):
    s = s.copy()
    K = A("station_capacity_kwh_day")
    new = {}
    for sc in SCENARIOS:
        e = evaluate(s, sc, supply_col=supply_col, access_col=access_col)
        for c in SCEN_COLS:
            new[f"{c}_{sc}"] = e[c]
        new[f"hubs_{sc}"] = np.ceil(e.gap / K).astype(int)            # standard-hub equivalents of the 2026 gap
        new[f"hubs2027_{sc}"] = np.ceil(e.gap2027 / K).astype(int)
        new[f"hubs2030_{sc}"] = np.ceil(e.gap2030 / K).astype(int)
    if cases:
        for key, c in stress_cases().items():
            e = evaluate(s, c["sc"], c.get("over"), c.get("share3w"), c.get("acdc", False),
                         supply_col=supply_col, access_col=access_col, tipping=False)
            for col in CASE_COLS:
                new[f"case_{key}_{col}"] = e[col]
    new["access_gap"] = s[access_col] < 0.5
    s = pd.concat([s.drop(columns=[c for c in new if c in s.columns]), pd.DataFrame(new, index=s.index)], axis=1)
    return s


def main():
    s = compute(pd.read_csv(PROC / "sites_base.csv"))
    s.to_csv(PROC / "sites_viability.csv", index=False)
    print("viability (base):", s.cls_base.value_counts().to_dict(),
          f"| Mandate shortfall total Rs {s.shortfall_base.sum()/1e7:,.1f} cr "
          f"(capital part {s.capital_support_base.sum()/1e7:,.1f} cr; {int((s.operating_gap_base > 0).sum())} sites need more than capex)",
          "| by scenario:", {sc: s[f'cls_{sc}'].value_counts().to_dict() for sc in ('low', 'high')})


if __name__ == "__main__":
    main()
