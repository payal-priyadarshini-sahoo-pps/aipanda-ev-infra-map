"""Step 1: unified charger map.

Reads every charger source, keeps points inside the state, assigns the district,
merges duplicates and gives each station a trust score (0-1).

Sources:
  data/raw/osm_chargers.json          OpenStreetMap (p0_fetch)
  data/raw/ocm_chargers.json          Open Charge Map (p0_fetch, needs OCM_API_KEY)
  data/raw/manual_chargers/*.csv      lists collected by the team from operator apps
      columns: name, operator, lat, lon, power_kw, connectors, source, last_verified (YYYY-MM-DD)
Outputs: processed/chargers.csv, processed/districts.geojson, processed/funnel.json
"""
import json
import re
from datetime import date, datetime

import geopandas as gpd
import numpy as np
import pandas as pd
from rapidfuzz import fuzz

from common import PROC, RAW, A, cfg, haversine_km, write_json

TODAY = date.today()


# ---------------------------------------------------------------- districts
def load_districts():
    st = gpd.read_file(RAW / "states_geoboundaries.geojson")
    state = st[st.shapeName.str.lower() == cfg()["state_name"].lower()].geometry.iloc[0]
    d = gpd.read_file(RAW / "districts_geoboundaries.geojson")
    d = d[d.geometry.representative_point().within(state)].copy()
    d["district"] = d.shapeName.replace(cfg()["district_aliases"])

    census = pd.read_html(RAW / "up_districts_wikipedia.html")[0]
    census.columns = ["code", "district", "hq", "formed", "pop", "area", "density", "division", "map"]
    census = census.dropna(subset=["district"])[["district", "hq", "pop", "area", "density", "division"]]
    d = d.merge(census, on="district", how="left")
    missing = d[d["pop"].isna()].district.tolist()
    if missing:
        raise SystemExit(f"Districts without census match, add to district_aliases: {missing}")
    d["aspirational"] = d.district.isin(cfg()["aspirational_districts"])
    d = d[["district", "hq", "division", "pop", "area", "density", "aspirational", "geometry"]].reset_index(drop=True)
    d.to_file(PROC / "districts.geojson", driver="GeoJSON")
    return d, state


# ---------------------------------------------------------------- sources
def _kw_from_osm(tags):
    vals = []
    for k, v in tags.items():
        if k.endswith(":output") or k == "charging_station:output":
            m = re.search(r"([\d.]+)\s*kw", v.lower())
            if m:
                vals.append(float(m.group(1)))
    if not vals:
        return np.nan
    try:
        n = int(float(tags.get("capacity", 1)))
    except ValueError:
        n = 1
    return max(vals) * max(1, min(n, 10))


def load_osm():
    f = RAW / "osm_chargers.json"
    if not f.exists():
        return pd.DataFrame()
    data = json.loads(f.read_text(encoding="utf-8"))
    rows = []
    for e in data["elements"]:
        t = e.get("tags", {})
        lat = e.get("lat") or e.get("center", {}).get("lat")
        lon = e.get("lon") or e.get("center", {}).get("lon")
        status_bad = any(k.startswith(("disused", "abandoned", "construction")) for k in t) or t.get("operational_status") in ("closed", "non-operational")
        rows.append(dict(src="OSM", src_id=f"osm/{e['type']}/{e['id']}", name=t.get("name", ""),
                         operator=t.get("operator") or t.get("brand") or "", lat=lat, lon=lon,
                         power_kw=_kw_from_osm(t), status_bad=status_bad, verified=None,
                         fetched=data.get("_fetched")))
    return pd.DataFrame(rows)


def load_ocm():
    f = RAW / "ocm_chargers.json"
    if not f.exists():
        return pd.DataFrame()
    ref = RAW / "ocm_referencedata.json"
    ops = {}
    if ref.exists():
        ops = {o["ID"]: o.get("Title", "") for o in json.loads(ref.read_text(encoding="utf-8")).get("Operators", [])}
    rows = []
    for p in json.loads(f.read_text(encoding="utf-8")):
        a = p.get("AddressInfo", {})
        conns = p.get("Connections") or []
        kw = sum((c.get("PowerKW") or 0) * (c.get("Quantity") or 1) for c in conns) or np.nan
        status = p.get("StatusTypeID")
        verified = p.get("DateLastVerified") or p.get("DateLastStatusUpdate")
        rows.append(dict(src="OCM", src_id=f"ocm/{p.get('ID')}", name=a.get("Title", ""),
                         operator=ops.get(p.get("OperatorID"), "") if p.get("OperatorID") not in (None, 1) else "", lat=a.get("Latitude"), lon=a.get("Longitude"),
                         power_kw=kw, status_bad=status in (100, 150, 200, 210),
                         verified=verified[:10] if verified else None, fetched=None))
    return pd.DataFrame(rows)


