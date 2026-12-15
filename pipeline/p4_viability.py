"""Step 4: Market vs Mandate.

For every candidate site and scenario:
  demand D(y)   = public charging demand in year y (kWh/day), grown per segment
  served q(y)   = min(K, capture * D(y) * K / (K + S))        Huff-lite: a new hub of size K competes
                                                                with existing trusted supply S
  NPV(Y)        = -capex + sum_t [365*q*ramp*(tariff - energy cost) - opex] / (1+r)^t, opening in year Y
  needed        = unmet demand >= need_gap_share * K  OR  no trusted charger within the catchment
  class         = Covered (not needed) | Market (needed, NPV >= 0) | Mandate (needed, NPV < 0)
  subsidy (VGF) = max(0, -NPV) for Mandate sites
  auction ceiling = subsidy in the low-demand scenario (upper bound for a reverse auction)
  tipping year  = first opening year 2026-2032 with NPV >= 0 (no subsidy needed from then on)
Output: processed/sites_viability.csv
"""
import numpy as np
import pandas as pd

from common import PROC, SCENARIOS, SEGMENTS, A, cfg

YEARS = list(range(2025, 2050))


def growth_factors(sc):
    """factor[seg][year] relative to 2025."""
    out = {}
    for seg in SEGMENTS:
        g, f, fac = A(f"growth_{seg}", sc), 1.0, {}
        for y in YEARS:
            fac[y] = f
            f *= 1 + (g if y < 2032 else g * A("ev_growth_after_2032_factor"))
        out[seg] = fac
    return out


def demand_by_year(s, sc, gf):
    """DataFrame sites x years of public demand (kWh/day)."""
    return pd.DataFrame({y: sum(s[f"d_{seg}_{sc}"] * gf[seg][y] for seg in SEGMENTS) for y in YEARS}, index=s.index)


def served(D, s, sc):
    K = A("station_capacity_kwh_day")
    capture = np.where(s.kind == "corridor", 1.0, A("hub_capture_share", sc))
    S = s.supply_kwh_day.values
    return D.mul(capture * K / (K + S), axis=0).clip(upper=K)


def npv_open_in(q, year):
    """NPV for a station opening in `year`, using served-demand table q (sites x years)."""
    L, r = int(A("station_life")), A("discount_rate")
    margin = A("tariff") - A("energy_cost")
    total = -A("station_capex") * np.ones(len(q))
    for t in range(1, L + 1):
        ramp = A("ramp_year1") if t == 1 else A("ramp_year2") if t == 2 else 1.0
        cf = 365 * q[year + t - 1].values * ramp * margin - A("opex_per_year")
        total += cf / (1 + r) ** t
    return total


def compute(s):
    s = s.copy()
    K = A("station_capacity_kwh_day")
    plan = cfg()["plan_year"]
    for sc in SCENARIOS:
        gf = growth_factors(sc)
        D = demand_by_year(s, sc, gf)
        q = served(D, s, sc)
        gap = (D[plan] - s.supply_kwh_day).clip(lower=0)
        access_gap = (s.trusted_expected < 0.5)       # no working public charger expected in the catchment
        needed = (gap >= A("need_gap_share") * K) | access_gap
        npv = npv_open_in(q, plan)
        cls = np.where(~needed, "Covered", np.where(npv >= 0, "Market", "Mandate"))
        tip = pd.Series(np.nan, index=s.index)
        for y in reversed(cfg()["tipping_years"]):
            tip = tip.where(~(npv_open_in(q, y) >= 0), y)
        s[f"demand_{sc}"] = D[plan]
        s[f"demand2030_{sc}"] = D[2030]
        s[f"gap_{sc}"] = gap
        s[f"served_{sc}"] = q[plan + 1]          # first full year after opening
        s[f"npv_{sc}"] = npv
        s[f"cls_{sc}"] = cls
        s[f"vgf_{sc}"] = np.where(cls == "Mandate", -npv, 0.0)
        # tipping year per scenario: Market = already profitable at opening; Mandate = first profitable year (NaN = after 2032)
        s[f"tip_{sc}"] = np.where(cls == "Market", plan, np.where(cls == "Mandate", tip, np.nan))
    s["access_gap"] = s.trusted_expected < 0.5
    s["hubs_needed"] = np.ceil(s.gap_base / K).astype(int)
    s["cls"] = s.cls_base
    s["vgf_base"] = s.vgf_base
    s["vgf_ceiling"] = np.where(s.cls == "Mandate", np.maximum(s.vgf_low, s.vgf_base), 0.0)
    s["tipping_year"] = np.where(s.cls == "Mandate", s.tip_base, np.nan)
    s["tipping_low"] = s.tip_low      # pessimistic demand -> later
    s["tipping_high"] = s.tip_high    # optimistic demand  -> earlier
    # EV owners who get their first nearby trusted public charger
    veh_kwh_4w = A("km_day_4w") * A("kwh_km_4w")
    s["new_access_evs"] = np.where(s.kind == "corridor", s.served_base / veh_kwh_4w,
                                   np.where(s.access_gap, s.evs_nearby_base, 0.0))
    return s


def main():
    s = compute(pd.read_csv(PROC / "sites_base.csv"))
    s.to_csv(PROC / "sites_viability.csv", index=False)
    print("viability:", s.cls.value_counts().to_dict(),
          f"| Mandate subsidy total (base) Rs {s.vgf_base.sum()/1e7:,.1f} cr",
          f"| tipping years: {s.tipping_year.value_counts(dropna=False).sort_index().to_dict()}")


if __name__ == "__main__":
    main()
