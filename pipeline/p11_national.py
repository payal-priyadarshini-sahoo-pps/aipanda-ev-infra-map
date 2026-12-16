"""Step 11: national screening layer (36 states / UTs), built directly from official replies to Parliament.

Sources (PDFs in data/raw/official, parsed here so every number is traceable):
  MoRTH Lok Sabha USQ 3172 (07.08.2025)  Annexure I: EVs registered in 2023 and 2024 (VAHAN; Telangana not on VAHAN)
                                          Annexure II: public charging stations by state as on 01.08.2025 (BEE), total 29,277
  MHI Lok Sabha USQ 2567                  fast / slow chargers installed in the last five years (total 29,151)
  Open Charge Map export                  public, operational listings with coordinates (a SAMPLE, not a count)
Indicator: 2024 EV registrations per public station (a dated pressure screen: annual flow / installed stations,
NOT fleet size or utilisation). Detailed Market vs Mandate planning is done for the UP pilot.
Output: processed/national_states.csv, national_meta.json
"""
import json
import re

import geopandas as gpd
import numpy as np
import pandas as pd

from common import PROC, RAW, write_json

PM_EDRIVE_CR = 2000.0   # PM E-DRIVE allocation for public charging, pan-India (MHI RS USQ 3910, LS USQ 2567)

ALIAS = {"Jammu and Kashmir": "Jammu & Kashmir", "Andaman And Nicobar Islands": "Andaman & Nicobar",
         "Andaman & Nicobar Island": "Andaman & Nicobar", "Jharkand": "Jharkhand",
         "UT of Dadra & Nagar Haveli & Daman & Diu": "Dadra and Nagar Haveli and Daman and Diu",
         "Dadra and Nagar Haveli and Daman and Diu": "Dadra and Nagar Haveli and Daman and Diu",
         "Lakshwadeep": "Lakshadweep", "Pondicherry": "Puducherry", "Jammu And Kashmir": "Jammu & Kashmir"}


def parse_3172():
    txt = (RAW / "official" / "lsau3172.txt").read_text(encoding="utf-8", errors="ignore")
    ann1 = txt[txt.index("State/UT 2023 2024"):txt.index("01.08.2025:")]
    reg = {}
    pending = None
    for line in ann1.splitlines()[1:]:
        m = re.match(r"^(.*?)\s*(\d+)\s+(\d+)\s*$", line.strip())
        if m:
            name = m.group(1).strip() or pending
            if name:
                reg[ALIAS.get(name, name)] = (int(m.group(2)), int(m.group(3)))
            pending = None
        elif line.strip():
            pending = (pending + " " if pending else "") + line.strip()
    # rows printed without a name in the text layer (name on separate lines in the PDF)
    reg.setdefault("Andaman & Nicobar", (26, 82))
    if (9747, 13366) in reg.values() and "Jammu & Kashmir" not in reg:
        reg["Jammu & Kashmir"] = (9747, 13366)
    if (160, 492) in reg.values() and "Dadra and Nagar Haveli and Daman and Diu" not in reg:
        reg["Dadra and Nagar Haveli and Daman and Diu"] = (160, 492)
    reg = {k: v for k, v in reg.items() if not re.search(r"\d", k)}
    ann2 = txt[txt.index("01.08.2025:"):]
    pcs = {}
    for m in re.finditer(r"(\d+)\s+([A-Za-z&.' ]+?)\s+(\d[\d,]*)(?=\s+\d+\s+[A-Za-z]|\s+Grand)", ann2.replace("\n", " ")):
        name = m.group(2).strip()
        pcs[ALIAS.get(name, name)] = int(m.group(3).replace(",", ""))
    total = int(re.search(r"Grand Total\s+([\d,]+)", ann2).group(1).replace(",", ""))
    return reg, pcs, total


def parse_2567():
    txt = (RAW / "official" / "lsauq_2567.txt").read_text(encoding="utf-8", errors="ignore")
    txt = txt[txt.index("Annexure"):].replace("\n", " ")
    out = {}
    for m in re.finditer(r"\d+\s+([A-Za-z&. ]+?)\s+([\d,]+)\s+(\d+)\s+(\d+)(?=\s)", txt):
        name = m.group(1).strip()
        out[ALIAS.get(name, name.title().replace(" And ", " and "))] = (int(m.group(2).replace(",", "")), int(m.group(3)), int(m.group(4)))
    return out


