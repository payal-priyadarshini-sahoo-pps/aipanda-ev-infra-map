"""Step 9: validation against independent observations, record influence and the verify-first queue.

V1 District test   official charger counts per district (2,326, measured by BEE/MoP) vs our modelled public demand.
                   Rank correlation, compared with a population-only benchmark. Independent of our charger data.
V2 Revealed market sites WITH a mapped public charger (OSM/OCM, private operators' own choices) vs the business case
                   computed WITHOUT any existing supply (so the observation does not enter the prediction). ROC-AUC.
V3 Registrations   our implied gross additions (net stock growth + e-rickshaw replacement) vs MoRTH-reported 2024 UP
                   EV registrations (378,400).
Influence test     remove each mapped charger in turn (and restore each flagged power value) -> which sites change class?
Allocation test    unmapped official chargers placed by fuel stations (default) / by population / not placed, and
                   their working share 25% / 49% / 75% -> which sites change action?
Verify-first queue sites whose recommendation changes under any of these, ranked by money and people affected.
Outputs: validation.json, record_influence.csv, verify_queue.csv, fieldcheck_sample.csv, sites.csv (verify columns)
"""
import numpy as np
import pandas as pd

from common import PROC, A, SEGMENTS, cfg, haversine_km, write_json
import p4_viability
import plan as P


def spearman(a, b):
    return float(pd.Series(a).rank().corr(pd.Series(b).rank()))


