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

from common import PROC, RAW, SCENARIOS, SEGMENTS, A, cfg, haversine_km, is_trusted, write_json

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
    # OSM population tags of 1,000 or 5,000 on towns (and < 50,000 on cities) are placeholders, not counts
    # (e.g. Balrampur, Bhinga, Chitrakoot Dham): treat them as missing and flag them for checking
    bad = ((p.place == "town") & (p["pop"] <= 5000)) | ((p.place == "city") & (p["pop"] < 50000))
    p["pop_note"] = np.where(bad, "OSM population " + p["pop"].fillna(0).map("{:,.0f}".format) + " looks like a placeholder: default used",
                             np.where(p["pop"].isna(), "no OSM population: default used", "OSM population tag"))
    p.loc[bad, "pop"] = np.nan
    p.loc[bad, "pop_source"] = "default"
    p["pop"] = np.where(p["pop"].notna(), p["pop"],
                        np.where(p.place == "city", A("default_pop_city"), A("default_pop_town")))
    p["kind"] = "town"
    return p


def expressway_lines():
    """{display name: main carriageway as a LineString in the metric projection (EPSG)} for UP's expressways (OSM)."""
    data = json.loads((RAW / "osm_expressways.json").read_text(encoding="utf-8"))
    lines = {}
    for e in data["elements"]:
        name = e.get("tags", {}).get("name:en") or e.get("tags", {}).get("name", "")
        m = re.search(r"(yamuna|agra.{0,3}lucknow|purvanchal|bundelkhand|ganga|eastern peripheral|gorakhpur link|delhi.{0,3}meerut|kanpur.{0,3}lucknow)", name, re.I)
        if not m or "geometry" not in e:
            continue
        key = re.sub(r"[^a-z]+", " ", m.group(1).lower()).strip()
        lines.setdefault(key, []).append(LineString([(p["lon"], p["lat"]) for p in e["geometry"]]))
    out = {}
    for key, ls in lines.items():
        g = gpd.GeoSeries([unary_union(ls)], crs=4326).to_crs(EPSG).iloc[0]
        merged = linemerge(g) if g.geom_type == "MultiLineString" else g
        parts = list(merged.geoms) if merged.geom_type == "MultiLineString" else [merged]
        nice = key.title().replace("Agra Lucknow", "Agra-Lucknow").replace("Delhi Meerut", "Delhi-Meerut").replace("Kanpur Lucknow", "Kanpur-Lucknow")
        out[nice] = max(parts, key=lambda x: x.length)  # one carriageway is enough for spacing
    return out


