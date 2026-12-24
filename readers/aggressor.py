"""Reader controls, the second reader ("aggressor"): another process that reads the NVML energy counter of the same
card on a schedule, and logs every read.

usage: aggressor.py --out CSV --ready FILE --stop FILE --sched periodic|jitter|poisson --hz H [--seed N]
                    [--call energy|power|temp] [--max-s S] [--fake DIR]

  periodic  one read every 1/H s (7, 13 and 37 Hz are not harmonics of the counter's 100 ms update or of the 20 ms step)
  jitter    gaps drawn uniformly from 0.5/H to 1.5/H s: mean rate H, the phase never repeats
  poisson   exponential gaps with mean 1/H s: reads arrive as from independent clients

It reads from its start until the stop file appears (or --max-s), so its reads cover the whole window of the victim.
CSV, one row per read: epoch_s and pc_s (time.time and time.perf_counter when the call returned), dur_us (how long the
call took), value (mJ for the counter). The number of reads inside the victim's window is counted from this log, not
from the nominal rate. A read is never issued late in a burst: after a stall the schedule restarts from now."""
import argparse, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nv

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True); p.add_argument("--ready", required=True); p.add_argument("--stop", required=True)
    p.add_argument("--sched", choices=("periodic", "jitter", "poisson"), default="periodic")
    p.add_argument("--hz", type=float, required=True); p.add_argument("--seed", type=int, default=0)
    p.add_argument("--call", choices=("energy", "power", "temp"), default="energy")
    p.add_argument("--max-s", type=float, default=180.0); p.add_argument("--fake", default=None)
    a = p.parse_args()
    g = nv.open_gpu(a.fake); call = {"energy": g.energy_mj, "power": g.power_mw, "temp": g.temp_c}[a.call]
    rng = random.Random(a.seed); period = 1.0 / a.hz; pc = time.perf_counter
    gap = {"periodic": lambda: period, "jitter": lambda: period * rng.uniform(0.5, 1.5),
           "poisson": lambda: rng.expovariate(a.hz)}[a.sched]
    rows = []; t0 = pc(); nxt = t0 + rng.uniform(0, period); seen = t0      # random phase against the victim
    nv.put(a.ready, str(os.getpid()))
    while nxt - t0 < a.max_s:
        while True:                                   # wait for the slot; look for the stop file 5 times a second
            now = pc()
            if now - seen >= 0.2:
                seen = now
                if os.path.exists(a.stop): nxt = None; break
            if nxt - now <= 0: break
            time.sleep(min(0.05, nxt - now - 0.0015)) if nxt - now > 0.002 else None
        if nxt is None: break
        x = pc(); v = call(); y = pc()
        rows.append((time.time(), y, (y - x) * 1e6, v))
        nxt += gap()
        if nxt < y: nxt = y
    with open(a.out + ".part", "w") as f:
        f.write("epoch_s,pc_s,dur_us,value\n"); f.writelines(f"{t:.6f},{u:.6f},{d:.1f},{v}\n" for t, u, d, v in rows)
    os.replace(a.out + ".part", a.out)

if __name__ == "__main__":
    main()
