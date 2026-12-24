#!/usr/bin/env python3
"""E1 core grid on the RTX 5080: one replicate (protocol v1, section 5) per run, resumable.

  core.py plan --night N                       print the randomized order of one replicate
  core.py run --night N --root DIR [--fake]     run it (or go on with it: finished cells are skipped)
  core.py run --night N --only KEY [--only KEY] measure named cells again under a NEW night number: no engine, the
                                                reference cell, each named cell's model with those cells and its idle
                                                cell, no engine. Everything else as in a replicate
  core.py run --calibrate --root DIR [--fake]   fit test of every model + saturation of the open-loop models, no grid

Where it runs: under the vLLM python in WSL on the gaming PC (the queue runner lives there). vLLM, the load, the NVML
energy counter (read by this process only, at window edges) and a 1 Hz NVML log are in WSL. PMD2X and Shelly are
logged by meters.py under the Windows python (COM3 exists only there): one Windows clock for both. Window edges are
paired between the two sides by mark files (meters.py stamps a mark within ~20 ms). Energies, tokens and their ratios
(J/token, R_a) use no clock at all. In WSL the wall clock and CLOCK_MONOTONIC are both slewed by the host sync
(smoke 0588, 20 s against Windows: +1.1% and -1.8%), CLOCK_MONOTONIC_RAW is not (+0.03%): local timing (tokens,
latencies, the window) is CLOCK_MONOTONIC_RAW, tokens per second use the Windows window, and each cell stores
clock_ratio = Windows window / local raw window - 1.
Not measured here: RAPL (not exposed in WSL), CPU temperature, kernel Xid messages.

Per cell (closed loop): settle, warm-up with spread request phases, one steady window for every stream, drain.
Open loop: Poisson arrivals at a fraction of the frozen saturation rate. Idle: model loaded and no requests; no engine.
Order: model blocks shuffled per night, cells shuffled inside a block, the reference cell at the start, middle and end.

Safety (unattended): a 12 V wire above 9.5 A, or PMD2X silent for 5 s, or the logger's heartbeat stale for 5 s, or the
GPU at 87 C for 3 s kills the engine at once and ends the run (exit 5 wire, 6 meters, 7 thermal). A wire trip leaves
ROOT/TRIP_WIRE and no run starts until a person removes it. SM clocks are reset (-rgc) at the start and on every exit.
Exit 75: stopped at the deadline or by a signal with cells left; the same command goes on.

Standard library plus pynvml (ships with vLLM); pieces reused from work/venture/checks/powercap/sweep.py.
`--fake` runs everything on a CPU: simulated GPU, server and meters (meters.py --fake as a real second process)."""
import argparse, hashlib, http.client, json, math, os, random, re, shutil, signal, subprocess, sys, threading, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "venture", "checks", "powercap")))
import sweep  # noqa: E402  (load pieces: fake GPU and server, NVML meter, clock reset, health wait)

LOGF = None
STOPPING = threading.Event()   # set by a signal: no drain, leave now
def log(*a):
    line = time.strftime("[%H:%M:%S] ") + " ".join(str(x) for x in a)
    print(line, flush=True)
    if LOGF: LOGF.write(line + "\n"); LOGF.flush()

class Abort(Exception):
    def __init__(self, kind, msg):
        super().__init__(msg); self.kind = kind

RC = {"wire": 5, "pmd": 6, "meters": 6, "thermal": 7}

# ------------------------------------------------------------------------------------------------------- the plan

def live_models(grid, dead=()):
    return [m for m in grid["models"] if not m.get("dropped") and m["id"] not in dead]

def build_plan(grid, night, dead=(), only=None):
    """List of engine launches: {"model": id or None, "cells": [...]}. model None = no engine (idle of the box).
    Each cell has a unique key; a key is run once per night (resume skips it).
    `only` (keys of closed or open-loop cells): the night holds just these cells. Its plan is the replicate's plan of
    the same night cut down: no engine, the reference cell once (sentinel-0), each model that has a named cell with
    those cells and its idle cell in the order the replicate would have had, no engine. The cells are the replicate's
    own (same key, level, output), so the driver treats them the same way. Without `only` nothing here is changed."""
    rng = random.Random(grid["seed"] * 100 + night)
    order = live_models(grid, dead); rng.shuffle(order)
    ol = grid["open_loop"]; blocks = []
    for m in order:
        cells = [{"key": f"{m['id']}/c{lv}/o{o}", "kind": "closed", "model": m["id"], "level": lv, "output": o}
                 for lv in grid["concurrency"] for o in grid["outputs"]]
        if m["id"] in ol["models"]:
            cells += [{"key": f"{m['id']}/open{int(f * 100)}", "kind": "open", "model": m["id"], "frac": f,
                       "output": ol["output"]} for f in ol["fractions"]]
        cells.append({"key": f"{m['id']}/idle", "kind": "idle", "model": m["id"]})
        rng.shuffle(cells); blocks.append({"model": m["id"], "cells": cells})
    if only:
        can = {c["key"] for b in blocks for c in b["cells"] if c["kind"] in ("closed", "open")}
        bad = sorted(set(only) - can)
        if bad: raise ValueError(f"--only: not a closed or open-loop cell of a live model in this grid: {', '.join(bad)}")
        blocks = [{"model": b["model"], "cells": [c for c in b["cells"] if c["key"] in only or c["kind"] == "idle"]}
                  for b in blocks if any(c["key"] in only for c in b["cells"])]
    ref = grid["reference"]; has_ref = any(m["id"] == ref["model"] for m in order)
    def sentinel(i):
        if not has_ref: return []
        return [{"model": ref["model"], "cells": [{"key": f"sentinel-{i}", "kind": "closed", "model": ref["model"],
                                                   "level": ref["conc"], "output": ref["output"], "sentinel": True}]}]
    def noengine(i):
        return [{"model": None, "cells": [{"key": f"noengine-{i}", "kind": "noengine", "model": None}]}]
    mid = len(blocks) // 2
    if only: seq = noengine(0) + sentinel(0) + blocks + noengine(1)
    else: seq = noengine(0) + sentinel(0) + blocks[:mid] + sentinel(1) + blocks[mid:] + sentinel(2) + noengine(1)
    plan = []
    for b in seq:   # the reference cell joins a neighbouring block of the reference model: no extra reload
        if plan and b["model"] is not None and plan[-1]["model"] == b["model"]: plan[-1]["cells"] += b["cells"]
        else: plan.append({"model": b["model"], "cells": list(b["cells"])})
    return plan

