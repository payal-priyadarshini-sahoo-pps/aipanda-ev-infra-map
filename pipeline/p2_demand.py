"""Step 2: EV stock by district and segment.

Uses VAHAN if the team has added it, otherwise a documented population-based proxy.

VAHAN input (preferred):
  data/raw/vahan/vahan_up.csv        columns: rto_code (or district), year, segment (2w/3w/4w), registrations
  data/raw/vahan/rto_to_district.csv columns: rto_code, district   (not needed if vahan_up.csv has 'district')
Output: processed/district_demand.csv
"""
import geopandas as gpd
import numpy as np
import pandas as pd

from common import PROC, RAW, SCENARIOS, SEGMENTS, A, write_json

MIN_TRAIN = 20
EPS = 1e-5


def district_features(d):
    c = d.geometry.to_crs(3857).centroid.to_crs(4326)
    lat, lon = c.y.values, c.x.values
    r = np.pi / 180
    a = np.sin((lat - 28.61) * r / 2) ** 2 + np.cos(lat * r) * np.cos(28.61 * r) * np.sin((lon - 77.21) * r / 2) ** 2
    dist = 6371 * 2 * np.arcsin(np.sqrt(a))
    return pd.DataFrame({"log_pop": np.log(d["pop"].values), "log_density": np.log(d.density.values),
                         "aspirational": d.aspirational.astype(float).values, "lat": lat, "lon": lon,
                         "log_dist_delhi": np.log(dist)}, index=d.district.values)


def ml_shares(d, weights, vsh, cov):
    try:
        from scipy.stats import spearmanr
        from sklearn.linear_model import RidgeCV
        from sklearn.model_selection import LeaveOneOut, cross_val_predict
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        print("ml: scikit-learn not installed, population proxy kept for uncovered districts")
        return None
    if int(cov.sum()) < MIN_TRAIN:
        print(f"ml: only {int(cov.sum())} VAHAN districts (< {MIN_TRAIN}), population proxy kept")
        return None
    feats = district_features(d)
    names = d.district.values
    tr = np.where(cov.values)[0]
    te = np.where(~cov.values)[0]
    mk = lambda: make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 2, 25)))  # noqa: E731
    pred, val, rows = {}, {}, []
    for seg in SEGMENTS:
        y = np.log(vsh[seg].reindex(names[tr]).values + EPS)
        X = feats.iloc[tr].values
        loo = cross_val_predict(mk(), X, y, cv=LeaveOneOut())
        w = weights[seg].values[tr]
        base = np.zeros(len(tr))
        for i in range(len(tr)):
            m = np.ones(len(tr), bool)
            m[i] = False
            k = np.exp(y[m]).sum() / w[m].sum()
            base[i] = np.log(k * w[i] + EPS)
        act = np.exp(y)
        val[seg] = {
            "model": {"spearman": float(spearmanr(loo, y)[0]), "rmse_log": float(np.sqrt(np.mean((loo - y) ** 2))),
                      "median_abs_pct_err": float(np.median(np.abs(np.exp(loo) - act) / act))},
            "population_proxy": {"spearman": float(spearmanr(base, y)[0]), "rmse_log": float(np.sqrt(np.mean((base - y) ** 2))),
                                 "median_abs_pct_err": float(np.median(np.abs(np.exp(base) - act) / act))}}
        model = mk().fit(X, y)
        pred[seg] = pd.Series(np.exp(model.predict(feats.iloc[te].values)), index=names[te])
        for dist_, v in pred[seg].items():
            rows.append({"district": dist_, "segment": seg, "predicted_share": v})
    write_json("ml_validation.json", {"model": "Ridge regression on log registration share (standardised features, alpha by internal leave-one-out)",
                                      "features": list(feats.columns), "trained_on_districts": int(len(tr)),
                                      "predicted_districts": [str(x) for x in names[te]], "leave_one_out": val})
    pd.DataFrame(rows).to_csv(PROC / "ml_predictions.csv", index=False)
    for seg in SEGMENTS:
        v = val[seg]
        print(f"ml {seg}: leave-one-out median error model {100 * v['model']['median_abs_pct_err']:.0f}% vs population proxy "
              f"{100 * v['population_proxy']['median_abs_pct_err']:.0f}%")
    return pred


