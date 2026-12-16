"""Run the whole pipeline from raw data to app-ready files. Stops at the first error.

Writes processed/build.json last: a build id (hash of every output) that the app uses as its cache key, so a
rebuilt data set can never be shown next to stale cached results.
"""
import hashlib
import sys
import time
from datetime import datetime

import p0_vahan
import p1_chargers
import p2_demand
import p3_sites
import p4_viability
import p5_optimise
import p6_extras
import p7_sensitivity
import p8_uncertainty
import p9_validation
import p10_requirements
import p11_national
import p12_highways
from common import PROC, write_json

STEPS = [("0 vahan", p0_vahan), ("1 chargers", p1_chargers), ("2 demand", p2_demand), ("3 sites", p3_sites), ("4 economics", p4_viability),
         ("5 plans", p5_optimise), ("6 evidence", p6_extras), ("8 uncertainty", p8_uncertainty),
         ("9 validation", p9_validation), ("10 requirements", p10_requirements), ("11 national", p11_national), ("12 highways", p12_highways),
         ("7 sensitivity", p7_sensitivity)]


def build_id():
    h = hashlib.sha256()
    for f in sorted(PROC.glob("*")):
        if f.name != "build.json" and f.is_file():
            h.update(f.name.encode())
            h.update(f.read_bytes())
    return h.hexdigest()[:12]


if __name__ == "__main__":
    skip = set(sys.argv[1:])            # e.g. "python run_all.py 7" skips the slow sensitivity step
    t0 = time.time()
    for name, mod in STEPS:
        if name.split()[0] in skip:
            print(f"--- step {name} skipped")
            continue
        t = time.time()
        print(f"--- step {name}")
        mod.main()
        print(f"    ({time.time() - t:.1f} s)")
    write_json("build.json", {"build_id": build_id(), "built": str(datetime.now())[:16]})
    print(f"=== pipeline finished in {time.time() - t0:.1f} s")
