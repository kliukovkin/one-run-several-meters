"""Reader controls, a real tool as the second reader, at its defaults.

usage: tool_reader.py TOOL --out JSON --ready FILE --stop FILE [--exe PATH] [--max-s S] [--fake DIR]
       tool_reader.py probe            print which tools this python can run, as JSON (versions; nothing is installed)

  smi-l1      `nvidia-smi -l 1`: the table every second, the most common loop
  smi-q100    `nvidia-smi --query-gpu=timestamp,power.draw,utilization.gpu,temperature.gpu --format=csv -lms 100`:
              the 10 Hz power log many papers use
  smi-once    a new `nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits` process every
              second: the queue runner's own status query (it makes one about every 10 minutes), 60 times as often
  codecarbon  OfflineEmissionsTracker(country_iso_code="USA") with every other setting at its default (the energy
              counter every 15 s, NVML utilisation every second). The online tracker differs only in looking up the
              location of the machine's address on the internet, which we do not send
  zeus        ZeusMonitor: windows of 10 s back to back (begin_window / end_window with sync_execution=False, so no
              torch and no CUDA context of its own), its only reads of the card
  dcgm        the DCGM host engine watching power and total energy every 30 s, the dcgm-exporter default
              (`dcgm-exporter` when --exe names it, else `dcgmi dmon -e 155,156 -d 30000`: the same read path
              without the HTTP endpoint)

The tool runs from the ready file to the stop file. JSON: tool, version, what it reported (energy by its own
account), how it ended. A tool that cannot start, or that ran without reading the card (CodeCarbon with no GPU
energy, Zeus with zero joules, an nvidia-smi loop with no output), writes {"failed": reason} and exits 3: the run is
then recorded as not done for that reason, never as "no effect".
--fake: no tool; a stand-in that reads the simulated counter as the tool would (codecarbon every 15 s, zeus at its
window ends, dcgm every 30 s, nvidia-smi never)."""
import argparse, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nv

TOOLS = ("smi-l1", "smi-q100", "smi-once", "codecarbon", "zeus", "dcgm")
ONCE = ["--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"]     # runner.py gpu_sample, word for word
SMI_ARGS = {"smi-l1": ["-l", "1"],
            "smi-q100": ["--query-gpu=timestamp,power.draw,utilization.gpu,temperature.gpu", "--format=csv", "-lms", "100"]}

def version(mod):
    try:
        from importlib.metadata import version as v
        return v(mod)
    except Exception:
        return None

def probe():
    out = {"python": sys.executable, "platform": sys.platform}
    for mod, imp in (("codecarbon", "codecarbon"), ("zeus", "zeus.monitor"), ("nvidia-ml-py", "pynvml")):
        try: __import__(imp); out[mod] = version(mod) or "present"
        except Exception as e: out[mod] = None; out[mod + "_error"] = repr(e)[:200]
    if out.get("zeus"):          # importing is not enough: one real window, as the runs will open it
        try:
            from zeus.monitor import ZeusMonitor
            m = ZeusMonitor(gpu_indices=[0]); m.begin_window("probe", sync_execution=False); time.sleep(0.3)
            r = m.end_window("probe", sync_execution=False); out["zeus_window_j"] = r.total_energy
        except Exception as e: out["zeus"] = None; out["zeus_error"] = "a window does not open: " + repr(e)[:200]
    print(json.dumps(out)); return 0