def plan_minutes(grid, plan):
    per = (grid["settle_s"] + grid["warm_s"] + grid["window_s"] + 30) / 60.0
    n = sum(len(b["cells"]) for b in plan); idle = sum(1 for b in plan for c in b["cells"] if c["kind"] in ("idle", "noengine"))
    loads = sum(1 for b in plan if b["model"])
    return (n - idle) * per + idle * (grid["idle_s"] + 15) / 60.0 + loads * 3.0

# ----------------------------------------------------------------------------------------------------- the meters

class Ext:
    """meters.py as a second process (Windows python on the PC), spoken to through files in the run folder."""
    def __init__(self, out, a, safety_cfg):
        self.out = out; self.marks = os.path.join(out, "marks"); os.makedirs(self.marks, exist_ok=True)
        try:    # a logger left by a killed run still holds COM3: end it first
            pid = int(open(os.path.join(out, "meters.pid")).read().split()[0])
            if a.fake: os.kill(pid, signal.SIGTERM)
            else: subprocess.call(["taskkill.exe", "/F", "/FI", f"PID eq {pid}", "/FI", "IMAGENAME eq python.exe"],   # only a python
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.0)
        except Exception:
            pass
        for f in ("STOP", "TRIP", "meters.hb", "meters.pid", "driver.hb"):
            if os.path.exists(os.path.join(out, f)): os.remove(os.path.join(out, f))
        for f in os.listdir(self.marks): os.remove(os.path.join(self.marks, f))
        lim = ["--wire-ma", str(safety_cfg["wire_ma"]), "--gap-s", str(safety_cfg["pmd_gap_s"])]
        if a.fake:
            cmd = [sys.executable, os.path.join(HERE, "meters.py"), "--dir", out, "--fake"] + lim
        else:
            wpath = lambda p: subprocess.check_output(["wslpath", "-w", p], text=True).strip()
            shutil.copy(os.path.join(HERE, "meters.py"), os.path.join(a.root, "meters.py"))
            cmd = [a.win_python, wpath(os.path.join(a.root, "meters.py")), "--dir", wpath(out), "--port", a.pmd_port,
                   "--shelly-json", a.shelly_json] + lim
        log("meters:", " ".join(cmd))
        self.proc = subprocess.Popen(cmd, stdout=open(os.path.join(out, "meters.out"), "a"), stderr=subprocess.STDOUT)
        t = time.time()
        while True:                                      # the heartbeat and five good PMD2X frames
            hb = self.hb()     # one read a round: the logger rewrites the file by truncating it, a second read can find it empty
            if hb is not None and hb[1] >= 5: break
            if self.proc.poll() is not None or time.time() - t > 30 or os.path.exists(os.path.join(out, "TRIP")):
                why = self.trip() or f"no PMD2X frames in 30 s (logger rc={self.proc.poll()})"
                self.stop(); raise Abort("meters", "meters did not start: " + why)
            time.sleep(0.2)
        self.n = 0

    def hb(self):
        """(beats, good frames), or None when the file is missing or caught empty in the middle of a rewrite: use one
        read for one decision. The logger keeps its truncating write: under Windows a rename over a file that the
        reader holds open can be refused, and driver.hb is read there the same way."""
        try:
            x = open(os.path.join(self.out, "meters.hb")).read().split(); return int(x[0]), int(x[1])
        except Exception:
            return None

    def trip(self):
        try: return open(os.path.join(self.out, "TRIP")).read().strip()
        except Exception: return ""

    def mark(self, since=None, wait=4.0):
        """Ask the logger for its clock now (and the window's energy since an earlier mark). Returns (id, answer)."""
        self.n += 1; mid = f"m{self.n:05d}"; p = os.path.join(self.marks, mid)
        t0 = mono_raw(); wall = time.time()
        with open(p + ".part", "w") as f: json.dump({"since": since}, f)
        os.replace(p + ".part", p + ".req")
        while mono_raw() - t0 < wait:
            try:
                ans = json.load(open(p + ".json")); ans["rt_ms"] = round((mono_raw() - t0) * 1000, 1); ans["t_local"] = wall
                return mid, ans
            except Exception:
                time.sleep(0.005)
        return mid, {"error": "the logger did not answer the mark", "t_local": wall}

    def stop(self):
        open(os.path.join(self.out, "STOP"), "w").close()
        try: self.proc.wait(8)
        except Exception: self.proc.kill()

class Safety(threading.Thread):
    """Looks twice a second; on a trip kills the engine first, then lets the main thread end the run."""
    def __init__(self, ext, meter, engine, cfg):
        super().__init__(daemon=True); self.ext, self.meter, self.engine, self.cfg = ext, meter, engine, cfg
        self.reason = None; self.done = threading.Event()

    def trip(self, kind, msg):
        if self.reason is None:
            self.reason = (kind, msg); self.engine.kill(); log(f"SAFETY STOP ({kind}): {msg}; engine killed")

    def run(self):
        last, changed, n = None, time.monotonic(), 0
        while not self.done.is_set():
            try: self.look(last, changed)
            except Exception as e: self.trip("meters", f"the safety check itself failed: {e!r}")
            hb = self.ext.hb()
            if hb != last and hb is not None: last, changed = hb, time.monotonic()
            n += 1
            try:
                with open(os.path.join(self.ext.out, "driver.hb"), "w") as f: f.write(str(n))   # meters.py ends without it
            except Exception: pass
            self.done.wait(0.5)

    def look(self, last, changed):
        if True:
            t = self.ext.trip()
            if t: self.trip(t.split()[0] if t.split()[0] in RC else "meters", t)
            hb = self.ext.hb()
            if (hb == last or hb is None) and time.monotonic() - changed > self.cfg["pmd_gap_s"]:
                self.trip("meters", f"the PMD2X/Shelly logger's heartbeat did not change for {self.cfg['pmd_gap_s']} s")
            temps = [x[3] for x in self.meter.samples[-3:]]
            if len(temps) == 3 and min(temps) >= self.cfg["gpu_temp_c"]:
                self.trip("thermal", f"GPU at {min(temps)} C or more for 3 samples (limit {self.cfg['gpu_temp_c']} C)")
            if self.meter.samples and time.time() - self.meter.samples[-1][0] > 15:
                self.trip("meters", "the NVML sampler gave nothing for 15 s: temperature is not watched")

    def check(self):
        if self.reason: raise Abort(*self.reason)
        if not self.is_alive() and not self.done.is_set(): raise Abort("meters", "the safety thread is not running")

    def sleep(self, s):
        end = mono_raw() + s
        while True:
            self.check()
            left = end - mono_raw()
            if left <= 0: return
            time.sleep(min(0.2, left))

