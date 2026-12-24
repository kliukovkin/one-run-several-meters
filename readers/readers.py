#!/usr/bin/env python3
"""E1 reader controls on the RTX 5080: does a reader that touches the NVML energy counter only at the two ends of its
window still lose energy when someone else reads the counter, and how much per read? Asked by the review of draft
v0.1 (council-draft-v0.1-2026-12-22.md); plan and cost: ../roadmap-updates.md section 16.

  readers.py plan [--smoke]                     print the order of the runs and the hours
  readers.py run --root DIR [--smoke] [--fake]  run them (or go on: finished runs are skipped)
  readers.py tools --root DIR                   look for the real tools on this PC and write DIR/tools.json
  readers.py summary --runs FILE [--md FILE]    table per stage: counter against DC, loss per read, read counts

One run = one window of the victim (victim.py) under a steady matmul load (load.py), with or without a second
reader (aggressor.py, or a real tool through tool_reader.py). The reference is DC power measured at the card: PMD2X
channel 4 (16-pin) plus channel 7 (slot feed), with the wall plug beside it, both logged by core's meters.py and cut
by the victim's own marks. Order: blocks, each mode once per block in random order, so drift is spread over modes.

Where it runs: this file under any python 3 in WSL on the gaming PC; the victim, the second reader and the load
under the Windows python (C:\\e1\\venv), as on 6 December; CodeCarbon and Zeus under the python named in tools.json.
This process and the wrapper make no NVML call while a window is open: no sampler, and nvidia-smi (clock reset, the
look for a game) only between runs. Temperature and SM clock come from the victim, read outside its window.

Safety (unattended): a 12 V wire above 9.5 A, PMD2X silent for 5 s or the logger's heartbeat stale for 5 s stops the
load at once and ends the run (exit 5 wire, 6 meters); 87 C at a window end ends it (exit 7). The load also stops by
itself when this process stops writing its heartbeat. Pause for the owner's games: the same C:\\e1\\core\\PAUSE file
as the core grid (pause.bat / resume.bat there), looked at twice a second; a GPU process that was not there at the
start is looked for between runs. The load is stopped, the open run is dropped and shot again after the pause.
Exit 75: runs left (deadline, signal); the same command goes on. Exit 4: three runs in a row failed, the load died
three times, or a stage ended without a usable baseline: nothing to analyse, someone reads the logs. `--fake`: every process is real, the card, the
meters and the tools are simulated (nv.py: a shared counter that loses 1.9 J per read)."""
import argparse, hashlib, json, os, random, re, shutil, signal, statistics, subprocess, sys, threading, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__)); CORE = os.path.normpath(os.path.join(HERE, "..", "core"))
sys.path.insert(0, CORE); sys.path.insert(0, HERE)
import core  # noqa: E402  (meters.py as a second process, the log, the exit codes)
from core import log, Abort  # noqa: E402

CHILD_FILES = ("nv.py", "victim.py", "aggressor.py", "load.py", "tool_reader.py")
ALLOW = re.compile(r"^(python|python3|nvidia[^\\]*|nvcontainer|dwm|explorer|searchhost|textinputhost|shellexperiencehost|"
                   r"startmenuexperiencehost|widgets|msedgewebview2|chrome|msedge|claude|code|windowsterminal|wsl|wslhost|vmmem.*)\.exe$")

class Paused(Exception):
    pass

class LoadDied(Exception):
    pass

class GiveUp(Exception):
    pass