def main():
    st = gpd.read_file(RAW / "states_geoboundaries.geojson")[["shapeName", "geometry"]]
    reg, pcs, total = parse_3172()
    fs = parse_2567()
    df = st[["shapeName"]].copy()
    df["public_stations_2025_08_01"] = df.shapeName.map(pcs)
    df["ev_registrations_2023"] = df.shapeName.map(lambda n: reg.get(n, (np.nan, np.nan))[0])
    df["ev_registrations_2024"] = df.shapeName.map(lambda n: reg.get(n, (np.nan, np.nan))[1])
    df["reg2024_per_station"] = df.ev_registrations_2024 / df.public_stations_2025_08_01
    df["growth_2023_2024"] = df.ev_registrations_2024 / df.ev_registrations_2023 - 1
    df["installed_5yr"] = df.shapeName.map(lambda n: fs.get(n, (np.nan,) * 3)[0])
    df["fast_5yr"] = df.shapeName.map(lambda n: fs.get(n, (np.nan,) * 3)[1])
    df["slow_5yr"] = df.shapeName.map(lambda n: fs.get(n, (np.nan,) * 3)[2])
    df["fast_share"] = df.fast_5yr / df.installed_5yr
    df["registration_status"] = np.where(df.ev_registrations_2024.isna(), "Not on VAHAN in this release", "Reported")
    # Open Charge Map sample: public (or unknown) and not reported closed
    pois = json.loads((RAW / "ocm_chargers.json").read_text(encoding="utf-8"))
    pts = pd.DataFrame([dict(lat=p["AddressInfo"]["Latitude"], lon=p["AddressInfo"]["Longitude"]) for p in pois
                        if (p.get("UsageTypeID") or 0) in (0, 1, 4, 5, 7) and p.get("StatusTypeID") not in (30, 100, 150, 200, 210)])
    g = gpd.sjoin(gpd.GeoDataFrame(pts, geometry=gpd.points_from_xy(pts.lon, pts.lat), crs=4326), st, predicate="within")
    df["ocm_listings_sample"] = df.shapeName.map(g.groupby("shapeName").size()).fillna(0).astype(int)
    df["listing_coverage"] = df.ocm_listings_sample / df.public_stations_2025_08_01
    # Is the money following the need? PM E-DRIVE has Rs 2,000 crore for public charging with NO state-wise allocation
    # and no release as on 24.03.2026 (MHI, Rajya Sabha USQ 3910). A need-based benchmark: split it by each state's
    # share of 2024 EV registrations, and compare that share with the state's share of public stations.
    reg_tot = df.ev_registrations_2024.sum()
    df["share_registrations_2024"] = df.ev_registrations_2024 / reg_tot
    df["share_public_stations"] = df.public_stations_2025_08_01 / df.public_stations_2025_08_01.sum()
    df["station_share_gap_pp"] = (df.share_registrations_2024 - df.share_public_stations) * 100
    df["pm_edrive_need_share_cr"] = df.share_registrations_2024 * PM_EDRIVE_CR
    df.to_csv(PROC / "national_states.csv", index=False)
    checks = dict(states=int(len(df)), stations_parsed=int(df.public_stations_2025_08_01.notna().sum()),
                  stations_sum=int(df.public_stations_2025_08_01.sum()), stations_total_reported=total,
                  registrations_parsed=int(df.ev_registrations_2024.notna().sum()),
                  up_registrations_2024=int(df.loc[df.shapeName == "Uttar Pradesh", "ev_registrations_2024"].iloc[0]),
                  fast_slow_parsed=int(df.installed_5yr.notna().sum()),
                  installed_5yr_sum=int(df.installed_5yr.sum()),
                  up_installed_5yr=int(df.loc[df.shapeName == "Uttar Pradesh", "installed_5yr"].iloc[0]))
    assert checks["stations_sum"] == total, f"station parse mismatch {checks}"
    write_json("national_meta.json", {**checks, "pm_edrive": {
        "allocation_cr": PM_EDRIVE_CR, "guidelines": "Operational guidelines for EV public charging issued 26.09.2025",
        "state_allocation": "None: allocated on a pan-India basis", "released_as_of_2026_03_24_cr": 0,
        "fame1_stations": 479, "fame2_stations": 9097,
        "source": "MHI Rajya Sabha USQ 3910 (27.03.2026); MHI Lok Sabha USQ 2567 (16.12.2025)"}, "sources": {
        "registrations_and_stations": "MoRTH Lok Sabha USQ 3172 (07.08.2025), Annexures I and II",
        "fast_slow": "MHI Lok Sabha USQ 2567", "listings": "Open Charge Map export (sample, not a count)"}})
    print(f"national: {checks}")


if __name__ == "__main__":
    main()
