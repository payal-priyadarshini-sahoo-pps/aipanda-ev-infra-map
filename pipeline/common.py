"""Shared paths, configuration and helpers used by every pipeline step and the app."""
import json
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

_LOADED_AT = time.time()
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
CONFIG = ROOT / "config"
PROC.mkdir(parents=True, exist_ok=True)

SCENARIOS = ["low", "base", "high"]          # DEMAND scenarios (EV numbers, growth, public-charging share, capture)
SEGMENTS = ["2w", "3w", "4w"]

# One definition of "trusted" used everywhere (pipeline, map colours, tests)
TRUST_MEDIUM = 0.45
TRUST_HIGH = 0.65


def trust_band(t):
    """low < 0.45 <= medium < 0.65 <= high  (vectorised for pandas Series)."""
    t = pd.Series(t)
    return pd.Series(np.select([t >= TRUST_HIGH, t >= TRUST_MEDIUM], ["high", "medium"], "low"), index=t.index)


def is_trusted(t):
    return np.asarray(t) >= TRUST_MEDIUM


# Open Charge Map usage types counted as PUBLIC supply (others are kept on the map but not counted)
OCM_PUBLIC_USAGE = {0: "unknown", 1: "public", 4: "public - membership", 5: "public - pay at location", 7: "public - notice required"}
OCM_RESTRICTED_USAGE = {2: "private - restricted", 3: "privately owned - notice required", 6: "private - staff/visitors/customers"}
MAX_CONNECTOR_KW = 400      # above this a single connector rating is not physically plausible for public charging in India


@lru_cache
def _cfg(_mtime):
    return yaml.safe_load((CONFIG / "up.yaml").read_text(encoding="utf-8"))


def cfg():
    return _cfg((CONFIG / "up.yaml").stat().st_mtime_ns)


@lru_cache
def _assumptions(_mtime):
    return pd.read_csv(CONFIG / "assumptions.csv").set_index("key")


def assumptions_table():
    return _assumptions((CONFIG / "assumptions.csv").stat().st_mtime_ns)


OVERRIDES = {}   # used by the sensitivity analysis: {key: value} replaces the value in every scenario


def A(key, scenario="base"):
    """Value of an assumption for a scenario (low / base / high)."""
    if key in OVERRIDES:
        return float(OVERRIDES[key])
    return float(assumptions_table().loc[key, scenario])


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km; works with numpy arrays (broadcasting)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def write_json(name, obj):
    (PROC / name).write_text(json.dumps(obj, indent=1, default=float), encoding="utf-8")


def read_json(name):
    return json.loads((PROC / name).read_text(encoding="utf-8"))


def crore(x):
    return x / 1e7


def lakh(x):
    return x / 1e5