# ----------------------------------------------------------------------------------------------------- the engine

class Engine:
    def __init__(self, grid, out, a, gpu=None):
        self.g, self.out, self.a, self.gpu = grid["engine"], out, a, gpu
        self.proc = None; self.port = a.port or self.g["port"]; self.logpath = None; self.off = 0; self.model = None
        if a.fake: sweep.fake_server(gpu, self.port)

    def start(self, m, seed, max_seqs):
        self.model = m; sweep.MODEL = m["repo"]
        if self.a.fake:
            if os.environ.get("E1_FAKE_LOAD_FAIL") == m["id"]: raise RuntimeError("fake: the model did not load")
            return
        exe = os.path.join(os.path.dirname(sys.executable), "vllm")
        head = [exe] if os.path.exists(exe) else [sys.executable, "-m", "vllm.entrypoints.cli.main"]
        args = head + ["serve", m["repo"], "--revision", m["revision"], "--port", str(self.port), "--host", "127.0.0.1",
                       "--max-model-len", str(self.g["max_model_len"]), "--gpu-memory-utilization",
                       str(self.g["gpu_memory_utilization"]), "--max-num-seqs", str(max_seqs),
                       "--no-enable-prefix-caching", "--seed", str(seed)] + list(m.get("vllm_args", []))
        self.logpath = os.path.join(self.out, f"vllm_{m['id']}.log")
        f = open(self.logpath, "a"); self.off = f.tell()
        log("starting vLLM:", " ".join(args))
        self.proc = subprocess.Popen(args, stdout=f, stderr=subprocess.STDOUT)   # same process group as this script
        try:
            sweep.wait_health(self.port, self.proc, timeout=self.g["load_timeout_s"])
        except Exception:
            self.stop(); raise

    def fit(self, grid):
        """KV cache the engine got, from its start-up log. {"kv_gib", "kv_tokens", "c_max"}; unknown stays None."""
        if self.a.fake:
            gib = json.loads(os.environ.get("E1_FAKE_KV", "{}")).get(self.model["id"], 6.0); toks = int(gib * 20000)
        else:
            with open(self.logpath, errors="replace") as f:
                f.seek(self.off); txt = f.read()
            m1 = re.search(r"Available KV cache memory:\s*([\d.]+)\s*GiB", txt)
            m2 = re.search(r"KV cache size:\s*([\d,]+)\s*tokens", txt)
            gib = float(m1.group(1)) if m1 else None; toks = int(m2.group(1).replace(",", "")) if m2 else None
        c = grid["max_concurrency"]
        if toks: c = max(1, min(c, toks // grid["fit"]["tokens_per_request"]))
        return {"kv_gib": gib, "kv_tokens": toks, "c_max": c}

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(60)
            except Exception: self.kill()
        self.proc = None

    def kill(self):
        if self.a.fake:
            self.gpu.set_busy(0)
            return
        try:
            if self.proc and self.proc.poll() is None: self.proc.kill()
        except Exception: pass
        subprocess.call(["pkill", "-9", "-f", "VLLM::|vllm serve|vllm.entrypoints"], stderr=subprocess.DEVNULL)

# ------------------------------------------------------------------------------------------------------- the load

def stream(port, n_in, n_out, rng, toks, cancel):
    """One streamed completion with random token ids as the prompt (no shared prefix). Times are CLOCK_MONOTONIC_RAW: in
    WSL the wall clock and the slewed monotonic clock both drift against the host by about 1-2% (smoke 0588). Every token increment is put
    into `toks` as (time, count) when it arrives, so tokens are counted by emission time even for a request that
    is still running when the window closes."""
    body = json.dumps({"model": sweep.MODEL, "prompt": [rng.randrange(1000, 100000) for _ in range(n_in)],
                       "max_tokens": n_out, "min_tokens": n_out, "ignore_eos": True, "temperature": 0.0,
                       "stream": True, "stream_options": {"include_usage": True, "continuous_usage_stats": True}})
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=600)
    t0 = mono_raw(); c.request("POST", "/v1/completions", body, {"Content-Type": "application/json"})
    r = c.getresponse()
    if r.status != 200: raise RuntimeError(f"HTTP {r.status}: {r.read()[:300]!r}")
    n, first = 0, None
    try:
        for raw in r:
            if cancel.is_set(): break
            line = raw.strip()
            if not line.startswith(b"data:"): continue
            data = line[5:].strip()
            if data == b"[DONE]": break
            d = json.loads(data); now = mono_raw()
            u = (d.get("usage") or {}).get("completion_tokens")
            newn = u if u is not None else n + (1 if d.get("choices") and d["choices"][0].get("text") else 0)
            if newn > n:
                if first is None: first = now
                toks.append((now, newn - n)); n = newn
    finally:
        c.close()
    return {"t0": t0, "ttft": (first or mono_raw()) - t0, "t1": mono_raw(), "n_out": n, "want": n_out}

METRICS = {"vllm:num_requests_running": "running", "vllm:num_requests_waiting": "waiting",
           "vllm:kv_cache_usage_perc": "kv", "vllm:gpu_cache_usage_perc": "kv"}
def scrape(port):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=2); c.request("GET", "/metrics")
    out = {}
    for ln in c.getresponse().read().decode(errors="replace").splitlines():
        k = METRICS.get(ln.split("{")[0].split(" ")[0])
        if k and not ln.startswith("#"):
            try: out[k] = out.get(k, 0.0) + float(ln.rsplit(" ", 1)[1])
            except ValueError: pass
    return out

