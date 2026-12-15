"""Step 3: candidate sites and their demand / existing supply.

Candidates: every OSM city and town, one site per district that has none, and points
every N km along the expressways. Each site gets public charging demand (kWh/day, 2025,
per segment and scenario) and the trust-weighted capacity of existing chargers nearby.
Output: processed/sites_base.csv
"""
import json
import re

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString
from shapely.ops import linemerge, unary_union

from common import PROC, RAW, SCENARIOS, SEGMENTS, A, cfg, haversine_km

EPSG = cfg()["utm_epsg"]


def _pop(v):
    try:
        return float(re.sub(r"[^\d.]", "", str(v)))
    except ValueError:
        return np.nan


def place_sites():
    data = json.loads((RAW / "osm_places.json").read_text(encoding="utf-8"))
    rows = []
    for e in data["elements"]:
        t = e.get("tags", {})
        name = t.get("name:en") or t.get("name")
        if not name:
            continue
        pop = _pop(t.get("population"))
        rows.append(dict(name=name, place=t.get("place"), lat=e["lat"], lon=e["lon"], pop=pop,
                         pop_source="OSM" if pd.notna(pop) else "default"))
    p = pd.DataFrame(rows)
    p["pop"] = np.where(p["pop"].notna(), p["pop"],
                        np.where(p.place == "city", A("default_pop_city"), A("default_pop_town")))
    p["kind"] = "town"
    return p


