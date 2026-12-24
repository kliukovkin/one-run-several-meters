#!/usr/bin/env bash
# No GPU load, read-only: starts meters.py under the Windows python through core.py's own Ext class, takes two marks
# 20 s apart and prints what the window holds (idle box). Proves COM3, Shelly, the mark files through /mnt/c and the
# two clocks before a GPU run depends on them.
set -uo pipefail
cd "$(dirname "$0")"
mkdir -p /mnt/c/e1/core/smoke
PYTHONIOENCODING=utf-8 WSLENV=${WSLENV:+$WSLENV:}PYTHONIOENCODING python3 - <<'PY'
import json, sys, time, types
sys.path.insert(0, "."); import core
a = types.SimpleNamespace(fake=False, root="/mnt/c/e1/core", win_python="/mnt/c/e1/venv/Scripts/python.exe",
                          pmd_port="COM3", shelly_json=r"C:\e1\shelly\find.json")
out = "/mnt/c/e1/core/smoke"
try:
    ext = core.Ext(out, a, {"wire_ma": 9500, "pmd_gap_s": 5})
except Exception as e:
    print("EXT FAILED:", e); print(open(out + "/meters.out").read()[-2000:]); print(open(out + "/meters.log").read()[-1500:]); sys.exit(1)
clk = lambda: (time.time(), time.monotonic(), core.mono_raw())
t0, a0, r0 = clk(); i0, m0 = ext.mark(); time.sleep(20); t1, a1, r1 = clk(); i1, m1 = ext.mark(since=i0)
print("mark 0:", json.dumps(m0)); print("mark 1:", json.dumps(m1))
w = m1.get("window") or {}
if w:
    W = w["window_s"]; ch = w["pmd_ch_j"]
    print(f"window: Windows clock {W:.3f} s; WSL wall {t1 - t0:.3f} s ({W / (t1 - t0) - 1:+.5f}), monotonic {a1 - a0:.3f} s ({W / (a1 - a0) - 1:+.5f}), "
          f"monotonic raw {r1 - r0:.3f} s ({W / (r1 - r0) - 1:+.5f}); mark round trips {m0.get('rt_ms')} / {m1.get('rt_ms')} ms")
    print(f"Windows minus WSL wall clock at the two marks: {m0['t'] - t0:+.3f} s, {m1['t'] - t1:+.3f} s")
    print(f"PMD2X: {w['pmd_frames']} frames ({w['pmd_frames'] / W:.1f}/s), max gap {w['pmd_gap_max_s']} s, bad reads {w['pmd_bad']}, max wire {w['wire_max_ma']} mA")
    print("mean W per channel:", [None if x is None else round(x / W, 2) for x in ch])
    print(f"Shelly: {w['shelly_n']} samples, {w['shelly_fail']} failed, 1 Hz integral {w.get('shelly_1hz_j') and round(w['shelly_1hz_j'] / W, 1)} W, aenergy step {w.get('shelly_aenergy_j')} J")
print("heartbeat:", ext.hb(), "trip:", repr(ext.trip())); ext.stop()
print(open(out + "/meters.log").read()[-600:]); print("meters.out:", open(out + "/meters.out").read()[-800:])
sys.exit(0 if w and w.get("pmd_frames", 0) > 50 else 1)
PY