def vahan_stock():
    f = RAW / "vahan" / "vahan_up.csv"
    if not f.exists():
        return None
    v = pd.read_csv(f).rename(columns=str.lower)
    v["segment"] = v.segment.str.lower().str.replace(" ", "")
    if "district" not in v.columns:
        m = pd.read_csv(RAW / "vahan" / "rto_to_district.csv").rename(columns=str.lower)
        v = v.merge(m, on="rto_code", how="left")
        unmatched = v[v.district.isna()].rto_code.unique()
        if len(unmatched):
            print("WARNING: RTO codes without district:", list(unmatched)[:20])
        v = v.dropna(subset=["district"])
    v = v[v.year <= 2025]
    stock = v.groupby(["district", "segment"]).registrations.sum().unstack(fill_value=0)
    return stock.reindex(columns=SEGMENTS, fill_value=0)


def main():
    d = gpd.read_file(PROC / "districts.geojson")
    ch = pd.read_csv(PROC / "chargers.csv")
    out = d[["district", "pop", "density", "aspirational"]].copy()
    med = out.density.median()
    weights = {
        "2w": out["pop"] * (out.density / med) ** 0.5,
        "3w": out["pop"],
        "4w": out["pop"] * (out.density / med) ** 0.8,
    }
    vs = vahan_stock()
    source = "VAHAN" if vs is not None else "PROXY"
    # district share of the state total, per segment: population proxy, replaced by VAHAN registration shares for
    # districts covered by downloaded RTO files (p0_vahan); the remainder is spread over the other districts by proxy
    share = {seg: weights[seg] / weights[seg].sum() for seg in SEGMENTS}
    vf, n_vahan, n_ml = PROC / "vahan_shares.csv", 0, 0
    if vs is None and vf.exists():
        vsh = pd.read_csv(vf).set_index("district")
        cov = out.district.isin(vsh.index)
        n_vahan = int(cov.sum())
        chk = []
        ml = ml_shares(d, weights, vsh, cov)
        for seg in SEGMENTS:
            obs = out.district.map(vsh[seg])
            rest = max(1 - obs[cov].sum(), 0)
            w = weights[seg].where(~cov, 0)
            if ml is not None:
                w = out.district.map(ml[seg]).where(~cov, 0).fillna(0)
            new_share = obs.where(cov, rest * w / w.sum())
            chk.append(pd.DataFrame({"district": out.district[cov], "segment": seg, "proxy_share": share[seg][cov],
                                     "vahan_share": new_share[cov]}))
            share[seg] = new_share
        c = pd.concat(chk)
        c["ratio_vahan_to_proxy"] = c.vahan_share / c.proxy_share
        c.to_csv(PROC / "vahan_check.csv", index=False)
        source = f"VAHAN_PARTIAL ({n_vahan} districts)"
        n_ml = int((~cov).sum()) if ml is not None else 0
        print(f"demand: VAHAN shares used for {n_vahan} districts; proxy for the rest. Check: processed/vahan_check.csv")
    for seg in SEGMENTS:
        for sc in SCENARIOS:
            if vs is not None:
                out[f"stock_{seg}_{sc}"] = out.district.map(vs[seg]).fillna(0)
            else:
                total = A(f"stock_{seg}_2025", sc)
                out[f"stock_{seg}_{sc}"] = total * share[seg]
    out["stock_source"] = source
    out["evs_base"] = sum(out[f"stock_{s}_base"] for s in SEGMENTS)
    trusted = ch[ch.trust >= 0.45].groupby("district").size()
    off = pd.read_csv(RAW / "official" / "up_district_pcs_2025.csv").set_index("district").pcs
    out["chargers_mapped"] = out.district.map(ch.groupby("district").size()).fillna(0).astype(int)
    out["chargers_official"] = out.district.map(off).fillna(0).astype(int)
    out["chargers_all"] = out[["chargers_official", "chargers_mapped"]].max(axis=1)
    out["chargers_trusted"] = out.district.map(trusted).fillna(0).astype(int)
    out["evs_per_charger"] = out.evs_base / (out.chargers_all + 1)
    out.to_csv(PROC / "district_demand.csv", index=False)
    write_json("demand_meta.json", {"stock_source": source, "evs_state_base": float(out.evs_base.sum()), "vahan_districts": n_vahan,
                                    "ml_districts": n_ml})
    print(f"demand: source={source}, state EVs (base) = {out.evs_base.sum():,.0f}")


if __name__ == "__main__":
    main()
