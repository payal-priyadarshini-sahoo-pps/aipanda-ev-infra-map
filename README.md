# EV Infra Map India: Market vs Mandate (Team AIPANDA)

A decision-support tool for public EV charging in Uttar Pradesh. It shows **where chargers are needed**,
**which of those sites the private market will build on its own (Market)** and **which need public money (Mandate)**,
how much support each Mandate site needs, until when, and the best set of sites for any budget.

## Start the demo (Windows)
Double-click `run_demo.bat`, or in a terminal in this folder:
```
.venv\Scripts\python.exe -m streamlit run app\streamlit_app.py
```
Then open http://localhost:8501. The map background needs internet; switch it off in the sidebar when offline.

## Rebuild all results (about 10 seconds)
```
cd pipeline
..\.venv\Scripts\python.exe run_all.py
cd ..
.venv\Scripts\python.exe tests\sanity_checks.py
```
Restart the app after rebuilding (or press **R** in the browser).

## What the team adds (and where)
| What | Put it here | Format |
|---|---|---|
| VAHAN EV registrations | `data/raw/vahan/vahan_up.csv` | copy `templates/vahan_up_by_district.csv` (district, year, segment 2w/3w/4w, registrations) **or** `templates/vahan_up_by_rto.csv` + `data/raw/vahan/rto_to_district.csv` |
| Open Charge Map | set the key, then run `..\.venv\Scripts\python.exe p0_fetch.py ocm` in `pipeline` | PowerShell: `$env:OCM_API_KEY="..."` (never commit the key) |
| Charger lists from operator apps | `data/raw/manual_chargers/<operator>.csv` | `templates/manual_chargers.csv` columns |
| Field check results | `data/raw/fieldcheck.csv` | fill `data/processed/fieldcheck_sample.csv` (result = Working / Not working / Doesn't exist / Different type / No answer), save as this name |
| Sourced assumptions | `config/assumptions.csv` | change low/base/high and the **source** column; never delete rows |

Every change is picked up the next time `run_all.py` runs.

## How it works (pipeline)
| Step | File | What it does |
|---|---|---|
| 0 | `p0_fetch.py` | Downloads OpenStreetMap (chargers, towns, expressways, substations, fuel and bus stations), district boundaries, Census 2011 population, Open Charge Map |
| 1 | `p1_chargers.py` | Merges charger sources, keeps points in UP, removes duplicates, trust score 0-1 |
| 2 | `p2_demand.py` | EV stock by district and segment (VAHAN, else a documented proxy) |
| 3 | `p3_sites.py` | 441 candidate sites (towns, cities, a point every 25 km on expressways); public charging demand and existing supply per site |
| 4 | `p4_viability.py` | Huff-lite usage of a new hub, 10-year operator NPV, Market / Mandate / Covered, subsidy (VGF), auction ceiling, tipping year |
| 5 | `p5_optimise.py` | Budget optimiser (PuLP integer programme), ratio-based comparison plan, no-regret groups, headline number |
| 6 | `p6_extras.py` | Confidence, carbon per rupee, nearest substation, host sites, reasons, provenance, field-check sample |
| 7 | `p7_sensitivity.py` | One-at-a-time sensitivity of the results (test V4) |
| app | `app/streamlit_app.py` | Overview, Map, Budget planner (with officer override), Site file, Data & methods |

## Honest limits (say these in Q&A)
- Until VAHAN data is added, EV numbers are a **proxy** (state totals split by population). The app says so on every page.
- Costs, tariffs, usage and growth are **assumptions** in `config/assumptions.csv`; each needs a source.
- Grid: we flag the nearest substation only; real feeder capacity must be checked with the discom.
- Simplifications vs Round 1: files instead of PostGIS, Streamlit instead of React, towns instead of an H3 grid, Huff-lite instead of a trained model.

Code developed with AI assistance (Claude); data, assumptions, validation and design decisions by Team AIPANDA.
