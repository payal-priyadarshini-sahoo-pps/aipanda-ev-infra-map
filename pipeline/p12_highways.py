"""Step 12: expressways against the Ministry of Power charging norms.

MoP "Guidelines for Installation and Operation of Electric Vehicle Charging Infrastructure-2024" (17.09.2024):
  * at least one public charging station every 20 km on BOTH sides of highways and roads;
  * for long-range and heavy-duty EVs (buses, trucks), at least one fast charging station every 100 km on EACH side.
For every UP expressway (same OSM main carriageway as the candidate sites of step 3) this step lays out the stops the
norm asks for and describes each one:
  host town      nearest candidate town (where land, power and amenities are) and its road-blind distance
  district       district the stop lies in
  known charger  nearest mapped public charger, and whether one is within 2 km (open data: a small share of real stations)
The plan status of each stop (is a funded or private hub nearby?) depends on the budget and is added in the app.
Outputs: highway_stops.csv, highways.geojson, highways_meta.json
"""
import json

import geopandas as gpd
import numpy as np
import pandas as pd

from common import PROC, haversine_km, write_json
from p3_sites import EPSG, expressway_lines

ANY_KM, HEAVY_KM, NEAR_KM, FAST_KW = 20, 100, 2.0, 50


def main():
    lines = expressway_lines()
    s = pd.read_csv(PROC / "sites.csv")
    towns = s[s.kind == "town"].reset_index(drop=True)
    ch = pd.read_csv(PROC / "chargers.csv")
    ch = ch[ch.counts_as_public].reset_index(drop=True)
    districts = gpd.read_file(PROC / "districts.geojson")[["district", "geometry"]].to_crs(4326)

    rows, feats = [], []
    for name, main_line in lines.items():
        L = main_line.length
        corridor = f"{name} Expressway"
        for step, kind in ((ANY_KM, "every 20 km"), (HEAVY_KM, "every 100 km, heavy vehicles")):
            for i in range(1, int(L // (step * 1000)) + 1):
                pt = main_line.interpolate(i * step * 1000)
                rows.append(dict(corridor=corridor, km=i * step, norm=kind, x=pt.x, y=pt.y))
        g = gpd.GeoSeries([main_line], crs=EPSG).to_crs(4326).simplify(0.002).iloc[0]
        feats.append({"type": "Feature", "properties": {"corridor": corridor, "length_km": round(L / 1000, 1)},
                      "geometry": json.loads(gpd.GeoSeries([g]).to_json())["features"][0]["geometry"]})
    st = gpd.GeoDataFrame(rows, geometry=gpd.points_from_xy([r["x"] for r in rows], [r["y"] for r in rows]), crs=EPSG).to_crs(4326)
    st["lat"], st["lon"] = st.geometry.y, st.geometry.x
    st = gpd.sjoin(st, districts, how="left", predicate="within").drop(columns="index_right")
    st = st.drop_duplicates(subset=["corridor", "km", "norm"])

    d_town = haversine_km(st.lat.values[:, None], st.lon.values[:, None], towns.lat.values[None, :], towns.lon.values[None, :])
    j = d_town.argmin(axis=1)
    st["host_town"] = towns.name.values[j]
    st["host_town_site"] = towns.site_id.values[j]
    st["host_town_km"] = d_town.min(axis=1).round(1)
    if len(ch):
        d_ch = haversine_km(st.lat.values[:, None], st.lon.values[:, None], ch.lat.values[None, :], ch.lon.values[None, :])
        st["nearest_charger_km"] = d_ch.min(axis=1).round(1)
        st["nearest_charger"] = ch.name.values[d_ch.argmin(axis=1)]
        st["known_charger_2km"] = (d_ch <= NEAR_KM).any(axis=1)
        fast = (ch.power_kw >= FAST_KW).values
        st["known_fast_charger_2km"] = ((d_ch <= NEAR_KM) & fast[None, :]).any(axis=1)
    else:
        st["nearest_charger_km"], st["nearest_charger"] = np.nan, ""
        st["known_charger_2km"] = st["known_fast_charger_2km"] = False
    st["stations_for_norm"] = 2           # one on each side of the road
    out = pd.DataFrame(st.drop(columns=["geometry", "x", "y"])).sort_values(["corridor", "norm", "km"])
    out.to_csv(PROC / "highway_stops.csv", index=False)
    (PROC / "highways.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")

    by = []
    for c, g in out.groupby("corridor"):
        a, h = g[g.norm == "every 20 km"], g[g.norm != "every 20 km"]
        by.append(dict(corridor=c, length_km=float(next(f["properties"]["length_km"] for f in feats if f["properties"]["corridor"] == c)),
                       stops_20km=int(len(a)), stations_20km=int(2 * len(a)), stops_100km=int(len(h)), stations_100km=int(2 * len(h)),
                       stops_with_known_charger=int(a.known_charger_2km.sum()), stops_with_known_fast=int(h.known_fast_charger_2km.sum()),
                       districts=sorted(set(g.district.dropna()))))
    write_json("highways_meta.json", {
        "norm_source": "Ministry of Power, Guidelines for Installation and Operation of Electric Vehicle Charging Infrastructure-2024 (17.09.2024)",
        "norm_any_km": ANY_KM, "norm_heavy_km": HEAVY_KM, "near_km": NEAR_KM, "fast_kw": FAST_KW,
        "geometry_source": "OpenStreetMap expressway ways (main carriageway); distances along the line",
        "caveat": ("Known chargers come from open data (OpenStreetMap, Open Charge Map), which lists only a small share of "
                   "UP's official stations, so 'no known charger' means 'not confirmed', not 'none'."),
        "by_corridor": by,
        "totals": dict(length_km=round(sum(b["length_km"] for b in by)), stations_20km=sum(b["stations_20km"] for b in by),
                       stations_100km=sum(b["stations_100km"] for b in by))})
    t = sum(b["stations_20km"] for b in by), sum(b["stations_100km"] for b in by)
    print(f"highways: {len(by)} expressways, {t[0]} stations for the 20 km norm, {t[1]} heavy-vehicle fast stations for the 100 km norm")


if __name__ == "__main__":
    main()