def taskkill(pid):
    """End a Windows python by its process id, with what it started (nvidia-smi under tool_reader.py). Only a python."""
    exe = shutil.which("taskkill.exe") or "/mnt/c/Windows/System32/taskkill.exe"
    try:
        subprocess.call([exe, "/F", "/T", "/FI", f"PID eq {pid}", "/FI", "IMAGENAME eq python.exe"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    except Exception as e:
        log(f"taskkill of {pid} did not run: {e!r}")

def wpath(p):
    m = re.match(r"^/mnt/([a-z])/(.*)$", p)
    if m: return f"{m.group(1).upper()}:\\" + m.group(2).replace("/", "\\")
    return subprocess.check_output(["wslpath", "-w", p], text=True).strip()

def tail(path, n=300):
    try: return open(path, errors="replace").read()[-n:].strip()
    except Exception: return ""

def start_ext(out, a, cfg):
    """core.Ext, started again when its start trips over the heartbeat file being rewritten (papers NEXT 17a: two
    reads in one condition, the second can be empty). The next start ends the logger the failed one left."""
    for _ in range(3):
        try: return core.Ext(out, a, cfg)
        except TypeError as e: log(f"the logger's start raced on its heartbeat file ({e!r}): once more"); time.sleep(1.0)
    return core.Ext(out, a, cfg)

# ------------------------------------------------------------------------------------------------------- the plan

def build_runs(plan, smoke=False, only=None):
    """Every run with a unique key: stage / block / mode. Inside a block each mode comes once (the baseline twice
    where the stage lists it twice), in an order drawn from the seed, the stage and the block."""
    runs = []
    for st in plan["stages"]:
        if only and st["id"] not in only: continue
        for b in range(1, (plan["smoke"]["reps"] if smoke else st["reps"]) + 1):
            ms = list(dict.fromkeys(st["modes"])) if smoke else list(st["modes"])
            random.Random(f"{plan['seed']}/{st['id']}/{b}").shuffle(ms); seen = {}
            for m in ms:
                seen[m] = seen.get(m, 0) + 1
                runs.append({"key": f"{st['id']}/b{b}/{m}" + (f"#{seen[m]}" if seen[m] > 1 else ""),
                             "stage": st["id"], "block": b, "mode": m, "load": st["load"]})
    return runs

def timings(plan, smoke=False, fake_window=None):
    T = {k: plan[k + "_s"] for k in ("window", "warm", "lead", "victim_lead", "tail", "gap", "cool")}
    if smoke: T.update({k[:-2]: v for k, v in plan["smoke"].items() if k.endswith("_s")})
    if fake_window: T.update(window=fake_window, warm=0.3, lead=0.3, victim_lead=0.2, tail=0.3, gap=0.1, cool=0.0)
    return T

def plan_hours(runs, T):
    blocks = len({(r["stage"], r["block"]) for r in runs})
    per = T["window"] + T["lead"] + T["victim_lead"] + T["tail"] + T["gap"] + 8      # 8 s: process starts and stops
    return (len(runs) * per + blocks * (T["warm"] + T["cool"] + 10)) / 3600.0

# -------------------------------------------------------------------------------------------------- the processes

class Child:
    """One helper process. Under the Windows python on the PC (paths converted), under this python in a dry run.
    It tells its own process id in its ready file and ends when its stop file appears; a Windows process that does
    not is ended by that id (killing the WSL side of it does not reach it)."""
    def __init__(self, s, name, script, build, kind="win", python=None):
        self.win = kind == "win" and not s.fake; P = wpath if self.win else (lambda x: x)
        base = os.path.join(s.raw, name); self.name, self.ready, self.stopf, self.outf = name, base + ".ready", base + ".stop", base + ".out"
        for f in (self.ready, self.stopf):
            if os.path.exists(f): os.remove(f)
        py = python or (s.a.win_python if self.win else sys.executable)
        self.cmd = [py, P(os.path.join(s.bin if self.win else HERE, script))] + build(P, self) + (["--fake", s.out] if s.fake else [])
        self.proc = subprocess.Popen(self.cmd, stdout=open(self.outf, "a"), stderr=subprocess.STDOUT)

    def wait_ready(self, watch, timeout):
        t = time.time()
        while not os.path.exists(self.ready):
            watch.check()
            if self.proc.poll() is not None:
                raise RuntimeError(f"{self.name} ended before it was ready (rc={self.proc.returncode}): {tail(self.outf)}")
            if time.time() - t > timeout: raise RuntimeError(f"{self.name} was not ready in {timeout} s: {tail(self.outf)}")
            time.sleep(0.1)

    def stop(self, grace=8.0):
        try: open(self.stopf, "w").close()
        except OSError: pass
        try:
            self.proc.wait(grace); return
        except Exception:
            self.kill()

    def kill(self):
        try: pid = int(open(self.ready).read().split()[0])
        except Exception: pid = None
        if self.win and pid: taskkill(pid)
        try: self.proc.kill()
        except Exception: pass

class Watch(threading.Thread):
    """Twice a second: the heartbeats (meters.py and load.py both end without them), the logger's TRIP file and its
    own heartbeat, the PAUSE file. A trip stops the load first, then lets the main thread end the run."""
    def __init__(self, s, ext, cfg):
        super().__init__(daemon=True); self.s, self.ext, self.cfg = s, ext, cfg
        self.reason = None; self.pause = False; self.done = threading.Event(); self.smi_seen = []

    def trip(self, kind, msg):
        if self.reason is None:
            self.reason = (kind, msg); self.s.stop_load(now=True); log(f"SAFETY STOP ({kind}): {msg}; load stopped")

    def run(self):
        last, changed, n = None, time.monotonic(), 0
        while not self.done.is_set():
            n += 1
            for f in (os.path.join(self.ext.out, "driver.hb"), self.s.hb):
                try:
                    with open(f, "w") as fh: fh.write(str(n))
                except Exception: pass
            try:
                t = self.ext.trip()
                if t: self.trip(t.split()[0] if t.split()[0] in core.RC else "meters", t)
                hb = self.ext.hb()
                if hb != last and hb is not None: last, changed = hb, time.monotonic()
                elif time.monotonic() - changed > self.cfg["pmd_gap_s"]:
                    self.trip("meters", f"the PMD2X/Shelly logger's heartbeat did not change for {self.cfg['pmd_gap_s']} s")
                self.pause = os.path.exists(self.s.pause_file)
            except Exception as e:
                self.trip("meters", f"the safety check itself failed: {e!r}")
            for _ in range(5):          # 10 looks a second: someone else's nvidia-smi in WSL lives for a fraction of one
                if smi_running(): self.smi_seen.append(time.time())
                if self.done.wait(0.1): break

    def check(self, pause=True):
        if self.reason: raise Abort(*self.reason)
        if not self.is_alive() and not self.done.is_set(): raise Abort("meters", "the watch thread is not running")
        if pause and self.pause: raise Paused("PAUSE file")

    def sleep(self, sec, pause=True):
        end = time.monotonic() + sec
        while True:
            self.check(pause); left = end - time.monotonic()
            if left <= 0: return
            time.sleep(min(0.2, left))

def smi_running():
    """Is an nvidia-smi process alive in this WSL right now (the queue runner's status query, another task)? Reads
    /proc only. The tools of stage B that run nvidia-smi from Windows are not seen here, and need not be."""
    try:
        for p in os.listdir("/proc"):
            if p.isdigit():
                try:
                    if open(f"/proc/{p}/comm").read().strip() == "nvidia-smi": return True
                except OSError: pass
    except OSError: pass
    return False

class Session:
    def __init__(self, a, plan, out, T):
        self.a, self.plan, self.out, self.fake, self.T = a, plan, out, a.fake, T
        self.raw = os.path.join(out, "raw"); os.makedirs(self.raw, exist_ok=True)
        self.marks = os.path.join(out, "marks"); self.bin = os.path.join(a.root, "bin"); self.hb = os.path.join(out, "load.hb")
        self.pause_file = a.pause_file or os.path.join(a.root if a.fake else a.core_root, "PAUSE")
        self.load = None; self.reader = None; self.watch = None; self.base = set(); self.smi = None if a.fake else core.smi_exe()
        if not a.fake:      # the Windows python reads its scripts from C:
            os.makedirs(self.bin, exist_ok=True)
            for f in CHILD_FILES: shutil.copy(os.path.join(HERE, f), os.path.join(self.bin, f))

    def seq(self):
        p = os.path.join(self.out, "seq")
        try: n = int(open(p).read()) + 1
        except Exception: n = 1
        with open(p, "w") as f: f.write(str(n))
        return n

    # --- the load
    def start_load(self, mode):
        self.stop_load()
        name = f"load{self.seq():04d}"
        self.load = Child(self, name, "load.py", lambda P, c: [mode, "--ready", P(c.ready), "--stop", P(c.stopf), "--hb", P(self.hb),
                                                               "--out", P(os.path.join(self.raw, name + ".json"))])
        try: self.load.wait_ready(self.watch, 90)
        except RuntimeError as e: raise LoadDied(str(e))
        log(f"load {mode} is up")

    def stop_load(self, now=False):
        c, self.load = self.load, None
        if c: c.stop(0 if now else 10)

    def load_alive(self, when):
        if self.load is None or self.load.proc.poll() is not None:
            raise LoadDied(f"the load was gone {when}" + (f" (rc={self.load.proc.returncode}): {tail(self.load.outf)}" if self.load else ""))

    def stop_reader(self, grace=8.0):
        c, self.reader = self.reader, None
        if c: c.stop(grace)

    # --- the pause for games
    def gpu_apps(self):
        if self.fake: return {"game.exe"} if os.path.exists(os.path.join(self.out, "FOREIGN")) else set()
        try: txt = subprocess.run([self.smi], capture_output=True, text=True, timeout=30).stdout
        except Exception: return set()
        return {x.lower() for x in re.findall(r"[^\\ ]+\.exe", txt, flags=re.I)}

    def foreign(self):
        return " ".join(sorted(x for x in self.gpu_apps() - self.base if not ALLOW.match(x))[:3])

    def why_pause(self):
        if os.path.exists(self.pause_file): return "PAUSE file"
        f = self.foreign()
        return f"foreign GPU process: {f}" if f else ""

    def pause_wait(self, why, deadline):
        """The card is free now. Wait until PAUSE is gone and no foreign process is on the card, or PAUSE is older than
        30 min and no foreign process was seen for 10 min (he forgot resume.bat). The rules of core/run_core.sh."""
        self.stop_reader(2); self.stop_load()
        log(f"PAUSE: {why}; load stopped, the card is free")
        with open(os.path.join(self.out, "pauses.log"), "a") as f: f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} pause {why}\n")
        step = 0.2 if self.fake else 15; last = time.time()
        while True:
            self.watch.sleep(step, pause=False)
            if time.time() > deadline: raise SystemExit(75)
            f = self.foreign(); here = os.path.exists(self.pause_file)
            if f: last = time.time()
            if not here and not f: break
            try: old = time.time() - os.path.getmtime(self.pause_file) > 1800
            except OSError: old = False
            if here and old and time.time() - last > 600:
                os.remove(self.pause_file); log("PAUSE expired, no game for 10 min"); break
        with open(os.path.join(self.out, "pauses.log"), "a") as f: f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} resume\n")
        self.watch.pause = False; log("resumed")

    # --- one run
    def start_reader(self, rid, spec, seed, tools):
        if spec["kind"] == "aggressor":
            self.reader = Child(self, rid + "_reader", "aggressor.py", lambda P, c: [
                "--out", P(os.path.join(self.raw, rid + "_reader.csv")), "--ready", P(c.ready), "--stop", P(c.stopf),
                "--sched", spec["sched"], "--hz", str(spec["hz"]), "--seed", str(seed), "--max-s", str(self.T["window"] + 90)])
            self.reader.wait_ready(self.watch, 30); return
        t = tools[spec["tool"]]
        self.reader = Child(self, rid + "_reader", "tool_reader.py", lambda P, c: [
            spec["tool"], "--out", P(os.path.join(self.raw, rid + "_tool.json")), "--ready", P(c.ready), "--stop", P(c.stopf),
            "--max-s", str(self.T["window"] + 150)] + (["--exe", t["exe"]] if t.get("exe") else []),
            kind=t.get("kind", "win"), python=t.get("python"))
        try: self.reader.wait_ready(self.watch, 120)
        except RuntimeError as e:       # the tool's own words, not only "it ended": the report quotes them
            try: why = json.load(open(os.path.join(self.raw, rid + "_tool.json"))).get("failed")
            except Exception: why = None
            raise RuntimeError(f"tool {spec['tool']} failed: {why}" if why else str(e))

    def one_run(self, r, tools):
        mode = self.plan["modes"][r["mode"]]; spec = mode.get("reader"); T = self.T; w = self.watch
        if spec and spec["kind"] == "tool" and tools.get(spec["tool"], {}).get("unavailable"):
            return {"skipped": tools[spec["tool"]]["unavailable"]}
        rid = f"r{self.seq():04d}"; seed = zlib.crc32(f"{self.plan['seed']}/{r['key']}".encode()) % 1000000; vic = None
        self.load_alive("before the run")
        try:
            if spec: self.start_reader(rid, spec, seed, tools)
            w.sleep(T["lead"]); self.load_alive("before the window"); t_open = time.time()
            vic = Child(self, rid + "_victim", "victim.py", lambda P, c: [
                "--id", rid, "--dir", P(self.raw), "--marks", P(self.marks), "--mode", mode["victim"], "--ready", P(c.ready),
                "--hz", str(mode.get("hz", 0)), "--window", str(T["window"]), "--lead", str(T["victim_lead"])])
            t = time.time()
            while vic.proc.poll() is None:
                w.check()
                if time.time() - t > T["window"] + T["victim_lead"] + 90: raise RuntimeError("the victim did not end in time")
                time.sleep(0.2)
            self.load_alive("at the end of the window")       # a window over an idle card must not count as measured
            w.sleep(T["tail"])
        finally:
            if vic is not None and vic.proc.poll() is None: vic.kill()     # paused or stuck: it must not read into the next window
            self.stop_reader()
        vp = os.path.join(self.raw, rid + "_victim.json")
        if not os.path.exists(vp): raise RuntimeError(f"the victim wrote no result (rc={vic.proc.returncode}): {tail(vic.outf)}")
        v = json.load(open(vp)); m = {}; t = time.time()
        while time.time() - t < 6:
            try: m = json.load(open(os.path.join(self.marks, rid + "b.json"))); break
            except Exception: time.sleep(0.05)
        row = build_row(r, rid, mode, v, m, seed)
        row["wsl_smi_seen"] = sum(1 for x in w.smi_seen if t_open <= x <= time.time())     # looks that saw an nvidia-smi in WSL
        if row["wsl_smi_seen"] and not (spec and spec.get("tool") == "smi-once"): row["flags"].append("wsl_nvidia_smi_in_window")
        if mode["victim"] == "self":
            row["reader_log"] = log_stats(read_log(os.path.join(self.raw, rid + "_self.csv")), v, True)
            # The victim's own count, not the log's rows inside the window minus the two edge reads: the log holds
            # the edges' times rounded to 1 us and the window's bounds are not rounded, so each edge row fell outside
            # the window about every second time and 1 or 2 reads the card did were not counted (smoke 2026-12-23:
            # 98 for 99, 998 for 999; J per read came out up to 2% high, 2.4 for 1.9 in the dry run's short window).
            row["extra_reads"] = v["reads_between"]
        elif spec and spec["kind"] == "aggressor":
            p = os.path.join(self.raw, rid + "_reader.csv")
            if not os.path.exists(p): raise RuntimeError(f"the second reader wrote no log: {tail(os.path.join(self.raw, rid + '_reader.out'))}")
            row["reader_log"] = log_stats(read_log(p), v, True); row["extra_reads"] = row["reader_log"]["reads_in_window"]
            if not row["reader_log"]["covers_window"]: row["flags"].append("reader_partial")
        elif spec:
            try: tj = json.load(open(os.path.join(self.raw, rid + "_tool.json")))
            except Exception: tj = {"failed": "no result file: " + tail(os.path.join(self.raw, rid + "_reader.out"))}
            if tj.get("failed"): raise RuntimeError(f"tool {spec['tool']} failed: {tj['failed']}")
            row["tool"] = {**tj, "kind": tools[spec["tool"]].get("kind"), "version": tj.get("version") or tools[spec["tool"]].get("version")}
        else:
            row["extra_reads"] = 0
        return row

