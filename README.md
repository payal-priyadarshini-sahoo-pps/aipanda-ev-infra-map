# EV Infra Map India: Market vs Mandate (Team AIPANDA)

A decision-support platform for public EV charging investment. A national layer screens all 36 states/UTs from
official data; the Uttar Pradesh pilot then answers, for every candidate site:

* **Is a public charger needed here?** (demand vs existing supply, 2026 → 2030)
* **Will the private market build it on its own (Market), or does it need public money (Mandate)?**
* **How much support does it need, from when is it viable on its own, and how sure are we?**
* **Which sites should a given budget fund**, under the officer's rules, and what happens if the assumptions are wrong?

Core idea: public money only for needed-but-unprofitable sites; profitable sites are left to private bids.

**Live app:** https://aipanda-ev-infra-map.streamlit.app/

## Start the demo (Windows)
Double-click `run_demo.bat`, or in a terminal in this folder:
```
.venv\Scripts\python.exe -m streamlit run app\streamlit_app.py
```
Open http://localhost:8501. Map tiles need internet; switch them off in the sidebar when offline (all data is local).

## Rebuild all results (about 4 minutes; add `7` to skip the slow sensitivity step)
```
cd pipeline
..\.venv\Scripts\python.exe run_all.py
cd ..
.venv\Scripts\python.exe tests\sanity_checks.py
```
`run_all.py` writes `data/processed/build.json`; the app keys its cache on this build id, so it never mixes old and new results.

## App pages (interface design by Tejas)
| Page | What it answers |
|---|---|
| Overview | Headline for the chosen budget, same money under a flat-grant rule vs Market vs Mandate, Market/Mandate/Covered split, scenario certainty, reality check (FAME-II, official stations), first sites; fair comparison of every rule |
| India | Public stations (1 Aug 2025) and 2024 EV registrations per station for 36 states/UTs (MoRTH LS USQ 3172), fast-charger share |
| Map | Sites coloured by action, class, stability, verify-first, or flat-grant vs plan; chargers by trust; district EVs per official station; click a site for its numbers and reasons |
| Planner | Optimal plan, override receipt (remove/lock in with reason, before → after), CSV export (disabled if infeasible), budget curve, Market invite list, redesign list |
| Scenarios | Low / base / high side by side, outcome for every budget, how long support is needed |
| Stress | Same plan under 7 stress cases, 400-draw joint test, one-at-a-time sensitivity |
| Requirements | Charger requirement estimates by district and expressway for 2026 / 2027 / 2030, private vs public-support, AC share; expressway gaps before/after the plan |
| Site file | Searchable list + one-page printable file per site for the active scenario and plan + record inspector |
| Evidence | V1 district counts, V2 revealed market, V3 registrations; placement and single-record tests; verify-first queue |
| Method | Method steps, charger-data cleaning funnel, field check status, scaling roadmap, provenance of every layer, assumptions with ranges and sources |

Toolbar: budget, demand scenario, **Priorities** (reach vs energy, Aspirational District weight and minimum, expressway maximum gap,
capital-grants-only rule, robust costing + stress cases, reset) and **Override** (remove sites with a reason, lock in sites, clear).
**Every page reads one plan object for the active scenario**, so map, tables, site files and exports always agree (tested).

## Pipeline
| Step | File | What it does |
|---|---|---|
| 0 | `p0_fetch.py` | Downloads OpenStreetMap layers, district/state boundaries, Census 2011 population, Open Charge Map |
| 0b | `p0_vahan.py` | Reads VAHAN dashboard downloads (if any) into district registration shares; skipped when the folder is empty |
| 1 | `p1_chargers.py` | Merges OSM + Open Charge Map, de-duplicates, cleans implausible power, access and status, trust score and band |
| 2 | `p2_demand.py` | EV stock by district and segment (VAHAN-based state totals; district split by proxy until VAHAN district data is added) + official district station counts |
| 3 | `p3_sites.py` | 442 candidate sites (towns, cities, expressway points); urban/rural EV split; demand; supply with each station counted once |
| 4 | `p4_viability.py` | Two station designs, capture, 10-year NPV, Market / Mandate / Covered / Low demand, shortfall split (capital vs operating), first viable year, 3 scenarios + 8 stress cases |
| 5 | `p5_optimise.py` + `plan.py` | Integer-programme plans, fair rule comparison, flat-grant rule, fixed-plan stress, robust plan, equity frontier, budget curve |
| 6 | `p6_extras.py` | Evidence badges, carbon, substation / fuel / bus proximity, look-back on official stations, provenance |
| 7 | `p7_sensitivity.py` | 26 one-at-a-time runs (economic and siting parameters, EV ±40%) |
| 8 | `p8_uncertainty.py` | 400 joint draws: P(Market), P(Mandate), stability, shortfall P10-P90, chance a plan exceeds its budget |
| 9 | `p9_validation.py` | Validation V1-V3, record-influence and placement tests, verify-first queue with priority, field-check list |
| 10 | `p10_requirements.py` | Requirement estimates by site, district and expressway, 2026 / 2027 / 2030 × scenarios |
| 11 | `p11_national.py` | National state table parsed from the official replies (checked against the published totals) |

