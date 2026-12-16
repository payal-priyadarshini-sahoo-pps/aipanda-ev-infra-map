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

## App tabs
| Tab | What it answers |
|---|---|
| India | Public stations (1 Aug 2025) and 2024 EV registrations per station for 36 states/UTs (MoRTH LS USQ 3172), fast-charger share, mapped-listing coverage |
| UP overview | Headline for the chosen budget, Market/Mandate counts, fair comparison against simple rules and a flat-grant rule, reality check (FAME-II, where official stations are) |
| Map | Sites coloured by action, class, stability, verify-first, or flat-grant vs plan; mapped chargers (raw vs used power); district EVs per official station |
| Budget planner | Optimal plan, override receipt (exclude/commit with reason, before → after), CSV export (disabled if infeasible), budget curve, invite list, redesign list |
| Stress & robustness | Fixed-plan cost under 7 stress cases, robust plan, 400-draw joint test, one-at-a-time sensitivity |
| Requirements | Charger requirement estimates by district and expressway for 2026 / 2027 / 2030, split private vs public-support, AC/DC mix |
| Site file | One-page printable file per site for the active scenario and plan + record inspector (the charger records behind the supply, influence test) |
| Evidence & validation | V1 district counts, V2 revealed market, V3 registrations; record and placement tests; verify-first queue; data funnel |
| Data & methods | Method, provenance of every layer, assumptions with ranges and sources, scaling roadmap |

Sidebar: budget, demand scenario, cost basis (scenario / robust + stress cases), capital-grants-only rule, expressway maximum
gap, access vs energy weight, Aspirational District weight and minimum, officer exclusions/commitments, reset.
**Every screen reads one plan object for the active scenario**, so map, tables, site files and exports always agree (tested).

## Pipeline
| Step | File | What it does |
|---|---|---|
| 0 | `p0_fetch.py` | Downloads OpenStreetMap layers, district/state boundaries, Census 2011 population, Open Charge Map |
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
| VAHAN downloads (Vehicle Category × Fuel, calendar year) | `data/raw/vahan/downloads/` (one file per RTO + `UP_All.xlsx`) |
| Charger lists from operator apps | `data/raw/manual_chargers/<operator>.csv` (`templates/manual_chargers.csv`) |
| Field-check results | `data/raw/fieldcheck.csv` (from the Field-check list in the app) |
| Sourced assumptions | `config/assumptions.csv` (change low/base/high and the source; never delete rows) |

## Data sources and licences
BEE/MoP and MoRTH replies to Parliament (public), OpenStreetMap (ODbL, © OpenStreetMap contributors), Open Charge Map
(CC BY 4.0 export), geoBoundaries (CC BY 4.0), Census of India 2011. See the Data & methods tab for every layer.

## Honest limits
- District EV numbers are a population-based split of VAHAN state totals until district VAHAN data is added; the app says so on every page.
- Exact locations are known for only about 50 of 2,326 official UP stations; the rest are placed at fuel stations of their district (tested both ways).
- Costs, tariffs, usage and growth are assumptions with low/base/high ranges; charging price is the most influential.
- Grid: nearest substation only; feeder capacity must be checked with the DISCOM.
- Validation is directional: district ranking ρ 0.65, revealed-market AUC 0.80 on 12 sites (population alone 0.83).

Software developed with AI assistance (Claude, Anthropic); an independent review of an earlier version was prepared with
OpenAI Codex. Data choices, assumptions, validation and design decisions are Team AIPANDA's responsibility.
