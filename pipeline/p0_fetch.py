"""Step 0: download open data for the pilot state into data/raw/ (run once; files are cached).

Sources: OpenStreetMap (Overpass API), geoBoundaries (district polygons),
Wikipedia list of UP districts (Census 2011 population), Open Charge Map (needs API key).
"""
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "aipanda-ev-planner/0.1 (student research prototype)"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
AREA = 'area["ISO3166-2"="IN-UP"][admin_level=4]->.up;'

QUERIES = {
    "osm_chargers": 'nwr["amenity"="charging_station"](area.up);',
    "osm_places": 'node["place"~"^(city|town)$"](area.up);',
    "osm_substations": 'nwr["power"="substation"](area.up);',
    "osm_fuel": 'nwr["amenity"="fuel"](area.up);',
    "osm_bus": 'nwr["amenity"="bus_station"](area.up);',
    "osm_expressways": 'way["highway"~"^(motorway|trunk)$"]["name"~"Yamuna Expressway|Agra.{0,3}Lucknow Expressway|Purvanchal Expressway|Bundelkhand Expressway|Ganga Expressway|Eastern Peripheral|Gorakhpur Link Expressway|Delhi.{0,3}Meerut Expressway|Kanpur.{0,3}Lucknow Expressway",i](area.up);',
}


def overpass(name, body, geom=False):
    out = RAW / f"{name}.json"
    if out.exists() and out.stat().st_size > 100:
        print(f"  {name}: cached")
        return
    q = f"[out:json][timeout:300];{AREA}({body});out {'geom' if geom else 'center'} tags;"
    for url in OVERPASS:
        try:
            r = requests.post(url, data={"data": q}, headers=UA, timeout=360)
            if r.status_code == 200:
                data = r.json()
                data["_fetched"] = str(date.today())
                out.write_text(json.dumps(data), encoding="utf-8")
                print(f"  {name}: {len(data.get('elements', []))} elements")
                return
            print(f"  {name}: HTTP {r.status_code} from {url}")
        except Exception as e:  # noqa: BLE001
            print(f"  {name}: {e} from {url}")
        time.sleep(5)
    print(f"  {name}: FAILED")


def boundaries():
    out = RAW / "districts_geoboundaries.geojson"
    if out.exists():
        print("  districts: cached")
        return
    meta = requests.get("https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/", headers=UA, timeout=60).json()
    url = meta.get("simplifiedGeometryGeoJSON") or meta["gjDownloadURL"]
    r = requests.get(url, headers=UA, timeout=300)
    r.raise_for_status()
    out.write_bytes(r.content)
    (RAW / "districts_geoboundaries_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"  districts: {len(r.content)//1024} KB, licence {meta.get('boundaryLicense')}")


def census_population():
    out = RAW / "up_districts_wikipedia.html"
    if out.exists():
        print("  census: cached")
        return
    r = requests.get("https://en.wikipedia.org/wiki/List_of_districts_of_Uttar_Pradesh", headers=UA, timeout=60)
    r.raise_for_status()
    out.write_text(r.text, encoding="utf-8")
    print("  census: saved")


def open_charge_map():
    key = os.environ.get("OCM_API_KEY")
    out = RAW / "ocm_chargers.json"
    if out.exists():
        print("  ocm: cached")
        return
    if not key:
        print("  ocm: skipped (set OCM_API_KEY to include Open Charge Map)")
        return
    # bounding box of Uttar Pradesh
    params = {"key": key, "countrycode": "IN", "boundingbox": "(23.8,77.0),(30.5,84.7)", "maxresults": 10000, "compact": "true", "verbose": "false"}
    r = requests.get("https://api.openchargemap.io/v3/poi/", params=params, headers=UA, timeout=120)
    r.raise_for_status()
    out.write_text(r.text, encoding="utf-8")
    print(f"  ocm: {len(r.json())} stations")


if __name__ == "__main__":
    only = sys.argv[1:]
    print("Fetching open data into", RAW)
    for name, body in QUERIES.items():
        if not only or name in only:
            overpass(name, body, geom=(name == "osm_expressways"))
            time.sleep(2)
    if not only or "districts" in only:
        boundaries()
    if not only or "census" in only:
        census_population()
    if not only or "ocm" in only:
        open_charge_map()
