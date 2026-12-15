"""Run the whole pipeline from raw data to dashboard-ready files. Stops at the first error."""
import time

import p1_chargers
import p2_demand
import p3_sites
import p4_viability
import p5_optimise
import p6_extras
import p7_sensitivity

STEPS = [("1 chargers", p1_chargers), ("2 demand", p2_demand), ("3 sites", p3_sites),
         ("4 viability", p4_viability), ("5 optimise", p5_optimise), ("6 extras", p6_extras), ("7 sensitivity", p7_sensitivity)]

if __name__ == "__main__":
    t0 = time.time()
    for name, mod in STEPS:
        t = time.time()
        print(f"--- step {name}")
        mod.main()
        print(f"    ({time.time() - t:.1f} s)")
    print(f"=== pipeline finished in {time.time() - t0:.1f} s")
