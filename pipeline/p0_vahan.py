"""Step 0b: read VAHAN dashboard downloads (optional; skipped when the folder is empty).

How to get the files: see README, section "Adding VAHAN data".
Expected files in data/raw/vahan/downloads/:
  <RTO>_<YEAR>.xlsx   e.g. UP32_2024.xlsx   (Reports -> State: Uttar Pradesh -> RTO: one RTO)
  UPALL_<YEAR>.xlsx   e.g. UPALL_2024.xlsx  (same report, RTO: All)  -- needed to turn RTO counts into district shares
Report settings: Y-axis "Vehicle Category", X-axis "Fuel", Year type "Calendar Year", one year per file.

What it does
  * finds the header row, keeps the pure-electric fuel columns (ELECTRIC(BOV), PURE EV), drops hybrids
  * maps vehicle categories to 2W / 3W / 4W (goods vehicles and buses are ignored)
  * refuses blank templates, duplicate RTO-year files and files whose title shows a different year
  * writes processed/vahan_rto.csv (long table), processed/vahan_shares.csv (district share of UP registrations
    by segment, for districts covered by an RTO file) and processed/vahan_check.csv (proxy share vs VAHAN share)
These are annual REGISTRATIONS (flows), not stock: they are used only as district shares; state totals still come from
config/assumptions.csv. Step 2 reads vahan_shares.csv when it exists.
"""
import re

import pandas as pd

from common import PROC, RAW, SEGMENTS, write_json

DL = RAW / "vahan" / "downloads"
MAP = RAW / "vahan" / "rto_to_district.csv"
EV_COLS = re.compile(r"^(ELECTRIC\s*\(BOV\)|PURE\s*EV)$", re.I)
SEG_RULES = [("3w", re.compile(r"THREE\s*WHEELER|RICKSHAW|E-CART", re.I)),
             ("2w", re.compile(r"TWO\s*WHEELER|M-CYCLE|MOPED|SCOOTER|MOTOR\s*CYCLE", re.I)),
             ("4w", re.compile(r"LIGHT\s*MOTOR\s*VEHICLE|LIGHT\s*PASSENGER|MOTOR\s*CAR|\bLMV\b", re.I))]
NAME = re.compile(r"^(UP\d{2}|UPALL)_(20\d{2})$", re.I)


def segment_of(cat):
    for seg, rx in SEG_RULES:
        if rx.search(str(cat)):
            return seg
    return None