def until_stop(a, step=None, every=None):
    """Sleep until the stop file or --max-s; call step() every `every` seconds."""
    t0 = time.time(); nxt = t0 + (every or 0)
    while not os.path.exists(a.stop) and time.time() - t0 < a.max_s:
        if step and time.time() >= nxt: step(); nxt += every
        time.sleep(0.1)

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "probe": return probe()
    p = argparse.ArgumentParser()
    p.add_argument("tool", choices=TOOLS); p.add_argument("--out", required=True); p.add_argument("--ready", required=True)
    p.add_argument("--stop", required=True); p.add_argument("--exe", default=None); p.add_argument("--max-s", type=float, default=180.0)
    p.add_argument("--fake", default=None)
    a = p.parse_args(); res = {"tool": a.tool, "pid": os.getpid(), "python": sys.executable}
    try:
        if a.fake:
            g = nv.open_gpu(a.fake); n = [0]
            def rd(): g.energy_mj(); n[0] += 1
            every = {"codecarbon": 15.0, "zeus": 10.0, "dcgm": 30.0}.get(a.tool)
            if os.environ.get("E1_FAKE_TOOL_BLIND") == a.tool: raise RuntimeError("fake: the tool ran but reported no GPU energy")
            if every: rd()
            nv.put(a.ready, str(os.getpid())); until_stop(a, rd if every else None, every)
            if every: rd()
            res.update(version="fake", counter_reads=n[0])
        elif a.tool == "smi-once":
            calls = []; cmd = [a.exe or "nvidia-smi"] + ONCE
            def once():
                t = time.perf_counter(); r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                calls.append((time.time(), round((time.perf_counter() - t) * 1000, 1), r.returncode))
            once(); nv.put(a.ready, str(os.getpid())); until_stop(a, once, 1.0)
            res.update(cmd=cmd, calls=len(calls), call_ms_p50=sorted(c[1] for c in calls)[len(calls) // 2], call_times=[round(c[0], 3) for c in calls])
            if any(c[2] for c in calls): raise RuntimeError(f"{sum(1 for c in calls if c[2])} of {len(calls)} nvidia-smi calls failed")
        elif a.tool in SMI_ARGS or a.tool == "dcgm":
            if a.tool == "dcgm":
                exe = a.exe or "dcgmi"
                cmd = [exe] if "exporter" in os.path.basename(exe) else [exe, "dmon", "-e", "155,156", "-d", "30000"]
            else:
                cmd = [a.exe or "nvidia-smi"] + SMI_ARGS[a.tool]
            log = open(a.out + ".log", "w"); t0 = time.time()
            ch = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
            time.sleep(3.0 if a.tool == "dcgm" else 1.0)
            if ch.poll() is not None: raise RuntimeError(f"{' '.join(cmd)} exited at once (rc={ch.returncode}): {open(a.out + '.log').read()[-300:]}")
            nv.put(a.ready, str(os.getpid())); until_stop(a)
            died = ch.poll()
            if died is None:
                ch.terminate()
                try: ch.wait(5)
                except Exception: ch.kill()
            log.close(); lines = open(a.out + ".log", errors="replace").read().splitlines()
            res.update(cmd=cmd, ran_s=round(time.time() - t0, 1), output_lines=len(lines), last_lines=lines[-3:],
                       exited_by_itself=died)
            if died is not None: raise RuntimeError(f"{cmd[0]} ended by itself (rc={died}) before the stop")
            floor = {"smi-l1": 1.0, "smi-q100": 5.0}.get(a.tool, 0) * (time.time() - t0)      # lines a second it must have printed
            if len(lines) < floor: raise RuntimeError(f"{cmd[0]} printed {len(lines)} lines in {time.time() - t0:.0f} s: it was not looping")
        elif a.tool == "codecarbon":
            from codecarbon import OfflineEmissionsTracker
            tr = OfflineEmissionsTracker(country_iso_code="USA", save_to_file=False, log_level="error")
            tr.start(); nv.put(a.ready, str(os.getpid())); until_stop(a); tr.stop()
            d = getattr(tr, "final_emissions_data", None)
            res.update(version=version("codecarbon"), measure_power_secs=getattr(tr, "_measure_power_secs", None),
                       gpu_energy_kwh=getattr(d, "gpu_energy", None), duration_s=getattr(d, "duration", None),
                       gpu_power_w=getattr(d, "gpu_power", None))
            if not (res["gpu_energy_kwh"] or 0) > 0: raise RuntimeError("CodeCarbon ran but reported no GPU energy: it did not read the card")
        else:
            from zeus.monitor import ZeusMonitor
            m = ZeusMonitor(gpu_indices=[0]); wins = []; k = [0]
            m.begin_window("w0", sync_execution=False); nv.put(a.ready, str(os.getpid()))
            def roll():
                r = m.end_window(f"w{k[0]}", sync_execution=False); wins.append((r.time, r.total_energy)); k[0] += 1
                m.begin_window(f"w{k[0]}", sync_execution=False)
            until_stop(a, roll, 10.0)
            r = m.end_window(f"w{k[0]}", sync_execution=False); wins.append((r.time, r.total_energy))
            res.update(version=version("zeus"), windows=wins, energy_j=sum(w[1] for w in wins), time_s=sum(w[0] for w in wins))
            if not res["energy_j"] > 0: raise RuntimeError("Zeus ran but reported zero energy: it did not read the card")
        rc = 0
    except Exception as e:
        res["failed"] = repr(e)[:400]; rc = 3
    nv.put(a.out, json.dumps(res)); return rc

if __name__ == "__main__":
    sys.exit(main())
