"""Shared paths, configuration and helpers used by every pipeline step and the app."""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
CONFIG = ROOT / "config"
PROC.mkdir(parents=True, exist_ok=True)

SCENARIOS = ["low", "base", "high"]
SEGMENTS = ["2w", "3w", "4w"]


@lru_cache
def cfg():
    return yaml.safe_load((CONFIG / "up.yaml").read_text(encoding="utf-8"))


@lru_cache
def assumptions_table():
    return pd.read_csv(CONFIG / "assumptions.csv").set_index("key")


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