def read_one(path):
    raw = pd.read_excel(path, header=None, dtype=str)
    title = " ".join(raw.head(6).fillna("").astype(str).values.ravel())
    hdr = next((i for i, row in raw.iterrows() if row.astype(str).str.strip().str.match(r"(?i)^vehicle\s*category$").any()), None)
    if hdr is None:
        raise ValueError("no 'Vehicle Category' header row: was Y-axis set to Vehicle Category?")
    cols = raw.iloc[hdr].fillna("").astype(str).str.strip()
    if not any(EV_COLS.match(c) for c in cols):  # group row + fuel row, possibly with blank rows between
        for k in range(hdr + 1, min(hdr + 4, len(raw))):
            sub = raw.iloc[k].fillna("").astype(str).str.strip()
            if any(EV_COLS.match(c) for c in sub):
                cols = sub.where(sub != "", cols)
                hdr = k
                break
    df = raw.iloc[hdr + 1:].copy()
    df.columns = cols
    cat_col = next(c for c in cols if re.match(r"(?i)^vehicle\s*category$", c))
    ev = [c for c in cols if EV_COLS.match(c)]
    if not ev:
        raise ValueError(f"no ELECTRIC(BOV)/PURE EV column; columns were {list(cols)[:12]}: was X-axis set to Fuel?")
    num = df[ev].apply(lambda s: pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce")).fillna(0)
    out = pd.DataFrame({"category": df[cat_col].astype(str).str.strip(), "ev": num.sum(axis=1)})
    out = out[~out.category.str.upper().isin(["", "NAN", "TOTAL", "GRAND TOTAL"])]
    out["segment"] = out.category.map(segment_of)
    return out, title


def main():
    files = sorted(DL.glob("*.xls*")) if DL.exists() else []
    if not files:
        print("vahan: no downloads found, step 2 keeps the population-based district split")
        for f in ("vahan_rto.csv", "vahan_shares.csv", "vahan_check.csv"):
            (PROC / f).unlink(missing_ok=True)
        return
    rows, seen, problems = [], set(), []
    for f in files:
        m = NAME.match(f.stem)
        if not m:
            problems.append(f"{f.name}: name must look like UP32_2024.xlsx or UPALL_2024.xlsx (skipped)")
            continue
        code, year = m.group(1).upper(), int(m.group(2))
        if (code, year) in seen:
            raise SystemExit(f"vahan: two files for {code} {year}; keep one")
        seen.add((code, year))
        try:
            t, title = read_one(f)
        except Exception as e:  # noqa: BLE001 - report and continue with the other files
            problems.append(f"{f.name}: {e}")
            continue
        yrs = {int(y) for y in re.findall(r"\b(20\d{2})\b", title)}
        if yrs and year not in yrs:
            problems.append(f"{f.name}: title mentions {sorted(yrs)}, not {year}; check the Year setting (skipped)")
            continue
        if t.ev.sum() == 0:
            problems.append(f"{f.name}: no electric registrations at all; looks like a blank template (skipped)")
            continue
        unk = t[t.segment.isna() & (t.ev > 0)].category.tolist()
        g = t.dropna(subset=["segment"]).groupby("segment").ev.sum()
        for seg in SEGMENTS:
            rows.append(dict(code=code, year=year, segment=seg, registrations=float(g.get(seg, 0))))
        print(f"vahan: {f.name}: EV 2W {g.get('2w', 0):,.0f} · 3W {g.get('3w', 0):,.0f} · 4W {g.get('4w', 0):,.0f}"
              + (f" · ignored (goods/bus/other): {unk}" if unk else ""))
    for p in problems:
        print("vahan WARNING:", p)
    if not rows:
        print("vahan: no usable files")
        return
    v = pd.DataFrame(rows)
    m = pd.read_csv(MAP)
    v = v.merge(m.rename(columns={"rto_code": "code"}), on="code", how="left")
    v.to_csv(PROC / "vahan_rto.csv", index=False)
    allup = v[v.code == "UPALL"].groupby(["year", "segment"]).registrations.sum()
    rto = v[v.code != "UPALL"]
    if allup.empty:
        print("vahan: no UPALL_<year>.xlsx, so RTO counts cannot be turned into shares. Download the all-UP file too.")
        return
    missing = rto[rto.district.isna()].code.unique()
    if len(missing):
        print("vahan WARNING: add these RTO codes to data/raw/vahan/rto_to_district.csv:", list(missing))
    rto = rto.dropna(subset=["district"])
    years = sorted(set(rto.year) & {y for y, _ in allup.index})
    if not years:
        print("vahan: RTO files and UPALL files share no year")
        return
    num = rto[rto.year.isin(years)].groupby(["district", "segment"]).registrations.sum().unstack(fill_value=0)
    den = allup[allup.index.get_level_values(0).isin(years)].groupby(level=1).sum()
    shares = (num / den).reindex(columns=SEGMENTS).fillna(0)
    shares.index.name = "district"
    shares.to_csv(PROC / "vahan_shares.csv")
    write_json("vahan_meta.json", {"years": years, "districts": list(shares.index), "rto_files": int((v.code != "UPALL").sum() / 3),
                                   "upall_files": int((v.code == "UPALL").sum() / 3), "warnings": problems})
    print(f"vahan: district shares for {len(shares)} districts from years {years}")


if __name__ == "__main__":
    main()
