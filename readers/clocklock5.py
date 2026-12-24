#!/usr/bin/env python3
"""E1, optional cell 5 of the reader controls: five interleaved repeats of the clock lock on the batch workload.

The review of draft v0.1 says the clock-lock result (2,475 MHz saves 16.6% J/token on batch at p95 1.037x, run 0255)
rests on two repeats whose margin over the 15% rule is inside the spread of the unlocked cells. Here: five pairs
(unlocked, locked at 2,475 MHz), the order inside each pair drawn at random, one engine launch, the same workload as
0255 batch (64 parallel, input 256, output 512, warm-up 15 s, window 60 s, Qwen3-1.7B pinned as in core/grid.json).

  clocklock5.py run --root DIR [--fake]     run (or go on: finished cells are skipped)
  clocklock5.py summary --cells FILE        the paired table

Everything else is core's: engine launch, load, window, the NVML counter at the edges, PMD2X (16 channels) and Shelly
through meters.py, the safety stop, the clocks reset on every exit. So each cell has counter, DC (16-pin + slot) and
wall energy per token between the same two instants, and the achieved SM clock. A locked cell carries the flag
throttle_or_cap by design (the lock sets the NVML bit "applications clocks setting"): it is not an exclusion here.
The owner's PAUSE file and a foreign GPU process are looked at between cells: the engine is stopped, the card is free,
and the run goes on after the pause.  Exit codes as core.py."""
import argparse, hashlib, json, os, random, signal, statistics, sys, threading, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__)); CORE = os.path.normpath(os.path.join(HERE, "..", "core"))
sys.path.insert(0, CORE); sys.path.insert(0, HERE)
import core  # noqa: E402
from core import log, Abort, sweep  # noqa: E402
import readers  # noqa: E402  (the look for a game on the card)

WL = {"conc": 64, "output": 512, "warm_s": 15, "window_s": 60, "settle_s": 8}

def cells(pairs, mhz, seed):
    out = []
    for i in range(1, pairs + 1):
        pair = ["unlocked", str(mhz)]; random.Random(f"{seed}/clocklock5/{i}").shuffle(pair)
        out += [{"key": f"p{i}/{c}", "pair": i, "clock": c} for c in pair]
    return out

def t_half(xs, t975={2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447, 8: 2.365}):
    n = len(xs)
    return t975.get(n, 2.0) * statistics.stdev(xs) / n ** 0.5 if n > 1 else None