# NVML clock-event reasons that are not a throttle or a cap: 0x1 "GPU idle" and 0x400 "Reliability" (the reliability
# voltage limit). On this RTX 5080 0x400 is set all the time, idle and loaded, under Ubuntu (night 0 lite, 02.12) and
# under Windows/WSL (calibration 22.12: 218 of 218 samples, nvidia-smi -q "Reliability: Active" with nothing running).
# Any other bit (applications clocks, power cap, thermal, HW slowdown, power brake, board limit...) flags the cell;
# the raw OR stays in the row as event_reasons_or.
BASE_REASONS = 0x1 | 0x400

def mono_raw():
    return time.clock_gettime(getattr(time, "CLOCK_MONOTONIC_RAW", time.CLOCK_MONOTONIC))

def num(x, nd=4):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(x, nd)

class Run:
    def __init__(self, a, grid, out, ext, meter, safety, engine):
        self.a, self.grid, self.out, self.ext, self.meter, self.safety, self.engine = a, grid, out, ext, meter, safety, engine
        g = grid
        if a.fake:   # the same code path, short
            self.T = dict(settle=0.2, warm=0.6, window=a.fake_window, idle=1.0, drain=0.6, stagger=0.2, cool=0.0, sat=1.0)
        else:
            self.T = dict(settle=g["settle_s"], warm=g["warm_s"], window=g["window_s"], idle=g["idle_s"], drain=g["drain_s"],
                          stagger=2.0, cool=g["cooldown_s"], sat=g["open_loop"]["sat_window_s"])

    def measure(self, cell, conc=0, n_out=0, rate=None, warm=None, window=None, seed=0):
        """One window with every stream. conc > 0: closed loop. rate (requests/s): Poisson arrivals. Neither: idle."""
        T = self.T; warm = T["warm"] if warm is None else warm; window = T["window"] if window is None else window
        port = self.engine.port; n_in = self.grid["input_tokens"]
        toks, res, errs = [], [], []; stop_new, cancel = threading.Event(), threading.Event(); lock = threading.Lock()
        started = [0]; dropped = [0]; ths = []; arr = []
        if rate is not None and not rate > 0: raise RuntimeError(f"open loop needs a rate above 0, got {rate}")
        def one(rng, n):
            with lock: started[0] += 1
            try:
                r = stream(port, n_in, n, rng, toks, cancel)
                with lock: res.append(r)
            except Exception as e:
                with lock: errs.append(str(e)[:200])
                time.sleep(0.5)
        def worker(i):
            rng = random.Random(seed * 1000 + i)
            time.sleep(rng.uniform(0, T["stagger"]))            # protocol: staggered starts
            n = rng.randint(max(1, n_out // 8), n_out)          # and spread phases: the first request is shorter
            while not stop_new.is_set():
                one(rng, n); n = n_out
        def arrivals():
            rng = random.Random(seed * 1000 + 999); k = 0; cap = self.grid["open_loop"]["max_in_flight"]; nxt = mono_raw()
            while not stop_new.is_set():
                nxt += rng.expovariate(rate); k += 1      # absolute schedule: thread start-up does not stretch the gaps
                while not stop_new.is_set() and nxt - mono_raw() > 0: time.sleep(min(0.2, max(0.0, nxt - mono_raw())))
                arr.append(mono_raw())
                with lock: live = started[0] - len(res) - len(errs)
                if stop_new.is_set(): break
                if live >= cap: dropped[0] += 1; continue
                t = threading.Thread(target=one, args=(random.Random(seed * 1000 + k), n_out), daemon=True); t.start(); ths.append(t)
        if conc:
            ths = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(conc)]
            for t in ths: t.start()
        elif rate:
            threading.Thread(target=arrivals, daemon=True).start()
        mets = []; win_on = threading.Event()
        def metrics_loop():
            while not win_on.wait(0.2):
                if stop_new.is_set(): return
            while win_on.is_set():
                try: mets.append(scrape(port))
                except Exception: pass
                time.sleep(1.0)
        if (conc or rate) and not self.a.fake: threading.Thread(target=metrics_loop, daemon=True).start()
        try:
            self.safety.sleep(warm)
            e0 = self.meter.energy_j(); tw0, a0, slew0 = time.time(), mono_raw(), time.monotonic(); id0, m0 = self.ext.mark(); win_on.set()
            self.safety.sleep(max(0.0, a0 + window - mono_raw()))
            e1 = self.meter.energy_j(); tw1, a1, slew1 = time.time(), mono_raw(), time.monotonic(); id1, m1 = self.ext.mark(since=id0); win_on.clear()
        finally:
            stop_new.set(); win_on.clear()
            end = time.time() + (T["drain"] if (conc or rate) and not STOPPING.is_set() else 0)
            for t in list(ths): t.join(timeout=max(0.0, end - time.time()))
            cancel.set(); end = time.time() + 15
            for t in list(ths): t.join(timeout=max(0.0, end - time.time()))
        with lock: res = list(res)
        n_tok = sum(n for (t, n) in list(toks) if a0 <= t <= a1); win = a1 - a0
        st = self.meter.window_stats(tw0, tw1)
        e = (e1 - e0) if (e0 is not None and e1 is not None) else st.get("power_integral_j")
        lat = [r for r in res if a0 <= r["t0"] <= a1 and r["n_out"] == r["want"] == n_out]
        e2e = [r["t1"] - r["t0"] for r in lat]; tpot = [(r["t1"] - r["t0"] - r["ttft"]) / max(1, r["n_out"] - 1) for r in lat]
        hist = [0] * (int(win) + 1)
        for (t, n) in list(toks):
            if a0 <= t <= a1: hist[int(t - a0)] += n
        w = m1.get("window") or {}; W = w.get("window_s"); ch = w.get("pmd_ch_j") or [None] * 16
        dc = (ch[4] + ch[7]) if ch[4] is not None and ch[7] is not None else None
        reasons = [x[4] for x in self.meter.samples if tw0 <= x[0] <= tw1]
        r = {"window_s": win, "window_wall_s": tw1 - tw0, "window_slewed_s": slew1 - slew0, "tw0": tw0, "tw1": tw1, "energy_j": e, "energy_src": "counter" if e0 is not None else "power_integral",
             "tokens": n_tok, "tok_per_s": n_tok / (W or win), "tok_per_s_local": n_tok / win, "j_per_tok": num(e / n_tok, 6) if n_tok and e else None,
             "requests_started": started[0], "requests_done": len(res), "arrivals_dropped": dropped[0],
             "arrivals_in_window": sum(1 for t in arr if a0 <= t <= a1) if rate else None,
             "rate_achieved_req_s": num(sum(1 for t in arr if a0 <= t <= a1) / (W or win), 4) if rate else None,
             "n_lat": len(lat), "e2e_p50": num(sweep.pct(e2e, .5)), "e2e_p95": num(sweep.pct(e2e, .95)),
             "ttft_p95": num(sweep.pct([x["ttft"] for x in lat], .95)), "tpot_p95": num(sweep.pct(tpot, .95), 6),
             "errors": len(errs), "error_sample": errs[:3], **{k: num(v, 3) for k, v in st.items()},
             "event_reasons_or": int(__import__("functools").reduce(lambda x, y: x | y, reasons, 0)),
             "running_mean": num(sum(m.get("running", 0) for m in mets) / len(mets), 2) if mets else None,
             "running_max": max((m.get("running", 0) for m in mets), default=None),
             "waiting_mean": num(sum(m.get("waiting", 0) for m in mets) / len(mets), 2) if mets else None,
             "kv_usage_mean": num(sum(m.get("kv", 0) for m in mets) / len(mets), 4) if mets else None,
             "kv_usage_max": max((m.get("kv", 0) for m in mets), default=None),
             "win_window_s": W, "clock_ratio": num(W / win - 1, 6) if W else None,
             "wall_clock_ratio": num(W / (tw1 - tw0) - 1, 6) if W else None,
             "mark_rt_ms": [m0.get("rt_ms"), m1.get("rt_ms")], "pmd16_j": ch[4], "slot_j": ch[7], "gpu_dc_j": num(dc, 2),
             "pmd_ch_j": ch, "pmd_frames": w.get("pmd_frames"), "pmd_gap_max_s": w.get("pmd_gap_max_s"),
             "wire_max_ma": w.get("wire_max_ma"), "shelly_1hz_j": w.get("shelly_1hz_j"),
             "shelly_aenergy_j": w.get("shelly_aenergy_j"), "shelly_n": w.get("shelly_n"), "shelly_fail": w.get("shelly_fail"),
             "shelly_edge_wh": [(m0.get("shelly") or {}).get("aenergy_wh"), (m1.get("shelly") or {}).get("aenergy_wh")],
             "tok_hist_1s": hist}
        # R_a of protocol Q1a: counter energy / DC energy (16-pin + slot feed) over the same window. No clock in it: the
        # counter is read and the logger is marked at the same two instants (the mark lags by its detection time).
        if dc and e: r["r_a"] = num(e / dc, 5)
        if dc and n_tok: r["dc_j_per_tok"] = num(dc / n_tok, 6)
        if r["shelly_1hz_j"] and n_tok: r["wall_j_per_tok"] = num(r["shelly_1hz_j"] / n_tok, 6)
        flags = []
        if errs: flags.append("request_errors")
        if not w: flags.append("no_meter_window:" + str(m1.get("error") or m0.get("error") or "no since"))
        if W and abs(W / win - 1) > 0.0005 + 0.1 / win: flags.append("clock")     # Windows vs WSL raw monotonic: 0.05% + mark jitter
        if w and (w.get("pmd_gap_max_s") or 0) > max(0.5, 0.01 * win): flags.append("pmd_dropout")
        if w and (w.get("shelly_fail") or 0) > max(1, 0.01 * win): flags.append("shelly_dropout")
        if r["event_reasons_or"] & ~BASE_REASONS: flags.append("throttle_or_cap")
        if rate and dropped[0]: flags.append("arrivals_dropped")
        r["flags"] = flags
        return r

def write_whole(path, text):
    """A small file that another process reads whole (dry run only, one POSIX system): written beside and moved over,
    so a reader finds the old text or the new one, never the empty file of a truncating write."""
    with open(path + ".tmp", "w") as f: f.write(text)
    os.replace(path + ".tmp", path)

def fake_power_mean(gpu, last=None):
    """Dry run only: the watts shown to the simulated PMD2X (fake_power.txt), and the counter reading to pass in next
    time. The card's mean power since `last` (the first time: its power now), from the fake energy counter, not its
    power at this instant: at concurrency 1 an instant between two requests is idle, 40 W, and one such value fed
    several of the five or so simulated frames of a short window (R_a 1.7 and 2.3 in closed cells whose counter was
    right)."""
    now = gpu.energy(); dt = now[1] - last[1] if last else 0
    return ((now[0] - last[0]) / dt if dt > 0 else gpu.state()[0]), now

def atomic_json(path, obj):
    with open(path + ".tmp", "w") as f: json.dump(obj, f, indent=1)
    os.replace(path + ".tmp", path)

def smi_exe():
    for exe in ("nvidia-smi.exe", "/mnt/c/Windows/System32/nvidia-smi.exe", "nvidia-smi"):
        if shutil.which(exe) or os.path.exists(exe): return exe
    return "nvidia-smi"

def on_signal(n, frame):
    STOPPING.set(); raise SystemExit(128 + n)

def cmd_run(a):
    global LOGF
    grid = json.load(open(a.grid)); root = os.path.abspath(a.root)
    name = "calib" if a.calibrate else f"night{a.night}"; out = os.path.join(root, name); os.makedirs(out, exist_ok=True)
    LOGF = open(os.path.join(out, "run.log"), "a")
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, on_signal)
    log(f"=== E1 core {name}: grid v{grid['version']} sha256 {hashlib.sha256(open(a.grid, 'rb').read()).hexdigest()[:12]}"
        + (" (FAKE)" if a.fake else ""))
    if os.path.exists(os.path.join(root, "TRIP_WIRE")):
        log("REFUSED: an earlier run stopped on a 12 V wire above the limit:", open(os.path.join(root, "TRIP_WIRE")).read().strip(),
            "| a person looks at the cable and removes", os.path.join(root, "TRIP_WIRE")); return 5
    calib_path = os.path.join(root, "calib.json")
    calib = json.load(open(calib_path)) if os.path.exists(calib_path) else {"models": {}, "saturation": {}}
    drop_path = os.path.join(root, "dropped.json")     # written by download.sh: models that could not be fetched
    not_fetched = json.load(open(drop_path)) if os.path.exists(drop_path) else {}
    for m in grid["models"]:
        if m.get("dropped"): log(f"model {m['id']} is out of the grid: {m['dropped']}")
    dead = {}
    for m in live_models(grid):
        if m["id"] in not_fetched: dead[m["id"]] = "not downloaded: " + not_fetched[m["id"]]
        elif (calib["models"].get(m["id"]) or {}).get("dropped"): dead[m["id"]] = calib["models"][m["id"]]["dropped"]
    for k, v in dead.items(): log(f"model {k} DROPPED from this run: {v}")
    models = {m["id"]: m for m in grid["models"]}
    only = sorted(set(a.only or []))
    if a.calibrate:
        plan = [{"model": m["id"], "cells": [{"key": f"calib/{m['id']}", "kind": "calib", "model": m["id"]}]}
                for m in live_models(grid, dead)]
    else:
        # One night folder holds one plan. A night of named cells started in a replicate's folder would find every
        # key finished and still write its own plan.json over the replicate's; a replicate started in a folder of
        # named cells would take their old windows for its own. Either way: refused, the other plan needs a new number.
        was = None
        try: was = sorted(json.load(open(os.path.join(out, "plan.json"))).get("only") or [])
        except FileNotFoundError: pass
        except Exception as e:
            log(f"REFUSED: {name}/plan.json cannot be read ({e!r}): not guessing what this folder was planned as"); return 2
        if was is None and os.path.exists(os.path.join(out, "cells.jsonl")): was = []   # cells and no plan: an old replicate
        if was is not None and was != only:
            say = lambda x: f"only {', '.join(x)}" if x else "the whole grid"
            log(f"REFUSED: {name} was planned as {say(was)}, this call asks for {say(only)}: a different plan needs a new night number"); return 2
        try: plan = build_plan(grid, a.night, dead, only)
        except ValueError as e:
            log(f"REFUSED: {e}"); return 2
        if only and not any(c.get("sentinel") for b in plan for c in b["cells"]):
            log(f"REFUSED: the reference model {grid['reference']['model']} is dropped: the named cells would have nothing to be compared with"); return 2
    n_cells = sum(len(b["cells"]) for b in plan)
    log(f"plan: {n_cells} cells in {len(plan)} launches, about {plan_minutes(grid, plan) / 60:.1f} h; order:",
        " > ".join(b["model"] or "no-engine" for b in plan))
    res_path = os.path.join(out, "cells.jsonl"); done, fails = set(), {}
    if os.path.exists(res_path):
        txt = open(res_path).read()
        if txt and not txt.endswith("\n"):
            with open(res_path, "a") as f: f.write("\n")
        for line in txt.splitlines():
            try: c = json.loads(line)
            except ValueError:
                log("cells.jsonl: a torn line (killed while writing) is skipped; its cell is measured again"); continue
            if c.get("failed"): fails[c["key"]] = fails.get(c["key"], 0) + 1
            else: done.add(c["key"])
    if done: log(f"resume: {len(done)} cells already measured")
    deadline = time.time() + a.deadline_min * 60
    if a.fake:
        smi = sweep.FakeSmi(os.path.join(out, "fake_gpu.json")); clk = sweep.FakeClk(smi); gpu = sweep.FakeGpu(smi, clk)
        meter = sweep.FakeMeter(gpu); alive = threading.Event()
        def power_file():
            last = None
            while not alive.wait(0.1):
                try:      # every read of the fake stays in here: fake_gpu.json is rewritten by the clock reset at the start
                    w, last = fake_power_mean(gpu, last)
                    write_whole(os.path.join(out, "fake_power.txt"), str(w))     # an empty file reads as 40 W in meters.py
                except Exception: pass
        threading.Thread(target=power_file, daemon=True).start(); env = {"fake": True}
    else:
        gpu = None; clk = sweep.Clk(a.gpu); meter = sweep.Meter(a.gpu)
        env = sweep.env_capture(False); exe = smi_exe()
        env.update(platform="WSL2 on Windows: no RAPL, no CPU temperature, no Xid log", smi=subprocess.run(
            [exe, "--query-gpu=name,driver_version,vbios_version,power.limit,power.default_limit,clocks.sm,clocks.max.sm,"
             "pcie.link.gen.current,pcie.link.width.current,fan.speed,temperature.gpu", "--format=csv"],
            capture_output=True, text=True).stdout.strip(), energy_counter=meter.has_counter,
            repo_head=subprocess.run(["git", "-C", HERE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip())
        log("NVML energy counter:", "yes" if meter.has_counter else "NO (power integral, flagged per cell)")
    def reset_clocks(when):
        try: clk.reset(); log(f"SM clocks reset (-rgc) {when}")
        except Exception as e: log(f"SM clock reset {when} FAILED: {e}")
    reset_clocks("at the start")
    atomic_json(os.path.join(out, "plan.json"), {"night": a.night, "grid": grid, "env": env, "plan": plan, "dead": dead,
                                                 "calib": calib, "t": time.time(), **({"only": only} if only else {})})
    engine = Engine(grid, out, a, gpu); ext = safety = None; rc = 0; stop_after = int(os.environ.get("E1_FAKE_STOP_AFTER", "0")); k = 0
    written = [0]
    def flush_nvml():
        try:
            rows = meter.samples[written[0]:]; written[0] += len(rows)
            with open(os.path.join(out, "nvml_1hz.csv"), "a") as f:
                for x in rows: f.write(",".join(str(v) for v in x) + "\n")     # unix_s, W, SM MHz, C, event reasons
        except Exception as e: log("nvml_1hz.csv not written:", e)
    def record(cell, r):
        r = {**cell, **r, "night": a.night, "t_end": time.time()}
        if cell.get("model"): r.update(repo=models[cell["model"]]["repo"], revision=models[cell["model"]]["revision"],
                                       precision=models[cell["model"]]["precision"])
        with open(res_path, "a") as f: f.write(json.dumps(r) + "\n")
        return r
    try:
        ext = Ext(out, a, grid["safety"]); safety = Safety(ext, meter, engine, grid["safety"]); safety.start()
        run = Run(a, grid, out, ext, meter, safety, engine); T = run.T
        need = T["settle"] + T["warm"] + T["window"] + T["drain"] + 60
        def check_load(r, what):
            if engine.proc is not None and engine.proc.poll() is not None: raise RuntimeError(f"{what}: the engine exited (rc={engine.proc.returncode})")
            if not r["tokens"]: raise RuntimeError(f"{what}: no tokens in the window")
            if r["errors"] > max(2, 0.01 * r["requests_started"]): raise RuntimeError(f"{what}: {r['errors']} request errors: {r['error_sample'][:1]}")
        # A night of named cells is read against its reference cell: while that one has no window (its load or
        # its window failed above), nothing after it is measured, so the two stay next to each other in time.
        ref_at = next((i for i, b in enumerate(plan) if any(c.get("sentinel") for c in b["cells"])), len(plan))
        ref_undone = lambda: bool(only) and any(c.get("sentinel") and c["key"] not in done for b in plan for c in b["cells"])
        for li, b in enumerate(plan):
            safety.check()
            todo = [c for c in b["cells"] if c["key"] not in done and fails.get(c["key"], 0) < 2]
            if not todo: continue
            if time.time() + need > deadline: break
            if li > ref_at and ref_undone():
                log("the reference cell of this night has no window yet: the named cells wait for it (the same command goes on)"); rc = 75; break
            free = shutil.disk_usage(out).free / 2 ** 30
            if free < grid["safety"]["disk_free_gb"]:
                log(f"DISK: {free:.1f} GB free under {out}, less than {grid['safety']['disk_free_gb']} GB: stopping"); rc = 8; break
            m = models.get(b["model"]) if b["model"] else None
            if m is None:
                engine.stop()
                for c in todo:
                    safety.sleep(T["settle"]); r = record(c, run.measure(c, window=T["idle"], warm=min(T["warm"], 10)))
                    log(f"{c['key']}: counter {(r['energy_j'] or 0) / r['window_s']:.1f} W, wall {r['shelly_1hz_j'] and round(r['shelly_1hz_j'] / r['win_window_s'], 1)} W {r['flags']}")
                    done.add(c["key"])
                continue
            if m["id"] in dead: continue
            fit0 = calib["models"].get(m["id"]) or {}
            try:
                t0 = time.time(); engine.start(m, seed=grid["seed"] + a.night, max_seqs=grid["max_concurrency"])
                fit = engine.fit(grid); fit["load_s"] = round(time.time() - t0, 1)
            except Abort: raise
            except Exception as e:
                safety.check()                       # a safety stop during the load is not "did not load"
                log(f"model {m['id']} DID NOT LOAD, its cells are skipped in this run: {e}")
                for c in todo: record(c, {"failed": True, "error": f"engine did not start: {e}"[:300]}); fails[c["key"]] = fails.get(c["key"], 0) + 1
                engine.stop(); continue
            log(f"model {m['id']} up in {fit['load_s']} s: KV {fit['kv_gib']} GiB, {fit['kv_tokens']} tokens, max concurrency {fit['c_max']}")
            if fit["kv_gib"] is None: log("fit: no KV cache line in the engine log; the model is kept, achieved batch is logged per cell")
            if fit0 and fit.get("kv_tokens") and fit["kv_tokens"] // grid["fit"]["tokens_per_request"] < fit0["c_max"]:
                log(f"WARNING: this launch got {fit['kv_tokens']} KV tokens, fewer than the frozen max concurrency {fit0['c_max']} needs; cells keep kv_tokens_now")
            if not fit0:     # the first fit is the frozen one: concurrency levels do not move between replicates
                if fit["kv_gib"] is not None and fit["kv_gib"] < grid["fit"]["kv_min_gib"]:
                    fit["dropped"] = f"fit test: KV cache {fit['kv_gib']} GiB < {grid['fit']['kv_min_gib']} GiB"
                calib["models"][m["id"]] = fit0 = fit; atomic_json(calib_path, calib)
            if fit0.get("dropped"):
                dead[m["id"]] = fit0["dropped"]; log(f"model {m['id']} DROPPED: {fit0['dropped']}"); engine.stop(); continue
            c_max = fit0["c_max"]
            if not a.fake:   # warm the engine once (CUDA graphs, allocator), outside any window
                run.measure({}, conc=8, n_out=32, warm=5, window=5, seed=7)
            for c in todo:
                if time.time() + need > deadline: break
                if ref_undone() and not c.get("sentinel"): break      # same block as the reference cell: see above
                seed = zlib.crc32(f"{grid['seed']}/{a.night}/{c['key']}".encode()) % 1000000; k += 1   # same on resume, new each night
                try:
                    safety.sleep(T["settle"])
                    if c["kind"] in ("open", "calib") and m["id"] in grid["open_loop"]["models"] and m["id"] not in calib["saturation"]:
                        s = run.measure({}, conc=c_max, n_out=grid["open_loop"]["output"], window=T["sat"], seed=seed + 5000)
                        check_load(s, f"saturation of {m['id']}")     # a bad window must never be frozen for three runs
                        if "throttle_or_cap" in s["flags"]: raise RuntimeError("saturation window throttled or capped: not frozen")
                        calib["saturation"][m["id"]] = {"req_per_s": s["tok_per_s"] / grid["open_loop"]["output"],
                                                        "tok_per_s": s["tok_per_s"], "conc": c_max, "t": time.time(), "run": name}
                        atomic_json(calib_path, calib); log(f"saturation of {m['id']} frozen: {s['tok_per_s']:.0f} tok/s")
                    if c["kind"] == "idle":
                        r = run.measure(c, window=T["idle"], warm=min(T["warm"], 10))
                    elif c["kind"] == "calib":
                        r = run.measure(c, conc=min(16, c_max), n_out=128, warm=min(T["warm"], 10), window=min(T["window"], 30), seed=seed)
                    elif c["kind"] == "open":
                        rate = c["frac"] * calib["saturation"][m["id"]]["req_per_s"]
                        r = run.measure(c, rate=rate, n_out=c["output"], seed=seed); r["rate_req_s"] = rate
                    else:
                        conc = c_max if c["level"] == "max" else int(c["level"])
                        if c["level"] == "max" and c_max <= max(x for x in grid["concurrency"] if x != "max"):
                            log(f"{c['key']}: skipped, the fit test allows only {c_max} at once (same as a lower level)")
                            record(c, {"skipped": f"max concurrency {c_max} is not above the fixed levels"}); done.add(c["key"]); continue
                        r = run.measure(c, conc=min(conc, c_max), n_out=c["output"], seed=seed); r["conc"] = min(conc, c_max)
                        # The KV cache differs between launches (calibration 22.12: +-1,536 tokens with free memory):
                        # a launch that cannot hold every stream of this cell queues or preempts, so mark the cell.
                        if fit.get("kv_tokens") and r["conc"] * (grid["input_tokens"] + c["output"]) > fit["kv_tokens"]:
                            r["flags"].append("kv_short")
                    if c["kind"] != "idle": check_load(r, c["key"])
                    r = record(c, {**r, "seed": seed, "c_max": c_max, "kv_gib": fit0.get("kv_gib"), "kv_tokens_now": fit.get("kv_tokens")}); done.add(c["key"])
                    log(f"{c['key']}: {r['j_per_tok']} J/tok counter, {r.get('dc_j_per_tok')} DC, {r.get('wall_j_per_tok')} wall, "
                        f"{r['tok_per_s']:.0f} tok/s, R_a {r.get('r_a')}, batch {r['running_mean']}, err {r['errors']} {r['flags']}")
                except Abort: raise
                except Exception as e:
                    log(f"{c['key']}: FAILED ({e!r}); it is tried once more at the next start")
                    safety.check()
                    record(c, {"failed": True, "error": repr(e)[:300]}); fails[c["key"]] = fails.get(c["key"], 0) + 1
                    if engine.proc is not None and engine.proc.poll() is not None:
                        log(f"the engine of {m['id']} is gone: the rest of its block waits for the next start"); break
                if stop_after and len(done) >= stop_after: raise SystemExit(143)
            engine.stop(); flush_nvml(); safety.sleep(T["cool"])
        left = [c["key"] for b in plan if b["model"] not in dead for c in b["cells"] if c["key"] not in done]
        if rc == 0 and left:
            given_up = [x for x in left if fails.get(x, 0) >= 2]
            if len(given_up) == len(left): log(f"finished; {len(left)} cells failed twice and are left out: {given_up}")
            else: log(f"stopped with {len(left)} cells left (deadline): the same command goes on"); rc = 75
        elif rc == 0: log(f"COMPLETE: {len(done)} cells of {name}")
    except Abort as e:
        rc = RC.get(e.kind, 6); log(f"RUN ENDED BY SAFETY ({e.kind}): {e}")
        if e.kind == "wire":
            with open(os.path.join(root, "TRIP_WIRE"), "w") as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {name}: {e}\n")
    except SystemExit as e:
        log(f"stopped by a signal ({e.code}); finished cells are kept"); rc = 75
    finally:
        engine.kill() if (safety and safety.reason) else engine.stop()
        if safety: safety.done.set()
        if ext: ext.stop()
        if a.fake: alive.set()
        meter.stop.set(); reset_clocks("at the end")
        flush_nvml()
    return rc

def main():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "run"):
        s = sub.add_parser(name)
        s.add_argument("--grid", default=os.path.join(HERE, "grid.json")); s.add_argument("--night", type=int, default=1)
        s.add_argument("--root", default=os.path.expanduser("~/e1core")); s.add_argument("--fake", action="store_true")
        s.add_argument("--calibrate", action="store_true"); s.add_argument("--deadline-min", type=float, default=520)
        s.add_argument("--gpu", type=int, default=0); s.add_argument("--port", type=int, default=0)
        s.add_argument("--win-python", default="/mnt/c/e1/venv/Scripts/python.exe"); s.add_argument("--pmd-port", default="COM3")
        s.add_argument("--shelly-json", default=r"C:\e1\shelly\find.json"); s.add_argument("--fake-window", type=float, default=1.5)
        s.add_argument("--only", action="append", metavar="KEY", help="measure only this cell (repeatable), with the "
                       "reference cell, its model's idle cell and the two no-engine cells; needs a new night number")
    a = p.parse_args()
    if a.only and a.calibrate: p.error("--only names cells of a night; it does not go with --calibrate")
    if a.cmd == "plan":
        grid = json.load(open(a.grid))
        try: plan = build_plan(grid, a.night, only=sorted(set(a.only or [])))
        except ValueError as e: p.error(str(e))
        for b in plan: print(b["model"] or "no-engine", "|", " ".join(c["key"].split("/", 1)[-1] for c in b["cells"]))
        n = [c for b in plan for c in b["cells"]]
        print(f"{len(n)} cells: {sum(c['kind'] == 'closed' and not c.get('sentinel') for c in n)} closed, "
              f"{sum(c['kind'] == 'open' for c in n)} open-loop, {sum(bool(c.get('sentinel')) for c in n)} reference, "
              f"{sum(c['kind'] in ('idle', 'noengine') for c in n)} idle; about {plan_minutes(grid, plan) / 60:.1f} h")
        return 0
    return cmd_run(a)

if __name__ == "__main__":
    sys.exit(main())