# ------------------------------------------------------------------------------------------------- rows and table

def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None

def read_log(path):
    rows = []
    with open(path) as f:
        next(f, None)
        for ln in f:
            x = ln.split(",")
            if len(x) >= 4: rows.append((float(x[0]), float(x[1]), float(x[2]), float(x[3])))
    return rows

LOG_ROUND = 1e-6     # s: victim.py and aggressor.py write their read times with six decimals

def log_stats(rows, v, same_clock):
    """What a logged reader did inside the victim's window: how many reads really happened, how long each call took,
    how the counter moved between them. Counted on time.perf_counter (one clock for every process of one system) when
    both ran on the same system, else on the wall clock. The logs keep times to the microsecond and the victim's result
    keeps them whole, so a read at an edge may sit up to half a microsecond outside in the log: the window is taken
    LOG_ROUND wider on each side. Without it the victim's own two end reads in a `self` log (they are the window's
    edges) were each left out about every second time, so `reads_in_window`, `hz_in_window`, `reader_de_j` and `reader_span_s`
    of a `self` row covered them or not at random (its `extra_reads` does not come from here: one_run)."""
    col, lo, hi = (1, v["pc0"], v["pc1"]) if same_clock else (0, v["tw0"], v["tw1"])
    w = [r for r in rows if lo - LOG_ROUND <= r[col] <= hi + LOG_ROUND]
    out = {"reads_total": len(rows), "reads_in_window": len(w), "count_clock": "perf_counter" if same_clock else "epoch",
           "covers_window": bool(rows) and rows[0][col] <= lo + 0.5 and rows[-1][col] >= hi - 0.5}
    if len(w) < 2: return out
    gaps = [(y[col] - x[col]) * 1000 for x, y in zip(w, w[1:])]; durs = [x[2] for x in w]
    inc = [y[3] - x[3] for x, y in zip(w, w[1:])]; ups = [d for d in inc if d != 0]
    out.update(hz_in_window=round(len(w) / (hi - lo), 3), gap_ms_p5_p50_p95_max=[round(x, 2) for x in (q(gaps, .05), q(gaps, .5), q(gaps, .95), max(gaps))],
               dur_us_p50_p95_max=[round(x, 1) for x in (q(durs, .5), q(durs, .95), max(durs))], dur_us_mean=round(statistics.mean(durs), 1),
               repeat_share=round(1 - len(ups) / len(inc), 4), updates=len(ups),
               inc_mj_p5_p50_p95=[q(ups, .05), q(ups, .5), q(ups, .95)] if ups else None, neg_incs=sum(1 for d in inc if d < 0),
               reader_de_j=(w[-1][3] - w[0][3]) / 1000.0, reader_span_s=w[-1][col] - w[0][col])
    return out