def summarize(rows, mhz):
    ok = [r for r in rows if not r.get("failed") and r.get("j_per_tok")]
    by = {}
    for r in ok: by.setdefault(r["pair"], {})[r["clock"]] = r
    pairs = [(i, p["unlocked"], p[str(mhz)]) for i, p in sorted(by.items()) if "unlocked" in p and str(mhz) in p]
    out = ["# E1 clock lock, five interleaved pairs on batch (64 parallel, 256 in, 512 out)", "",
           f"Saving = 1 - J/token locked at {mhz} MHz / J/token unlocked, inside each pair. Counter = NVML energy counter at the window",
           "ends; DC = PMD2X 16-pin + slot; wall = Shelly 1 Hz integral.", "",
           "| pair | order | SM MHz unlocked / locked | J/tok counter unlocked / locked | saving counter, % | saving DC, % | saving wall, % | p95 e2e locked / unlocked | tok/s change, % | flags |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    sv = {"counter": [], "dc": [], "wall": [], "p95": [], "tps": []}
    for i, u, l in pairs:
        s = lambda k: 100 * (1 - l[k] / u[k]) if l.get(k) and u.get(k) else None
        a, b, c = s("j_per_tok"), s("dc_j_per_tok"), s("wall_j_per_tok")
        p = l["e2e_p95"] / u["e2e_p95"] if l.get("e2e_p95") and u.get("e2e_p95") else None; t = 100 * (l["tok_per_s"] / u["tok_per_s"] - 1)
        for k, x in (("counter", a), ("dc", b), ("wall", c), ("p95", p), ("tps", t)):
            if x is not None: sv[k].append(x)
        f = lambda x, nd=2: "-" if x is None else f"{x:.{nd}f}"
        out.append(f"| {i} | {'unlocked first' if u['t_end'] < l['t_end'] else 'locked first'} | {f(u.get('sm_mhz_mean'), 0)} / {f(l.get('sm_mhz_mean'), 0)} | "
                   f"{u['j_per_tok']:.5f} / {l['j_per_tok']:.5f} | {f(a)} | {f(b)} | {f(c)} | {f(p, 3)} | {f(t, 1)} | {sorted(set(u['flags'] + l['flags']))} |")
    out.append("")
    for k, name in (("counter", "saving by the counter, %"), ("dc", "saving by DC, %"), ("wall", "saving at the wall, %"),
                    ("p95", "p95 end-to-end latency, locked / unlocked"), ("tps", "tokens per second, change in %")):
        xs = sv[k]
        if xs:
            h = t_half(xs)
            out.append(f"- {name}: mean {statistics.mean(xs):.3f}, range {min(xs):.3f}..{max(xs):.3f}, n={len(xs)}"
                       + (f", 95% t-interval +-{h:.3f}" if h is not None else ""))
    un = [u["j_per_tok"] for _, u, _ in pairs]
    if len(un) > 1: out.append(f"- spread of the unlocked cells: {100 * (max(un) - min(un)) / statistics.mean(un):.2f}% of their mean (0255: 3.6%)")
    out += ["", "Frozen rule of 0255: at least 15% less J per output token at p95 end-to-end latency of at most 1.05x.", ""]
    return "\n".join(out) + "\n"

def cmd_run(a):
    grid = json.load(open(os.path.join(CORE, "grid.json"))); root = os.path.abspath(a.root); a.root = root
    out = os.path.join(root, "clocklock5"); os.makedirs(out, exist_ok=True)
    core.LOGF = open(os.path.join(out, "run.log"), "a")
    for sg in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP): signal.signal(sg, core.on_signal)
    log(f"=== E1 clock lock x{a.pairs} pairs at {a.mhz} MHz" + (" (FAKE)" if a.fake else ""))
    trips = [os.path.join(root, "TRIP_WIRE")] + ([] if a.fake else [os.path.join(a.core_root, "TRIP_WIRE")])
    for tw in trips:
        if os.path.exists(tw): log("REFUSED: an earlier run stopped on a 12 V wire above the limit; a person removes", tw); return 5
    m = next(x for x in grid["models"] if x["id"] == grid["reference"]["model"])
    plan = cells(a.pairs, a.mhz, grid["seed"]); res_path = os.path.join(out, "cells.jsonl"); done, fails = set(), {}
    if os.path.exists(res_path):
        for line in open(res_path).read().splitlines():
            try: c = json.loads(line)
            except ValueError: continue
            if c.get("failed"): fails[c["key"]] = fails.get(c["key"], 0) + 1
            else: done.add(c["key"])
    log("order:", " ".join(c["key"] for c in plan), f"| {len(done)} already measured")
    if a.fake:
        smi = sweep.FakeSmi(os.path.join(out, "fake_gpu.json")); clk = sweep.FakeClk(smi); gpu = sweep.FakeGpu(smi, clk)
        meter = sweep.FakeMeter(gpu); alive = threading.Event()
        def power_file():
            while not alive.wait(0.1):
                try:
                    with open(os.path.join(out, "fake_power.txt"), "w") as f: f.write(str(gpu.state()[0]))
                except Exception: pass
        threading.Thread(target=power_file, daemon=True).start(); wl = dict(WL, warm_s=0.6, window_s=a.fake_window, settle_s=0.2, conc=4, output=8)
    else:
        gpu = None; clk = sweep.Clk(a.gpu); meter = sweep.Meter(a.gpu); wl = dict(WL)
    pause_file = a.pause_file or os.path.join(root if a.fake else a.core_root, "PAUSE")
    look = readers.Session.__new__(readers.Session); look.fake, look.out, look.smi, look.base, look.pause_file = a.fake, out, (None if a.fake else core.smi_exe()), set(), pause_file
    look.base = look.gpu_apps()
    def reset(when):
        try: clk.reset(); log(f"SM clocks reset (-rgc) {when}")
        except Exception as e: log(f"SM clock reset {when} FAILED: {e}")
    reset("at the start")
    core.atomic_json(os.path.join(out, "plan.json"), {"cells": plan, "workload": wl, "model": m, "mhz": a.mhz, "grid_seed": grid["seed"], "t": time.time(),
                                                      "env": {"fake": True} if a.fake else sweep.env_capture(False)})
    engine = core.Engine(grid, out, a, gpu); ext = safety = None; rc = 0; deadline = time.time() + a.deadline_min * 60
    need = wl["settle_s"] + wl["warm_s"] + wl["window_s"] + 60
    def up():
        engine.start(m, seed=grid["seed"], max_seqs=grid["max_concurrency"])
        if not a.fake: run.measure({}, conc=8, n_out=32, warm=5, window=5, seed=7)      # CUDA graphs and allocator, outside any window
    try:
        ext = readers.start_ext(out, a, grid["safety"]); safety = core.Safety(ext, meter, engine, grid["safety"]); safety.start()
        run = core.Run(a, grid, out, ext, meter, safety, engine); started = False
        for c in plan:
            if c["key"] in done or fails.get(c["key"], 0) >= 2: continue
            if time.time() + need > deadline: break
            why = look.why_pause()
            if why:
                engine.stop(); started = False; reset("for the pause"); log(f"PAUSE: {why}; engine stopped, the card is free")
                last = time.time()
                while True:
                    safety.sleep(0.2 if a.fake else 15)
                    if time.time() > deadline: raise SystemExit(75)
                    f = look.foreign(); here = os.path.exists(pause_file)
                    if f: last = time.time()
                    if not here and not f: break
                    if here and time.time() - os.path.getmtime(pause_file) > 1800 and time.time() - last > 600: os.remove(pause_file); break
                log("resumed")
            if not started: up(); started = True
            try:
                clk.reset() if c["clock"] == "unlocked" else clk.lock(int(c["clock"]))
                safety.sleep(wl["settle_s"]); seed = zlib.crc32(f"{grid['seed']}/clocklock5/{c['key']}".encode()) % 1000000
                r = run.measure(c, conc=wl["conc"], n_out=wl["output"], warm=wl["warm_s"], window=wl["window_s"], seed=seed)
                if engine.proc is not None and engine.proc.poll() is not None: raise RuntimeError("the engine exited")
                if not r["tokens"]: raise RuntimeError("no tokens in the window")
                if c["clock"] != "unlocked" and not a.fake and r.get("sm_mhz_mean") and abs(r["sm_mhz_mean"] - int(c["clock"])) > 60:
                    r["flags"].append("lock_not_held")
                r = {**c, **r, "seed": seed, "conc": wl["conc"], "output": wl["output"], "repo": m["repo"], "revision": m["revision"], "t_end": time.time()}
                with open(res_path, "a") as f: f.write(json.dumps(r) + "\n")
                done.add(c["key"])
                log(f"{c['key']}: {r['j_per_tok']} J/tok counter, {r.get('dc_j_per_tok')} DC, {r.get('wall_j_per_tok')} wall, {r['tok_per_s']:.0f} tok/s, "
                    f"p95 {r['e2e_p95']}, SM {r.get('sm_mhz_mean')} MHz, R_a {r.get('r_a')} {r['flags']}")
            except Abort: raise
            except Exception as e:
                safety.check(); log(f"{c['key']}: FAILED ({e!r}); tried once more at the next start")
                with open(res_path, "a") as f: f.write(json.dumps({**c, "failed": True, "error": repr(e)[:300]}) + "\n")
                fails[c["key"]] = fails.get(c["key"], 0) + 1
                if engine.proc is not None and engine.proc.poll() is not None: started = False
            finally:
                reset(f"after {c['key']}")
        left = [c["key"] for c in plan if c["key"] not in done]
        if left and not all(fails.get(x, 0) >= 2 for x in left): log(f"stopped with {len(left)} cells left: the same command goes on"); rc = 75
        else: log(f"COMPLETE: {len(done)} cells" + (f"; failed twice and left out: {left}" if left else ""))
    except Abort as e:
        rc = core.RC.get(e.kind, 6); log(f"RUN ENDED BY SAFETY ({e.kind}): {e}")
        if e.kind == "wire":
            for tw in trips:
                if os.path.isdir(os.path.dirname(tw)):
                    with open(tw, "w") as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} clocklock5: {e}\n")
    except SystemExit as e:
        log(f"stopped ({e.code}); finished cells are kept"); rc = 75
    finally:
        engine.kill() if (safety and safety.reason) else engine.stop()
        if safety: safety.done.set()
        if ext: ext.stop()
        if a.fake: alive.set()
        meter.stop.set(); reset("at the end")
        try:
            with open(os.path.join(out, "nvml_1hz.csv"), "a") as f:      # unix_s, W, SM MHz, C, event reasons
                for x in meter.samples: f.write(",".join(str(v) for v in x) + "\n")
            rows = [json.loads(x) for x in open(res_path).read().splitlines() if x.strip()]
            with open(os.path.join(out, "summary.md"), "w") as f: f.write(summarize(rows, a.mhz))
        except Exception as e: log("summary.md not written:", repr(e))
    return rc

def main():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("run", "summary"):
        s = sub.add_parser(name)
        s.add_argument("--root", default=os.path.expanduser("~/e1readers")); s.add_argument("--fake", action="store_true")
        s.add_argument("--pairs", type=int, default=5); s.add_argument("--mhz", type=int, default=2475)
        s.add_argument("--deadline-min", type=float, default=100); s.add_argument("--gpu", type=int, default=0); s.add_argument("--port", type=int, default=0)
        s.add_argument("--win-python", default="/mnt/c/e1/venv/Scripts/python.exe"); s.add_argument("--pmd-port", default="COM3")
        s.add_argument("--shelly-json", default=r"C:\e1\shelly\find.json"); s.add_argument("--fake-window", type=float, default=1.5)
        s.add_argument("--core-root", default="/mnt/c/e1/core"); s.add_argument("--pause-file", default=""); s.add_argument("--cells", default="")
    a = p.parse_args()
    if a.cmd == "summary":
        print(summarize([json.loads(x) for x in open(a.cells).read().splitlines() if x.strip()], a.mhz)); return 0
    return cmd_run(a)

if __name__ == "__main__":
    sys.exit(main())
