"""Reader controls, the victim: the process whose energy reading is under test.

usage: victim.py --id ID --dir RAW --marks MARKS --mode ends|poll20|self [--hz H] --window S [--lead S] [--ready FILE] [--fake DIR]

  ends     reads nvmlDeviceGetTotalEnergyConsumption once at each end of the window and makes no NVML call between
           them: no GetPowerUsage, no temperature, nothing (the control the review of draft v0.1 asks for)
  poll20   as on 2026-12-06: the two counter reads, and GetPowerUsage every 20 ms between them (trapezoid integral)
  self     the single-reader case of Dauner et al.: this process itself reads the counter at --hz for the whole
           window; the window energy is its last read minus its first. Every read is logged.

At each end it drops a mark file for meters.py (core's PMD2X and Shelly logger, same Windows clock), which answers
with the 16 PMD2X channels and the wall energy between the two marks. SM clock, temperature and power are read once
before the first counter read and once after the last, outside the window.
Writes RAW/ID_victim.json (and RAW/ID_self.csv or RAW/ID_power.csv)."""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nv

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--id", required=True); p.add_argument("--dir", required=True); p.add_argument("--marks", required=True)
    p.add_argument("--mode", choices=("ends", "poll20", "self"), default="ends"); p.add_argument("--hz", type=float, default=0.0)
    p.add_argument("--window", type=float, default=60.0); p.add_argument("--lead", type=float, default=2.0)
    p.add_argument("--fake", default=None); p.add_argument("--ready", default=None)
    a = p.parse_args()
    if a.ready: nv.put(a.ready, str(os.getpid()))      # the driver ends a victim it no longer wants by this id
    g = nv.open_gpu(a.fake); pc = time.perf_counter
    def mark(tag, since=None):
        nv.put(os.path.join(a.marks, a.id + tag + ".req"), json.dumps({"since": since}))
    def read():
        t = pc(); e = g.energy_mj(); return e, t, pc()
    out = {"id": a.id, "mode": a.mode, "hz": a.hz, "window_set_s": a.window, "pid": os.getpid(), "gpu": g.info()}
    time.sleep(a.lead)
    out["pre"] = {"sm_mhz": g.sm_mhz(), "temp_c": g.temp_c(), "power_w": g.power_mw() / 1000.0}
    time.sleep(0.2)                                  # the three reads above are well before the window
    rows, power = [], []
    e0, a0, b0 = read(); tw0 = time.time(); mark("a")
    if a.mode == "ends":
        while True:
            left = b0 + a.window - pc()
            if left <= 0: break
            time.sleep(min(0.25, left))
    elif a.mode == "poll20":
        k = 0
        while b0 + k * 0.020 < b0 + a.window:
            nv.wait_until(b0 + k * 0.020); power.append((pc() - b0, g.power_mw())); k += 1
    else:
        period = 1.0 / a.hz; nxt = b0 + period
        while nxt < b0 + a.window - period / 2:
            nv.wait_until(nxt); e, t, u = read(); rows.append((time.time(), u, (u - t) * 1e6, e))
            nxt += period
            if nxt < u: nxt = u                       # fell behind: no bursts
        nv.wait_until(b0 + a.window)
    e1, a1, b1 = read(); tw1 = time.time(); mark("b", since=a.id + "a")
    time.sleep(0.2)
    out["post"] = {"sm_mhz": g.sm_mhz(), "temp_c": g.temp_c(), "power_w": g.power_mw() / 1000.0}
    out.update(e0_mj=e0, e1_mj=e1, de_j=(e1 - e0) / 1000.0, tw0=tw0, tw1=tw1, pc0=b0, pc1=b1,
               window_s=b1 - b0, edge_call_us=[(b0 - a0) * 1e6, (b1 - a1) * 1e6], reads_between=len(rows))
    if power:
        out["power_n"] = len(power); dts = [y[0] - x[0] for x, y in zip(power, power[1:])]
        out["power_dt_max_ms"] = max(dts) * 1000 if dts else None
        out["power_integral_j"] = sum((y[0] - x[0]) * (x[1] + y[1]) / 2 for x, y in zip(power, power[1:])) / 1000.0
        out["power_span_s"] = power[-1][0] - power[0][0]
        with open(os.path.join(a.dir, a.id + "_power.csv"), "w") as f:
            f.write("t_s,power_mW\n"); f.writelines(f"{t:.6f},{w}\n" for t, w in power)
    if a.mode == "self":
        with open(os.path.join(a.dir, a.id + "_self.csv"), "w") as f:
            f.write("epoch_s,pc_s,dur_us,energy_mJ\n")
            f.write(f"{tw0:.6f},{b0:.6f},{(b0 - a0) * 1e6:.1f},{e0}\n")
            f.writelines(f"{t:.6f},{u:.6f},{d:.1f},{e}\n" for t, u, d, e in rows)
            f.write(f"{tw1:.6f},{b1:.6f},{(b1 - a1) * 1e6:.1f},{e1}\n")
    nv.put(os.path.join(a.dir, a.id + "_victim.json"), json.dumps(out))

if __name__ == "__main__":
    main()