def build_row(r, rid, mode, v, m, seed):
    w = (m or {}).get("window") or {}; ch = w.get("pmd_ch_j") or [None] * 16; W = w.get("window_s"); win = v["window_s"]
    dc = ch[4] + ch[7] if ch[4] is not None and ch[7] is not None else None
    k = win / W if W else None                     # the marks lag the counter reads by their detection time
    row = {**r, "id": rid, "victim": mode["victim"], "reader": mode.get("reader"), "seed": seed, "t0": v["tw0"], "t1": v["tw1"],
           "window_s": win, "win_window_s": W, "e0_mj": v["e0_mj"], "e1_mj": v["e1_mj"], "de_j": v["de_j"],
           "edge_call_us": v["edge_call_us"], "sm_mhz": [v["pre"]["sm_mhz"], v["post"]["sm_mhz"]],
           "temp_c": [v["pre"]["temp_c"], v["post"]["temp_c"]], "power_w": [v["pre"]["power_w"], v["post"]["power_w"]],
           "pmd16_j": ch[4], "slot_j": ch[7], "dc_j": dc, "dc_win_j": dc * k if dc and k else None, "pmd_ch_j": ch,
           "pmd_frames": w.get("pmd_frames"), "pmd_gap_max_s": w.get("pmd_gap_max_s"), "wire_max_ma": w.get("wire_max_ma"),
           "shelly_1hz_j": w.get("shelly_1hz_j"), "shelly_aenergy_j": w.get("shelly_aenergy_j"), "shelly_n": w.get("shelly_n"),
           "shelly_fail": w.get("shelly_fail"), "counter_w": v["de_j"] / win, "dc_w": dc / W if dc and W else None,
           "wall_w": w["shelly_1hz_j"] / W if w.get("shelly_1hz_j") and W else None, "gpu": v.get("gpu"), "t_end": time.time()}
    if row["dc_win_j"]: row["r_a"] = v["de_j"] / row["dc_win_j"]
    if v.get("power_integral_j") and v.get("power_span_s"):
        row.update(nvml_power_j=v["power_integral_j"] * win / v["power_span_s"], power_n=v["power_n"], power_dt_max_ms=v["power_dt_max_ms"])
    flags = []
    if not w: flags.append("no_meter_window:" + str((m or {}).get("error") or "no answer to the victim's mark"))
    if w and (w.get("pmd_gap_max_s") or 0) > max(0.5, 0.01 * win): flags.append("pmd_dropout")
    if w and (w.get("shelly_fail") or 0) > max(1, 0.01 * win): flags.append("shelly_dropout")
    if W and abs(W / win - 1) > 0.0005 + 0.1 / win: flags.append("clock")
    if abs(row["sm_mhz"][0] - row["sm_mhz"][1]) > 150: flags.append("sm_clock_moved")
    row["flags"] = flags
    return row