`tests/sanity_checks.py` runs 67 checks: data integrity, model logic, plan feasibility and budget, overrides, robust plan,
scenario consistency of all 1,326 site files, national totals, no keys in the repository.

## What the team adds
| What | Where |
|---|---|
| VAHAN downloads (Vehicle Category × Fuel, calendar year) | `data/raw/vahan/downloads/` as `UP32_2024.xlsx` … + `UPALL_2024.xlsx` (see below) |
| Charger lists from operator apps | `data/raw/manual_chargers/<operator>.csv` (`templates/manual_chargers.csv`) |
| Field-check results | `data/raw/fieldcheck.csv` (from the Field-check list in the app) |
| Sourced assumptions | `config/assumptions.csv` (change low/base/high and the source; never delete rows) |

## Adding VAHAN data
1. Open https://vahan.parivahan.gov.in/vahan4dashboard/ → **Reports** (top menu; "Vahan Dashboard → Reports" if shown).
2. Set **Type: Actual Value**, **State: Uttar Pradesh**, **RTO: one RTO** (e.g. `LUCKNOW - UP32`), **Y-axis: Vehicle Category**,
   **X-axis: Fuel**, **Year Type: Calendar Year**, **Year: 2024**. Click **Refresh**, check the table shows numbers, then click the
   Excel icon to download.
3. Save it in `data/raw/vahan/downloads/` named `<RTO code>_<year>.xlsx`, e.g. `UP32_2024.xlsx`. Repeat for each RTO and year.
4. Download the same report with **RTO: All** and name it `UPALL_<year>.xlsx` (needed: RTO counts are turned into shares of UP).
5. RTO codes already mapped to districts: `data/raw/vahan/rto_to_district.csv` (add a row for any other RTO).
6. Run `python pipeline/run_all.py`. Step 0b prints what it read and warns about blank templates, wrong years, unknown RTOs.
   `data/processed/vahan_check.csv` compares the population proxy with VAHAN for every covered district.

VAHAN gives yearly **registrations** (flows), so they are used only as district shares of the state total; the state totals stay
the sourced values in `config/assumptions.csv`. Districts without a file keep the population-based split. The dashboard is a
government site: download by hand; if it says "Access Forbidden" or shows a CAPTCHA, solve it yourself or try later.

## Data sources and licences
BEE/MoP and MoRTH replies to Parliament (public), OpenStreetMap (ODbL, © OpenStreetMap contributors), Open Charge Map
(CC BY 4.0 export), geoBoundaries (CC BY 4.0), Census of India 2011. See the Data & methods tab for every layer.

## Honest limits
- District EV numbers use VAHAN registration shares for districts with RTO files (63 of 75 in the current build). The remaining districts are predicted by a ridge regression trained on the covered ones (features: population, density, Aspirational status, location, distance to Delhi; `processed/ml_validation.json` has the leave-one-out test against a population baseline). With fewer than 20 covered districts it falls back to the population split. The app says which on every page.
- Exact locations are known for only about 50 of 2,326 official UP stations; the rest are placed at fuel stations of their district (tested both ways).
- Costs, tariffs, usage and growth are assumptions with low/base/high ranges; charging price is the most influential.
- Grid: nearest substation only; feeder capacity must be checked with the DISCOM.
- Validation is directional: district ranking ρ 0.65, revealed-market AUC 0.80 on 12 sites (population alone 0.83).

Software developed with AI assistance (Claude, Anthropic); an independent review of an earlier version was prepared with
OpenAI Codex. Data choices, assumptions, validation and design decisions are Team AIPANDA's responsibility.