def auc(score, label):
    score, label = np.asarray(score, float), np.asarray(label, bool)
    pos, neg = score[label], score[~label]
    if len(pos) == 0 or len(neg) == 0:
        return None
    ranks = pd.Series(np.concatenate([pos, neg])).rank().values
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def main():
    s = pd.read_csv(PROC / "sites.csv")
    dd = pd.read_csv(PROC / "district_demand.csv")
    ch = pd.read_csv(PROC / "chargers.csv")
    budget = cfg()["default_budget_crore"] * 1e7
    out = {}

    # ---- V1 district test
    dem = s[s.kind == "town"].groupby("district").d2025_base.sum()
    d = dd.set_index("district").assign(model_demand=dem).fillna({"model_demand": 0})
    out["V1_district"] = dict(
        n=int(len(d)),
        spearman_model_demand_vs_official_chargers=spearman(d.model_demand, d.chargers_official),
        spearman_population_vs_official_chargers=spearman(d["pop"], d.chargers_official),
        spearman_evs_vs_official_chargers=spearman(d.evs_base, d.chargers_official),
        reading=("District EV estimate ranks districts about as well as population (both ~0.65). Town-level public demand "
                 "ranks lower (~0.54) because rural EVs are deliberately kept out of town catchments and official counts "
                 "also include highway and rural stations."),
        note="Official counts are independent measurements (BEE/MoP). Higher = our demand ranks districts the way operators actually built.")

    # ---- V2 revealed market (towns and cities only; prediction made with existing supply set to zero)
    t = s[s.kind == "town"].copy()
    t["zero"] = 0.0
    t["one"] = 0.0
    e0 = p4_viability.evaluate(t, "base", supply_col="zero", access_col="one", tipping=False)
    has = t.chargers_in_radius > 0
    out["V2_revealed_market"] = dict(
        sites=int(len(t)), sites_with_mapped_charger=int(has.sum()),
        auc_npv_without_supply=auc(e0.npv, has), auc_population_only=auc(t["pop"], has),
        share_with_charger_predicted_market=float((e0.npv[has] >= 0).mean()) if has.any() else None,
        share_without_charger_predicted_market=float((e0.npv[~has] >= 0).mean()),
        note="Small sample (mapped chargers are sparse); read as directional evidence, not proof.")

    # ---- V3 registrations consistency
    implied = sum(A(f"stock_{g}_2025") * A(f"growth_{g}") for g in SEGMENTS)
    retire = A("stock_3w_2025") / 5          # e-rickshaw replacement (~5-year battery/vehicle life)
    out["V3_registrations"] = dict(
        implied_net_stock_growth=float(implied), implied_3w_replacements=float(retire),
        implied_gross_additions=float(implied + retire), morth_reported_2024=378400,
        ratio=float((implied + retire) / 378400),
        note="Registrations count new vehicles incl. replacements; stock growth is net. Same order of magnitude = consistent.")

    # ---- influence of each mapped charger + restoring the raw value of flagged power records
    base_v = P.plan_view(s, P.make_plan(s, budget, "base"))
    base_cls = s.cls_base.values
    infl = []
    pub = ch[ch.counts_as_public].reset_index(drop=True)
    radius = s.radius_km.values
    hours = A("existing_hours")
    dist = haversine_km(s.lat.values[:, None], s.lon.values[:, None], pub.lat.values[None, :], pub.lon.values[None, :])
    inside = dist <= radius[:, None]
    n_cover = np.maximum(inside.sum(axis=0), 1)
    for j, r in pub.iterrows():
        for what, kw in [("removed", 0.0)] + ([("raw power restored", r.raw_power_kw)] if r.power_flag else []):
            d2 = s.copy()
            delta = (kw - r.power_kw) * hours * r.trust / n_cover[j]
            d2["supply_kwh_day"] = s.supply_kwh_day + inside[:, j] * delta
            if what == "removed":
                d2["trusted_expected"] = s.trusted_expected - inside[:, j] * r.trust
            e = p4_viability.evaluate(d2, "base", tipping=False)
            flip = e.cls.values != base_cls
            infl.append(dict(station_id=r.station_id, name=r["name"], district=r.district, test=what,
                             power_kw=r.power_kw, raw_power_kw=r.raw_power_kw, power_note=r.power_note,
                             sites_changing_class=int(flip.sum()),
                             changes="; ".join(f"{s.name.iat[i]}: {base_cls[i]} -> {e.cls.values[i]}" for i in np.where(flip)[0][:5])))
    infl = pd.DataFrame(infl).sort_values("sites_changing_class", ascending=False)
    infl.to_csv(PROC / "record_influence.csv", index=False)

    # ---- allocation / working-share alternatives -> action changes
    alts = {}
    kw_h = A("official_station_kw") * hours
    for name, sup, acc in [("official chargers placed by population", "supply_kwh_day_popalloc", "trusted_expected_popalloc"),
                           ("official chargers not placed (mapped only)", "supply_kwh_day_mappedonly", "trusted_expected_mappedonly")]:
        alts[name] = p4_viability.evaluate(s, "base", supply_col=sup, access_col=acc, tipping=False).cls.values
    for w in (0.25, 0.75):
        d2 = s.copy()
        d2["supply_kwh_day"] = s.mapped_supply_kwh_day + s.official_capacity_share * kw_h * w
        d2["trusted_expected"] = s.mapped_working_expected + s.official_expected * w
        alts[f"working share of unmapped official chargers {w:.0%}"] = p4_viability.evaluate(d2, "base", tipping=False).cls.values
    reasons = [[] for _ in range(len(s))]
    for name, c in alts.items():
        for i in np.where(c != base_cls)[0]:
            reasons[i].append(f"{name}: {base_cls[i]} -> {c[i]}")
    for _, r in infl[infl.sites_changing_class > 0].iterrows():
        for part in r.changes.split("; "):
            nm = part.split(":")[0]
            idx = np.where(s.name.values == nm)[0]
            for i in idx:
                reasons[i].append(f"one charger record ({r['name']}, {r.test})")
    for i in np.where(s.pop_source.eq("default") & s.kind.eq("town"))[0]:
        if base_v.action.iat[i] in ("Fund", "Invite"):
            reasons[i].append("population is a default value")
    for i in np.where(s.stability.eq("Uncertain"))[0]:
        reasons[i].append(f"class uncertain in joint test (P Market {s.p_market.iat[i]:.0%}, P Mandate {s.p_mandate.iat[i]:.0%})")
    s["verify_reasons"] = ["; ".join(dict.fromkeys(r)) for r in reasons]
    s["verify_first"] = s.verify_reasons.str.len() > 0
    n_r = s.verify_reasons.str.count("; ").add(1).where(s.verify_first, 0)
    strong = s.verify_reasons.str.contains("one charger record|uncertain in joint test", regex=True)
    s["verify_level"] = np.select([s.verify_first & ((n_r >= 2) | strong), s.verify_first], ["High", "Medium"], "")
    stake = np.where(base_v.action.eq("Fund"), base_v.shortfall, 0) + np.where(base_v.action.eq("Invite"), A("station_capex"), 0)
    s["verify_priority"] = np.where(s.verify_first, (stake / 1e5 + s.evs_nearby_base / 1000) * np.where(s.verify_level == "High", 10, 1), 0)
    q = s[s.verify_first].assign(action=base_v.action[s.verify_first].values).sort_values("verify_priority", ascending=False)
    q[["site_id", "name", "district", "kind", "cls_base", "action", "shortfall_base", "evs_nearby_base", "verify_level", "verify_reasons"]].to_csv(
        PROC / "verify_queue.csv", index=False)
    s.to_csv(PROC / "sites.csv", index=False)

    # ---- field-check list: top verify-first sites (ask: is there a working public charger within reach?) + mapped chargers
    top = q.head(25)[["site_id", "name", "district", "lat", "lon"]].assign(
        kind="verify-first site: ask district office / nearest fuel stations whether a public charger works here",
        station_id=lambda x: x.site_id)
    mapped = ch[["station_id", "name", "district", "lat", "lon"]].assign(kind="mapped charger: is it working and public?")
    pd.concat([top.drop(columns="site_id"), mapped], ignore_index=True).assign(
        result="", method="", date_time="", notes="").to_csv(PROC / "fieldcheck_sample.csv", index=False)

    out["influence"] = dict(records_tested=int(len(pub)), records_that_change_a_class=int((infl.groupby("station_id").sites_changing_class.max() > 0).sum()),
                            top=infl.head(5)[["name", "test", "sites_changing_class", "changes"]].to_dict(orient="records"))
    out["allocation_tests"] = {k: int((v != base_cls).sum()) for k, v in alts.items()}
    out["verify_first_sites"] = int(s.verify_first.sum())
    out["verify_high"] = int((s.verify_level == "High").sum())
    out["verify_first_funded_or_invited"] = int((s.verify_first & base_v.action.isin(["Fund", "Invite"])).sum())
    write_json("validation.json", out)
    v1, v2 = out["V1_district"], out["V2_revealed_market"]
    print(f"validation: V1 rho(model demand, official chargers) = {v1['spearman_model_demand_vs_official_chargers']:.2f} "
          f"(population only {v1['spearman_population_vs_official_chargers']:.2f}); V2 AUC = {v2['auc_npv_without_supply']} "
          f"(population only {v2['auc_population_only']}) on {v2['sites_with_mapped_charger']} sites; "
          f"V3 ratio {out['V3_registrations']['ratio']:.2f}; allocation tests {out['allocation_tests']}; "
          f"verify-first {out['verify_first_sites']} sites, {out['verify_high']} high ({out['verify_first_funded_or_invited']} funded/invited)")


if __name__ == "__main__":
    main()