BAD = ("no_meter_window", "pmd_dropout", "foreign", "reader_partial")

def reads_of(r):
    """The reads a row's window holds besides the victim's two. For a self-reading victim it is taken from the whole
    log (_self.csv is the two edge reads and every read between, nothing else), so a row written before 2026-12-23,
    whose extra_reads was counted 0-2 short (one_run), is summarised with the right count too."""
    lg = r.get("reader_log") or {}
    if r.get("victim") == "self" and isinstance(lg.get("reads_total"), int) and lg["reads_total"] >= 2:
        return lg["reads_total"] - 2
    return r.get("extra_reads")

def usable(r):
    return not r.get("failed") and not r.get("skipped") and not r.get("dropped") and r.get("r_a") and \
        not any(f.startswith(BAD) for f in r.get("flags", []))

def summarize(rows, plan=None):
    """Markdown table per stage. Reference of a stage: the mean counter/DC ratio of its `none` runs (no second reader,
    victim reads at window ends only). DC = 16-pin + slot feed, both measured; nothing is fitted."""
    ms = lambda xs, nd=2: "-" if not xs else f"{statistics.mean(xs):.{nd}f} ({min(xs):.{nd}f}..{max(xs):.{nd}f})"
    out = ["# E1 reader controls: summary", "",
           "Made by `readers.py summary` from `runs.jsonl`. `dev` = counter energy / DC energy against the `none` runs of the same",
           "block (of the stage when a block has none), in %: mean (min..max) over runs. DC = PMD2X 16-pin + slot feed over the",
           "victim's window. `J/read` = energy missing from the victim's counter difference per read that others (or itself, between",
           "its two ends) really made in the window, against the stage's `none` mean; for a polling victim against `poll-none`.", ""]
    stats = {}
    for st in sorted({r["stage"] for r in rows}):
        rs = [r for r in rows if r["stage"] == st]; ok = [r for r in rs if usable(r)]
        base = [r["r_a"] for r in ok if r["mode"] == "none"]
        if not base:
            out += [f"## Stage {st}: no usable baseline run yet", ""]; continue
        R0 = statistics.mean(base); sd = statistics.stdev(base) if len(base) > 1 else None
        byblock = {}
        for r in ok:
            if r["mode"] == "none": byblock.setdefault(r["block"], []).append(r["r_a"])
        pbase = [r["r_a"] for r in ok if r["mode"] == "poll-none"]
        def ref(r, block=True):
            """What this run is compared with: the `none` runs of its own block (drift over the session cancels), else of
            the stage. For joules per read of a polling victim: the stage's poll-none, so its own polling is not
            booked to the second reader."""
            if not block and r["victim"] == "poll20" and r["mode"] != "poll-none" and pbase: return statistics.mean(pbase)
            return statistics.mean(byblock[r["block"]]) if block and r["block"] in byblock else R0
        load = rs[0]["load"]; what = next((s["what"] for s in (plan or {}).get("stages", []) if s["id"] == st), "")
        out += [f"## Stage {st} ({what or load}; load {load})", "",
                f"Baseline: counter / DC = {R0:.5f} (n={len(base)}, {min(base):.5f}..{max(base):.5f}); counter {ms([r['counter_w'] for r in ok if r['mode'] == 'none'], 1)} W, "
                f"DC {ms([r['dc_w'] for r in ok if r['mode'] == 'none'], 1)} W, slot {ms([r['slot_j'] / r['win_window_s'] for r in ok if r['mode'] == 'none'], 2)} W, "
                f"wall {ms([r['wall_w'] for r in ok if r['mode'] == 'none' and r.get('wall_w')], 1)} W.",
                "" if sd is None else f"Spread of the baseline runs: sd {100 * sd / R0:.3f}% of the ratio, {sd / R0 * statistics.mean(r['dc_win_j'] for r in ok if r['mode'] == 'none'):.1f} J "
                f"per window. A five-run mean nearer to the baseline than about {100 * 2 * sd / R0 * (1 / 5 + 1 / len(base)) ** 0.5:.3f}% (two standard errors) is not resolved.", "",
                "| mode | victim | n | dev, % | reads in window | achieved Hz | J/read | call, us p50/p95 | DC W | wall W | SM MHz | GetPowerUsage integral dev, % | reader's own dE / victim's |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        modes = list(dict.fromkeys(r["mode"] for r in rs))
        for mo in sorted(modes, key=lambda x: (x != "none", x)):
            sel = [r for r in ok if r["mode"] == mo]; allm = [r for r in rs if r["mode"] == mo]
            if not sel:
                why = next((r.get("skipped") or r.get("error") or ",".join(r.get("flags", [])) for r in allm), "")
                out.append(f"| {mo} | {allm[0].get('victim', '')} | 0 | not measured: {str(why)[:160]} | | | | | | | | | |"); continue
            dev = [100 * (r["r_a"] / ref(r) - 1) for r in sel]
            rd = [reads_of(r) for r in sel if reads_of(r) is not None]
            lg = [r["reader_log"] for r in sel if r.get("reader_log") and "hz_in_window" in r["reader_log"]]
            jr = [(ref(r, False) * r["dc_win_j"] - r["de_j"]) / reads_of(r) for r in sel if reads_of(r)]
            pw = [100 * (r["nvml_power_j"] / (ref(r) * r["dc_win_j"]) - 1) for r in sel if r.get("nvml_power_j")]
            own = [x["reader_de_j"] / x["reader_span_s"] / r["counter_w"] for r in sel for x in [r.get("reader_log") or {}] if x.get("reader_span_s")]
            stats[f"{st}/{mo}"] = {"n": len(sel), "dev_pct_mean": statistics.mean(dev), "dev_pct_min": min(dev), "dev_pct_max": max(dev),
                                   "reads_mean": statistics.mean(rd) if rd else None, "j_per_read_mean": statistics.mean(jr) if jr else None,
                                   "j_per_read_min": min(jr) if jr else None, "j_per_read_max": max(jr) if jr else None}
            out.append(f"| {mo} | {sel[0]['victim']} | {len(sel)} | {ms(dev, 2)} | {ms(rd, 0) if rd else '-'} | "
                       f"{ms([x['hz_in_window'] for x in lg], 2) if lg else '-'} | {ms(jr, 2) if jr else '-'} | "
                       f"{'-' if not lg else '%.0f / %.0f' % (statistics.mean(x['dur_us_p50_p95_max'][0] for x in lg), statistics.mean(x['dur_us_p50_p95_max'][1] for x in lg))} | "
                       f"{ms([r['dc_w'] for r in sel], 1)} | {ms([r['wall_w'] for r in sel if r.get('wall_w')], 1)} | "
                       f"{ms([float(x) for r in sel for x in r['sm_mhz']], 0)} | {ms(pw, 2) if pw else '-'} | {ms(own, 4) if own else '-'} |")
        left = [r for r in rs if not usable(r)]
        if left:
            out += ["", "Not in the table:"] + [f"- {r['key']}: " + str(r.get("skipped") or r.get("dropped") or r.get("error") or r.get("flags"))[:200] for r in left]
        out.append("")
    return "\n".join(out) + "\n", stats

# -------------------------------------------------------------------------------------------------------- the run

def probe_tools(a):
    """Which real tools can run here. Nothing is installed: run_readers.sh --setup-tools does that."""
    tools = {}; here = os.path.join(HERE, "tool_reader.py")
    def ask(py, script):
        try: return json.loads(subprocess.run([py, script, "probe"], capture_output=True, text=True, timeout=120).stdout.strip().splitlines()[-1])
        except Exception as e: return {"error": repr(e)[:200]}
    def smi_version(exe):
        """`nvidia-smi --version`, asked here (no window is open), so a tool row names what ran: the Windows build
        and the WSL build of nvidia-smi differ in version over the same kernel driver."""
        try:
            kv = dict(re.split(r"\s*:\s*", ln.strip(), maxsplit=1) for ln in subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout.splitlines() if ":" in ln)
            return f"nvidia-smi {kv.get('NVIDIA-SMI version')}, NVML {kv.get('NVML version')}, driver {kv.get('KMD version')}"
        except Exception as e: return f"nvidia-smi --version did not run: {e!r}"[:120]
    for t in ("smi-l1", "smi-q100"):
        tools[t] = {"kind": "win", "exe": "nvidia-smi", "python": a.win_python, "version": smi_version(core.smi_exe())}
    cands = [("wsl", os.path.expanduser(a.tools_python), here)]
    if os.path.exists(a.win_python):
        b = os.path.join(a.root, "bin"); os.makedirs(b, exist_ok=True)
        for f in CHILD_FILES: shutil.copy(os.path.join(HERE, f), os.path.join(b, f))
        cands.append(("win", a.win_python, wpath(os.path.join(b, "tool_reader.py"))))
    tools["smi-once"] = {"kind": "wsl", "exe": shutil.which("nvidia-smi") or "nvidia-smi", "python": sys.executable}
    tools["smi-once"]["version"] = smi_version(tools["smi-once"]["exe"])
    seen = {}
    for kind, py, script in cands:
        if os.path.exists(py): seen[kind] = ask(py, script)
    for t in ("codecarbon", "zeus"):
        for kind, py, _ in cands:
            if (seen.get(kind) or {}).get(t):
                tools[t] = {"kind": kind, "python": py, "version": seen[kind][t]}; break
        else:
            tools[t] = {"unavailable": f"{t} is not installed in {a.tools_python} or the Windows python (run_readers.sh --setup-tools); probe said: "
                        + "; ".join(f"{k}: {(v or {}).get(t + '_error') or (v or {}).get('error')}" for k, v in seen.items())[:300]}
    exe = shutil.which("dcgm-exporter") or shutil.which("dcgmi")
    if exe: tools["dcgm"] = {"kind": "wsl", "exe": exe, "python": sys.executable}
    else:      # the exact reason goes into the paper's "not measured" line: what this system answered, word for word
        def say(cmd):
            try: r = subprocess.run(cmd, capture_output=True, text=True, timeout=30); return (r.stdout + r.stderr).strip()[:160] or f"no output (rc={r.returncode})"
            except Exception as e: return repr(e)[:160]
        tools["dcgm"] = {"unavailable": "no dcgm-exporter or dcgmi on this PC: DCGM has no Windows build, and it is not installed in WSL. "
                         f"It cannot be installed by the task: `sudo -n true` says: {say(['sudo', '-n', 'true'])}; "
                         f"`apt-cache policy datacenter-gpu-manager` says: {say(['apt-cache', 'policy', 'datacenter-gpu-manager'])}"}
    return tools

def cmd_run(a):
    plan = json.load(open(a.plan)); root = os.path.abspath(a.root); a.root = root
    out = os.path.join(root, "smoke" if a.smoke else "run"); os.makedirs(out, exist_ok=True)
    core.LOGF = open(os.path.join(out, "run.log"), "a")
    for sg in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP): signal.signal(sg, core.on_signal)
    log(f"=== E1 reader controls {'smoke' if a.smoke else 'run'}: plan v{plan['version']} sha256 "
        f"{hashlib.sha256(open(a.plan, 'rb').read()).hexdigest()[:12]}" + (" (FAKE)" if a.fake else ""))
    trips = [os.path.join(root, "TRIP_WIRE")] + ([] if a.fake else [os.path.join(a.core_root, "TRIP_WIRE")])
    for tw in trips:
        if os.path.exists(tw):
            log("REFUSED: an earlier run stopped on a 12 V wire above the limit:", open(tw).read().strip(),
                "| a person looks at the cable and removes", tw); return 5
    T = timings(plan, a.smoke, a.fake_window if a.fake else None)
    runs = build_runs(plan, a.smoke, set(a.stage.split(",")) if a.stage else None)
    res_path = os.path.join(out, "runs.jsonl"); done, fails = set(), {}
    if os.path.exists(res_path):
        txt = open(res_path).read()
        if txt and not txt.endswith("\n"):
            with open(res_path, "a") as f: f.write("\n")
        for line in txt.splitlines():
            try: c = json.loads(line)
            except ValueError: continue                 # a torn line: its run is shot again
            if c.get("failed"): fails[c["key"]] = fails.get(c["key"], 0) + 1
            elif not c.get("dropped"): done.add(c["key"])
    log(f"plan: {len(runs)} runs, window {T['window']} s, about {plan_hours(runs, T):.1f} h; {len(done)} already measured")
    tp = os.path.join(root, "tools.json")
    if a.fake: tools = {t: {"kind": "win"} for t in ("smi-l1", "smi-q100", "smi-once", "codecarbon", "zeus")}; tools["dcgm"] = {"unavailable": "fake: not installed"}
    else:
        if not os.path.exists(tp): core.atomic_json(tp, probe_tools(a))
        tools = json.load(open(tp))
    for st in plan["stages"]:
        for mo in st["modes"]:
            t = (plan["modes"][mo].get("reader") or {}).get("tool")
            if t == "smi-once" and t not in tools: tools[t] = {"kind": "wsl", "exe": "nvidia-smi", "python": sys.executable}
            elif t and t not in tools: tools[t] = {"unavailable": f"{t} is not in tools.json (run_readers.sh --setup-tools)"}
    for k, v in tools.items(): log(f"tool {k}: " + (f"NOT AVAILABLE ({v['unavailable']})" if v.get("unavailable") else f"{v.get('kind')} {v.get('version') or ''}"))
    s = Session(a, plan, out, T); env = {"fake": True}
    if not a.fake:
        try: core.sweep.Clk(a.gpu).reset(); log("SM clocks reset (-rgc) at the start")
        except Exception as e: log(f"SM clock reset at the start FAILED: {e}")
        env = {"platform": "victim, second reader and load: native Windows python; this driver and CodeCarbon/Zeus/DCGM where tools.json says wsl: WSL2",
               "smi": subprocess.run([s.smi, "--query-gpu=name,driver_version,vbios_version,power.limit,power.default_limit,clocks.sm,clocks.max.sm,"
                                      "pcie.link.gen.current,pcie.link.width.current,fan.speed,temperature.gpu", "--format=csv"],
                                     capture_output=True, text=True).stdout.strip(),
               "repo_head": subprocess.run(["git", "-C", HERE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
               "win_python": subprocess.run([a.win_python, "-c", "import sys, pynvml, torch; print(sys.version.split()[0], getattr(pynvml, '__version__', '?'), torch.__version__)"],
                                            capture_output=True, text=True).stdout.strip()}
    s.base = s.gpu_apps()
    core.atomic_json(os.path.join(out, "plan.json"), {"plan": plan, "smoke": a.smoke, "timings": T, "runs": runs, "tools": tools, "env": env,
                                                      "gpu_apps_at_start": sorted(s.base), "t": time.time()})
    deadline = time.time() + a.deadline_min * 60; ext = None; rc = 0; stop_after = int(os.environ.get("E1_FAKE_STOP_AFTER", "0")); streak = deaths = 0
    need = T["window"] + T["warm"] + 60
    def record(r, row):
        row = {**r, **row}
        with open(res_path, "a") as f: f.write(json.dumps(row) + "\n")
        return row
    try:
        ext = start_ext(out, a, plan["safety"]); s.watch = Watch(s, ext, plan["safety"]); s.watch.start()
        blocks = list(dict.fromkeys((r["stage"], r["block"]) for r in runs))
        for st, b in blocks:
            todo = [r for r in runs if (r["stage"], r["block"]) == (st, b) and r["key"] not in done and fails.get(r["key"], 0) < 2]
            if not todo: continue
            if time.time() + need > deadline: break
            free = shutil.disk_usage(out).free / 2 ** 30
            if free < plan["safety"]["disk_free_gb"]: log(f"DISK: {free:.1f} GB free under {out}: stopping"); rc = 8; break
            log(f"block {st}{b}: {len(todo)} runs, load {todo[0]['load']}")
            while todo and time.time() + need <= deadline:
                why = s.why_pause()
                if why: s.pause_wait(why, deadline); continue
                try:
                    s.start_load(todo[0]["load"]); s.watch.sleep(T["warm"])
                    while todo and time.time() + need <= deadline:
                        why = s.why_pause()
                        if why: raise Paused(why)
                        r = todo[0]; s.watch.sleep(T["gap"])
                        def again(why_not):      # not measured: once more at the end of this block, at most twice in all
                            fails[r["key"]] = fails.get(r["key"], 0) + 1; todo.pop(0)
                            if fails[r["key"]] < 2: todo.append(r)
                            log(f"{r['key']}: {why_not}; " + ("shot again at the end of the block" if fails[r["key"]] < 2 else "second time: left out"))
                        try:
                            row = s.one_run(r, tools)
                        except (Abort, Paused, LoadDied, SystemExit): raise
                        except Exception as e:
                            s.watch.check(pause=False)
                            record(r, {"failed": True, "error": repr(e)[:400]}); again(f"FAILED ({e!r})"); streak += 1
                            if streak >= 3: raise GiveUp("three runs in a row failed: something is wrong with the setup, not with a run")
                            continue
                        if row.get("skipped"):
                            record(r, row); done.add(r["key"]); todo.pop(0); log(f"{r['key']}: skipped, {row['skipped']}"); continue
                        f = s.foreign()
                        if f:      # a game started while the window was open: the run is not counted
                            record(r, {**row, "dropped": f"foreign GPU process right after the window: {f}"}); raise Paused(f"foreign GPU process: {f}")
                        streak = 0; bad = [x for x in row["flags"] if x.startswith(BAD)]
                        if bad:    # no reference for this window: written for the record, shot again
                            record(r, {**row, "dropped": "no usable reference: " + ", ".join(bad)}); again(f"dropped ({bad})")
                        else:
                            row = record(r, row); done.add(r["key"]); todo.pop(0)
                        log(f"{r['key']} ({row['id']}): counter {row['counter_w']:.1f} W, DC {row['dc_w'] and round(row['dc_w'], 1)} W, counter/DC {row.get('r_a') and round(row['r_a'], 4)}, "
                            f"reads {row.get('extra_reads')}, {row['temp_c'][1]} C, {row['sm_mhz'][1]} MHz {row['flags']}")
                        if row["temp_c"][1] >= plan["safety"]["gpu_temp_c"]:
                            raise Abort("thermal", f"GPU at {row['temp_c'][1]} C at the end of a window (limit {plan['safety']['gpu_temp_c']} C)")
                        if stop_after and len(done) >= stop_after: raise SystemExit(143)
                except Paused as e:
                    s.pause_wait(str(e), deadline)
                except LoadDied as e:      # nothing is written for the open run; the load is started again
                    deaths += 1; log(f"LOAD DIED ({deaths}): {e}")
                    if deaths >= 3: raise GiveUp("the load ended by itself three times")
                finally:
                    s.stop_reader(2); s.stop_load()
            s.watch.sleep(T["cool"], pause=False)
        left = [r["key"] for r in runs if r["key"] not in done]
        if rc == 0 and left:
            gone = [x for x in left if fails.get(x, 0) >= 2]
            if len(gone) == len(left): log(f"finished; {len(left)} runs failed twice and are left out: {gone}")
            else: log(f"stopped with {len(left)} runs left: the same command goes on"); rc = 75
        elif rc == 0: log(f"COMPLETE: {len(done)} runs")
        if rc == 0:      # "done" must mean there is something to analyse: every stage needs its own baseline
            rows = [json.loads(x) for x in open(res_path).read().splitlines() if x.strip()] if os.path.exists(res_path) else []
            empty = [st for st in dict.fromkeys(r["stage"] for r in runs) if not any(usable(x) and x["stage"] == st and x["mode"] == "none" for x in rows)]
            if empty: log(f"NOT DONE: no usable baseline run in stage {', '.join(empty)}"); rc = 4
    except GiveUp as e:
        rc = 4; log(f"GIVING UP: {e}; the load is stopped. Read raw/*.out of the last runs")
    except Abort as e:
        rc = core.RC.get(e.kind, 6); log(f"RUN ENDED BY SAFETY ({e.kind}): {e}")
        if e.kind == "wire":
            for tw in trips:
                if os.path.isdir(os.path.dirname(tw)):
                    with open(tw, "w") as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} reader controls: {e}\n")
    except SystemExit as e:
        log(f"stopped ({e.code}); finished runs are kept"); rc = 75
    finally:
        s.stop_reader(2); s.stop_load(now=bool(s.watch and s.watch.reason))
        if s.watch: s.watch.done.set()
        if ext: ext.stop()
        if not a.fake:
            try: core.sweep.Clk(a.gpu).reset(); log("SM clocks reset (-rgc) at the end")
            except Exception as e: log(f"SM clock reset at the end FAILED: {e}")
        try:
            rows = [json.loads(x) for x in open(res_path).read().splitlines() if x.strip()]
            md, _ = summarize(rows, plan)
            with open(os.path.join(out, "summary.md"), "w") as f: f.write(md)
        except Exception as e:
            log("summary.md not written:", repr(e))
    return rc

def main():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "run", "tools", "summary"):
        x = sub.add_parser(name)
        x.add_argument("--plan", default=os.path.join(HERE, "plan.json")); x.add_argument("--root", default=os.path.expanduser("~/e1readers"))
        x.add_argument("--smoke", action="store_true"); x.add_argument("--fake", action="store_true"); x.add_argument("--stage", default="")
        x.add_argument("--deadline-min", type=float, default=500); x.add_argument("--gpu", type=int, default=0)
        x.add_argument("--win-python", default="/mnt/c/e1/venv/Scripts/python.exe"); x.add_argument("--tools-python", default="~/e1-readers-venv/bin/python")
        x.add_argument("--pmd-port", default="COM3"); x.add_argument("--shelly-json", default=r"C:\e1\shelly\find.json")
        x.add_argument("--core-root", default="/mnt/c/e1/core"); x.add_argument("--pause-file", default="")
        x.add_argument("--fake-window", type=float, default=2.0); x.add_argument("--runs", default=""); x.add_argument("--md", default="")
    a = p.parse_args(); plan = json.load(open(a.plan))
    if a.cmd == "plan":
        runs = build_runs(plan, a.smoke, set(a.stage.split(",")) if a.stage else None); T = timings(plan, a.smoke)
        for st, b in dict.fromkeys((r["stage"], r["block"]) for r in runs):
            print(f"{st}{b} |", " ".join(r["key"].split("/")[-1] for r in runs if (r["stage"], r["block"]) == (st, b)))
        for st in plan["stages"]:
            n = [r for r in runs if r["stage"] == st["id"]]
            if n: print(f"stage {st['id']}: {len(n)} runs, {plan_hours(n, T):.2f} h ({st['what']})")
        print(f"{len(runs)} runs, window {T['window']} s, about {plan_hours(runs, T):.1f} h"); return 0
    if a.cmd == "tools":
        a.root = os.path.abspath(a.root); os.makedirs(a.root, exist_ok=True); t = probe_tools(a)
        core.atomic_json(os.path.join(a.root, "tools.json"), t); print(json.dumps(t, indent=1)); return 0
    if a.cmd == "summary":
        rows = [json.loads(x) for x in open(a.runs).read().splitlines() if x.strip()]
        md, stats = summarize(rows, plan)
        if a.md:
            with open(a.md, "w") as f: f.write(md)
        print(md); return 0
    return cmd_run(a)

if __name__ == "__main__":
    sys.exit(main())