def load_manual():
    folder = RAW / "manual_chargers"
    frames = []
    for f in sorted(folder.glob("*.csv")) if folder.exists() else []:
        m = pd.read_csv(f)
        m = m.rename(columns=str.lower)
        frames.append(pd.DataFrame(dict(
            src=m.get("source", pd.Series([f.stem] * len(m))).fillna(f.stem).astype(str),
            src_id=[f"{f.stem}/{i}" for i in range(len(m))], name=m.get("name", "").fillna(""),
            operator=m.get("operator", "").fillna(""), lat=m["lat"], lon=m["lon"],
            power_kw=m.get("power_kw", np.nan), status_bad=False,
            verified=m.get("last_verified"), fetched=None)))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


# ---------------------------------------------------------------- dedupe + trust
def dedupe(df):
    """Greedy clustering: <50 m always the same station; 50-150 m if names or operators match."""
    n = len(df)
    lat, lon = df.lat.values, df.lon.values
    names = df.name.fillna("").str.lower().values
    ops = df.operator.fillna("").str.lower().values
    cluster = -np.ones(n, dtype=int)
    cid = 0
    for i in range(n):
        if cluster[i] >= 0:
            continue
        cluster[i] = cid
        d = haversine_km(lat[i], lon[i], lat, lon) * 1000
        for j in np.where((d < 150) & (cluster < 0))[0]:
            same = d[j] < 50 or (names[i] and names[j] and fuzz.token_set_ratio(names[i], names[j]) >= 60) \
                or (ops[i] and ops[i] == ops[j])
            if same:
                cluster[j] = cid
        cid += 1
    df = df.assign(cluster=cluster)
    return df


def trust_score(g):
    srcs = g.src.nunique()
    s = {1: 0.40, 2: 0.70}.get(srcs, 0.85)
    if (g.operator.fillna("") != "").any():
        s += 0.05
    if g.power_kw.notna().any():
        s += 0.05
    if (g.name.fillna("") != "").any():
        s += 0.05
    v = pd.to_datetime(g.verified, errors="coerce").max()
    if pd.notna(v):
        age = (pd.Timestamp(TODAY) - v).days / 365
        s += 0.10 if age < 1 else (0.05 if age < 2 else -0.05)
    if g.status_bad.any():
        s *= 0.3
    return round(min(s, 1.0), 2)


def main():
    districts, state = load_districts()
    raw = pd.concat([load_osm(), load_ocm(), load_manual()], ignore_index=True)
    funnel = {"raw_by_source": raw.src.value_counts().to_dict(), "raw_total": int(len(raw))}

    raw = raw.dropna(subset=["lat", "lon"])
    pts = gpd.GeoDataFrame(raw, geometry=gpd.points_from_xy(raw.lon, raw.lat), crs=4326)
    pts = pts[pts.within(state)].copy()
    funnel["valid_in_state"] = int(len(pts))

    pts = dedupe(pts.reset_index(drop=True))
    rows = []
    for cid, g in pts.groupby("cluster"):
        best = g.sort_values("power_kw", ascending=False).iloc[0]
        rows.append(dict(
            station_id=f"CH-{cid:05d}", name=next((x for x in g.name if x), "Unnamed charger"),
            operator=next((x for x in g.operator if x), ""), lat=g.lat.mean(), lon=g.lon.mean(),
            power_kw=best.power_kw if pd.notna(best.power_kw) else np.nan,
            power_known=pd.notna(best.power_kw), sources="+".join(sorted(g.src.unique())),
            n_sources=g.src.nunique(), n_records=len(g), status_bad=bool(g.status_bad.any()),
            trust=trust_score(g)))
    ch = pd.DataFrame(rows)
    ch["power_kw"] = ch.power_kw.fillna(A("existing_kw_default"))
    ch["trust_band"] = pd.cut(ch.trust, [-1, 0.45, 0.65, 2], labels=["low", "medium", "high"]).astype(str)
    gch = gpd.GeoDataFrame(ch, geometry=gpd.points_from_xy(ch.lon, ch.lat), crs=4326)
    gch = gpd.sjoin(gch, districts[["district", "geometry"]], how="left", predicate="within").drop(columns="index_right")
    gch["district"] = gch.district.fillna("Unknown")
    gch.drop(columns="geometry").to_csv(PROC / "chargers.csv", index=False)

    funnel.update(unique_stations=int(len(ch)), duplicates_removed=int(funnel["valid_in_state"] - len(ch)),
                  high_trust=int((ch.trust_band == "high").sum()), medium_trust=int((ch.trust_band == "medium").sum()),
                  low_trust=int((ch.trust_band == "low").sum()), built=str(datetime.now())[:16])
    write_json("funnel.json", funnel)
    print("chargers:", funnel)


if __name__ == "__main__":
    main()