def corridor_sites():
    data = json.loads((RAW / "osm_expressways.json").read_text(encoding="utf-8"))
    lines = {}
    for e in data["elements"]:
        name = e.get("tags", {}).get("name:en") or e.get("tags", {}).get("name", "")
        m = re.search(r"(yamuna|agra.{0,3}lucknow|purvanchal|bundelkhand|ganga|eastern peripheral|gorakhpur link|delhi.{0,3}meerut|kanpur.{0,3}lucknow)", name, re.I)
        if not m or "geometry" not in e:
            continue
        key = m.group(1).lower().replace("-", " ").replace("agra lucknow", "agra-lucknow")
        key = {"agra–lucknow": "agra-lucknow"}.get(key, key)
        lines.setdefault(key, []).append(LineString([(p["lon"], p["lat"]) for p in e["geometry"]]))
    spacing = A("corridor_spacing_km") * 1000
    rows = []
    for key, ls in lines.items():
        g = gpd.GeoSeries([unary_union(ls)], crs=4326).to_crs(EPSG).iloc[0]
        merged = linemerge(g) if g.geom_type == "MultiLineString" else g
        parts = list(merged.geoms) if merged.geom_type == "MultiLineString" else [merged]
        main = max(parts, key=lambda x: x.length)  # one carriageway is enough for spacing
        n = int(main.length // spacing)
        for i in range(1, n + 1):
            pt = main.interpolate(i * spacing)
            rows.append(dict(name=f"{key.title()} Expressway km {i * spacing / 1000:.0f}", x=pt.x, y=pt.y,
                             corridor=f"{key.title()} Expressway", corridor_len_km=main.length / 1000))
    if not rows:
        return pd.DataFrame()
    c = gpd.GeoDataFrame(rows, geometry=gpd.points_from_xy([r["x"] for r in rows], [r["y"] for r in rows]), crs=EPSG).to_crs(4326)
    c["lat"], c["lon"] = c.geometry.y, c.geometry.x
    c["kind"], c["place"], c["pop"], c["pop_source"] = "corridor", "expressway", 0.0, "n/a"
    return pd.DataFrame(c.drop(columns=["geometry", "x", "y"]))


def area_type(row):
    if row.kind == "corridor":
        return "corridor"
    if row["pop"] >= 1_000_000:
        return "metro"
    if row.place == "city" or row["pop"] >= 100_000:
        return "city"
    return "town"


def main():
    districts = gpd.read_file(PROC / "districts.geojson")
    dd = pd.read_csv(PROC / "district_demand.csv")
    s = pd.concat([place_sites(), corridor_sites()], ignore_index=True)
    g = gpd.GeoDataFrame(s, geometry=gpd.points_from_xy(s.lon, s.lat), crs=4326)
    g = gpd.sjoin(g, districts[["district", "geometry"]], how="inner", predicate="within").drop(columns="index_right")

    # one fallback site for districts with no town in OSM
    have = set(g[g.kind == "town"].district)
    extra = []
    for _, d in districts[~districts.district.isin(have)].iterrows():
        pt = d.geometry.representative_point()
        extra.append(dict(name=f"{d.hq} (district HQ)", place="town", lat=pt.y, lon=pt.x, pop=A("default_pop_town"),
                          pop_source="default", kind="town", district=d.district))
    if extra:
        g = pd.concat([g, pd.DataFrame(extra)], ignore_index=True)
    g = pd.DataFrame(g.drop(columns="geometry", errors="ignore")).reset_index(drop=True)
    g["area"] = g.apply(area_type, axis=1)
    g["site_id"] = [f"S-{i:04d}" for i in range(len(g))]

    # ---- demand: district stock allocated to its towns by population weight
    exps = {"2w": 1.1, "3w": 0.9, "4w": 1.2}
    towns = g.kind == "town"
    dd = dd.set_index("district")
    for seg in SEGMENTS:
        w = np.where(towns, g["pop"].clip(lower=1) ** exps[seg], 0.0)
        wsum = pd.Series(w).groupby(g.district).transform("sum").values
        kwh_veh = A(f"km_day_{seg}") * A(f"kwh_km_{seg}")
        for sc in SCENARIOS:
            stock = g.district.map(dd[f"stock_{seg}_{sc}"]).values
            share = np.array([A(f"public_share_{seg}_{a}", sc) if a != "corridor" else 0 for a in g.area])
            g[f"d_{seg}_{sc}"] = np.where(towns, stock * w / np.where(wsum > 0, wsum, 1) * kwh_veh * share, 0.0)
    for sc in SCENARIOS:  # through-traffic on expressways counted as 4W demand
        g.loc[~towns, f"d_4w_{sc}"] = A("corridor_kwh_day_2025", sc)
        g[f"d2025_{sc}"] = sum(g[f"d_{seg}_{sc}"] for seg in SEGMENTS)
    g["evs_nearby_base"] = sum(
        np.where(towns, g.district.map(dd[f"stock_{seg}_base"]).values * np.where(towns, g["pop"].clip(lower=1) ** exps[seg], 0)
                 / np.where(pd.Series(np.where(towns, g["pop"].clip(lower=1) ** exps[seg], 0)).groupby(g.district).transform("sum").values > 0,
                            pd.Series(np.where(towns, g["pop"].clip(lower=1) ** exps[seg], 0)).groupby(g.district).transform("sum").values, 1), 0)
        for seg in SEGMENTS)

    # ---- existing supply within the catchment radius (trust-weighted kWh/day)
    ch = pd.read_csv(PROC / "chargers.csv")
    radius = g.area.map({"metro": A("radius_metro_km"), "city": A("radius_city_km"),
                         "town": A("radius_town_km"), "corridor": A("corridor_radius_km")}).values
    if len(ch):
        dist = haversine_km(g.lat.values[:, None], g.lon.values[:, None], ch.lat.values[None, :], ch.lon.values[None, :])
        inside = dist <= radius[:, None]
        cap = (ch.power_kw * A("existing_hours") * ch.trust).values
        g["supply_kwh_day"] = (inside * cap[None, :]).sum(axis=1)
        g["chargers_in_radius"] = inside.sum(axis=1)
        g["trusted_in_radius"] = (inside & (ch.trust.values[None, :] >= 0.45)).sum(axis=1)
        g["nearest_charger_km"] = dist.min(axis=1)
    else:
        g["supply_kwh_day"], g["chargers_in_radius"], g["trusted_in_radius"], g["nearest_charger_km"] = 0.0, 0, 0, np.nan
    g["radius_km"] = radius

    # ---- official chargers (MoP district counts) whose locations are not mapped: most UP public chargers are
    # oil-company chargers at fuel stations, so they are placed at OSM fuel stations of the district (proxy)
    off = pd.read_csv(RAW / "official" / "up_district_pcs_2025.csv").set_index("district").pcs
    mapped = ch.groupby("district").size() if len(ch) else pd.Series(dtype=float)
    unmapped = (off - mapped.reindex(off.index).fillna(0)).clip(lower=0)
    fj = json.loads((RAW / "osm_fuel.json").read_text(encoding="utf-8"))["elements"]
    fuel = pd.DataFrame([dict(lat=e.get("lat") or e.get("center", {}).get("lat"), lon=e.get("lon") or e.get("center", {}).get("lon")) for e in fj]).dropna()
    fuel = gpd.sjoin(gpd.GeoDataFrame(fuel, geometry=gpd.points_from_xy(fuel.lon, fuel.lat), crs=4326),
                     districts[["district", "geometry"]], predicate="within")
    fd = haversine_km(g.lat.values[:, None], g.lon.values[:, None], fuel.lat.values[None, :], fuel.lon.values[None, :])
    same = g.district.values[:, None] == fuel.district.values[None, :]
    f_in = ((fd <= radius[:, None]) & same).sum(axis=1)
    f_tot = g.district.map(fuel.groupby("district").size()).fillna(0).values
    pop_share = np.where(towns, g["pop"], 0) / pd.Series(np.where(towns, g["pop"], 0)).groupby(g.district).transform("sum").replace(0, 1).values
    share = np.where(f_tot > 0, f_in / np.where(f_tot > 0, f_tot, 1), pop_share)
    g["official_expected"] = g.district.map(unmapped).fillna(0).values * share
    t_off = A("official_station_trust")
    g["supply_kwh_day"] = g.supply_kwh_day + g.official_expected * A("official_station_kw") * A("existing_hours") * t_off
    g["trusted_expected"] = g.trusted_in_radius + g.official_expected * t_off
    g["aspirational"] = g.district.map(dd["aspirational"]).astype(bool)
    g.to_csv(PROC / "sites_base.csv", index=False)
    print(f"sites: {len(g)} candidates ({(g.kind=='corridor').sum()} expressway points); "
          f"areas {g.area.value_counts().to_dict()}")


if __name__ == "__main__":
    main()