def corridor_sites():
    spacing = A("corridor_spacing_km") * 1000
    rows = []
    for nice, main in expressway_lines().items():
        n = int(main.length // spacing)
        for i in range(1, n + 1):
            pt = main.interpolate(i * spacing)
            rows.append(dict(name=f"{nice} Expressway km {i * spacing / 1000:.0f}", x=pt.x, y=pt.y,
                             corridor=f"{nice} Expressway", corridor_len_km=main.length / 1000))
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


def build():
    """Build the candidate-site table (no file written). Reads common.OVERRIDES, so sensitivity runs can call it."""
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
                          pop_source="default", pop_note="district with no OSM town: HQ point at district centre, default population",
                          kind="town", district=d.district))
    if extra:
        g = pd.concat([g, pd.DataFrame(extra)], ignore_index=True)
    g = pd.DataFrame(g.drop(columns="geometry", errors="ignore")).reset_index(drop=True)
    g["area"] = g.apply(area_type, axis=1)
    g["site_id"] = [f"S-{i:04d}" for i in range(len(g))]

    # ---- demand: district EV stock -> urban share (towns) vs rural remainder -> towns by population weight
    # urban share of district EVs = U*u / (U*u + R): U = population of candidate towns, R = rest of the district,
    # u = urban EV ownership multiplier (assumption, stress-tested). The rural remainder is NOT given to any town
    # (a single small town no longer inherits a whole district), and is reported as dispersed demand.
    exps = {"2w": 1.1, "3w": 0.9, "4w": 1.2}
    towns = (g.kind == "town").values
    dd = dd.set_index("district")
    dpop = g.district.map(districts.set_index("district")["pop"]).values
    U = pd.Series(np.where(towns, g["pop"], 0.0)).groupby(g.district.values).transform("sum").values
    U = np.minimum(U, 0.9 * dpop)                     # towns can never hold more than 90% of the district
    R = np.maximum(dpop - U, 0.1 * dpop)
    rural_rows = []
    for seg in SEGMENTS:
        w = np.where(towns, g["pop"].clip(lower=1) ** exps[seg], 0.0)
        wsum = pd.Series(w).groupby(g.district.values).transform("sum").values
        within = w / np.where(wsum > 0, wsum, 1)
        kwh_veh = A(f"km_day_{seg}") * A(f"kwh_km_{seg}")
        for sc in SCENARIOS:
            u = A(f"urban_ev_multiplier_{seg}", sc)
            urban_share = U * u / (U * u + R)
            stock = g.district.map(dd[f"stock_{seg}_{sc}"]).values
            share = np.array([A(f"public_share_{seg}_{a}", sc) if a != "corridor" else 0 for a in g.area])
            evs = np.where(towns, stock * urban_share * within, 0.0)
            g[f"evs_{seg}_{sc}"] = evs
            g[f"d_{seg}_{sc}"] = evs * kwh_veh * share
    for sc in SCENARIOS:  # through-traffic on expressways counted as 4W demand
        g.loc[~towns, f"d_4w_{sc}"] = A("corridor_kwh_day_2025", sc)
        g[f"d2025_{sc}"] = sum(g[f"d_{seg}_{sc}"] for seg in SEGMENTS)
    g["evs_nearby_base"] = sum(g[f"evs_{seg}_base"] for seg in SEGMENTS)
    g["pop_imputed"] = g.pop_source.eq("default")
    # district-level check: EVs assigned to towns vs the rural / dispersed remainder (written for the Requirements tab)
    rd = pd.DataFrame({"district": g.district, "town_evs": g.evs_nearby_base}).groupby("district").town_evs.sum()
    tot = dd[[f"stock_{seg}_base" for seg in SEGMENTS]].sum(axis=1)
    pd.DataFrame({"district": tot.index, "evs_total_base": tot.values,
                  "evs_in_candidate_towns": rd.reindex(tot.index).fillna(0).values}).assign(
        evs_rural_dispersed=lambda x: x.evs_total_base - x.evs_in_candidate_towns).to_csv(PROC / "district_ev_split.csv", index=False)

    # ---- existing PUBLIC supply. Two different quantities, kept separate:
    #   visibility  = how many working public chargers a driver can reach from the site (unsplit, for "access")
    #   capacity    = usable kWh/day; a charger inside several catchments is SHARED between them (no double counting)
    ch_all = pd.read_csv(PROC / "chargers.csv")
    ch = ch_all[ch_all.counts_as_public].reset_index(drop=True)
    radius = g.area.map({"metro": A("radius_metro_km"), "city": A("radius_city_km"),
                         "town": A("radius_town_km"), "corridor": A("corridor_radius_km")}).values
    g["radius_km"] = radius
    hours = A("existing_hours")
    if len(ch):
        dist = haversine_km(g.lat.values[:, None], g.lon.values[:, None], ch.lat.values[None, :], ch.lon.values[None, :])
        inside = dist <= radius[:, None]
        n_cover = inside.sum(axis=0)                                   # how many catchments each charger falls in
        cap = (ch.power_kw * hours * ch.trust).values                    # trust doubles as availability weight
        g["mapped_supply_kwh_day"] = (inside * (cap / np.maximum(n_cover, 1))[None, :]).sum(axis=1)
        g["mapped_station_share"] = (inside / np.maximum(n_cover, 1)[None, :]).sum(axis=1)   # stations counted once
        g["chargers_in_radius"] = inside.sum(axis=1)
        g["trusted_in_radius"] = (inside & is_trusted(ch.trust.values)[None, :]).sum(axis=1)
        g["mapped_working_expected"] = (inside * ch.trust.values[None, :]).sum(axis=1)
        g["nearest_charger_km"] = dist.min(axis=1)
        g["mapped_ids_in_radius"] = ["; ".join(ch.station_id.values[row]) for row in inside]
        mapped_outside = int((n_cover == 0).sum())
    else:
        g["mapped_supply_kwh_day"], g["chargers_in_radius"], g["trusted_in_radius"] = 0.0, 0, 0
        g["mapped_station_share"] = 0.0
        g["mapped_working_expected"], g["nearest_charger_km"], g["mapped_ids_in_radius"] = 0.0, np.nan, ""
        mapped_outside = 0

    # ---- official chargers (MoP district counts, 2,326) whose locations are unknown ("residual").
    # Default: most UP public chargers are oil-company chargers at fuel outlets, so each district's residual is spread
    # evenly over its OSM fuel stations; every station is counted ONCE (shared between overlapping catchments, and
    # fuel stations outside every catchment go to an "outside" bucket). Two alternatives are kept to test the effect.
    off = pd.read_csv(RAW / "official" / "up_district_pcs_2025.csv").set_index("district").pcs
    mapped = ch_all.groupby("district").size()
    residual = (off - mapped.reindex(off.index).fillna(0)).clip(lower=0)
    fj = json.loads((RAW / "osm_fuel.json").read_text(encoding="utf-8"))["elements"]
    fuel = pd.DataFrame([dict(lat=e.get("lat") or e.get("center", {}).get("lat"), lon=e.get("lon") or e.get("center", {}).get("lon")) for e in fj]).dropna()
    fuel = pd.DataFrame(gpd.sjoin(gpd.GeoDataFrame(fuel, geometry=gpd.points_from_xy(fuel.lon, fuel.lat), crs=4326),
                                  districts[["district", "geometry"]], predicate="within").drop(columns="geometry"))
    fuel["stations"] = fuel.district.map(residual).fillna(0) / fuel.district.map(fuel.groupby("district").size())
    fd = haversine_km(g.lat.values[:, None], g.lon.values[:, None], fuel.lat.values[None, :], fuel.lon.values[None, :])
    fin = fd <= radius[:, None]
    f_cover = fin.sum(axis=0)
    kw_off, avail = A("official_station_kw"), A("official_station_trust")
    vis_fuel = (fin * fuel.stations.values[None, :]).sum(axis=1)                       # stations reachable (unsplit)
    cap_fuel = (fin * (fuel.stations.values / np.maximum(f_cover, 1))[None, :]).sum(axis=1)  # stations' capacity share
    # districts without any OSM fuel station: residual spread over towns by population (each town its own share)
    no_fuel = ~g.district.isin(set(fuel.district)).values
    dist_pop = g.district.map(districts.set_index("district")["pop"]).values
    pop_alloc = g.district.map(residual).fillna(0).values * np.where(towns, g["pop"] / dist_pop, 0.0)
    vis_fuel = np.where(no_fuel, pop_alloc, vis_fuel)
    cap_fuel = np.where(no_fuel, pop_alloc, cap_fuel)
    g["official_expected"] = vis_fuel
    g["official_capacity_share"] = cap_fuel
    off_outside = float((fuel.stations.values * (f_cover == 0)).sum())
    nf_res = float(residual[~residual.index.isin(set(fuel.district))].sum())
    nf_placed = float(pop_alloc[no_fuel].sum())
    off_outside += nf_res - nf_placed          # rural remainder of no-fuel-data districts: not in any catchment

    def supply(off_cap):
        return g.mapped_supply_kwh_day.values + off_cap * kw_off * hours * avail

    g["supply_kwh_day"] = supply(cap_fuel)
    g["supply_kwh_day_popalloc"] = supply(pop_alloc)           # alternative 1: residual by town population
    g["supply_kwh_day_mappedonly"] = supply(0.0)               # alternative 2: only mapped chargers count
    g["trusted_expected"] = g.mapped_working_expected + vis_fuel * avail
    g["trusted_expected_popalloc"] = g.mapped_working_expected + pop_alloc * avail
    g["trusted_expected_mappedonly"] = g.mapped_working_expected
    g["aspirational"] = g.district.map(dd["aspirational"]).astype(bool)
    meta = {
        "mapped_public_stations": int(len(ch)), "mapped_outside_all_catchments": mapped_outside,
        "official_total": float(off.sum()), "official_residual": float(residual.sum()),
        "official_residual_outside_all_catchments": off_outside,
        "official_residual_in_districts_without_fuel_data": nf_res,
        "official_residual_no_fuel_placed_in_towns": nf_placed,
        "fuel_stations": int(len(fuel)), "availability_weight_official": avail, "kw_official": kw_off}
    return g, meta


def main():
    g, meta = build()
    write_json("supply_meta.json", meta)
    g.to_csv(PROC / "sites_base.csv", index=False)
    print(f"sites: {len(g)} candidates ({(g.kind=='corridor').sum()} expressway points); "
          f"areas {g.area.value_counts().to_dict()}")


if __name__ == "__main__":
    main()
