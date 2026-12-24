"""Reader controls: the DC energy of each window again, from the PMD2X frames, without meters.py and without the marks.

usage: pmd_recheck.py --pmd-dir DIR --runs runs.jsonl [--show ID ...]

meters.py answered each window with the energy between its two marks, and readers.py scaled that to the victim's
window (`dc_win_j`). This script takes the victim's own wall-clock stamps `t0`, `t1` (the same Windows clock that
stamps the frames) and integrates channel 4 (16-pin) + channel 7 (slot feed) of `pmd_*.csv` between them: frames
sorted by time, trapezoid, the two edges interpolated. It prints, last, the largest difference from `dc_win_j`, every
run that differs by more than 0.05% and the runs named with --show. Reads files only; no NVML, no GPU work.

A window in which the wall clock stepped (flag `clock`) cannot be cut by wall-clock stamps: it is listed, not judged.
CSV columns: unix_s, rt_ms, then mV, mA, mW for each of the 16 channels."""
import argparse, bisect, glob, json, os, sys

def frames(pmd_dir):
    rows = []
    for path in sorted(glob.glob(os.path.join(pmd_dir, "pmd_*.csv"))):
        with open(path, errors="replace") as f:
            next(f, None)
            for ln in f:
                x = ln.split(",")
                if len(x) < 2 + 48: continue
                try: rows.append((float(x[0]), (int(x[2 + 3 * 4 + 2]) + int(x[2 + 3 * 7 + 2])) / 1000.0))   # W: ch4 + ch7
                except ValueError: continue
    rows.sort()
    return rows

def energy(rows, ts, a, b):
    """Joules between a and b: trapezoid over the frames inside, linear interpolation at the two edges."""
    i, j = bisect.bisect_left(ts, a), bisect.bisect_right(ts, b)
    if i == 0 or j >= len(rows) or j - i < 2: return None, 0
    def at(x, k):                                   # between frame k-1 and frame k
        (t0, p0), (t1, p1) = rows[k - 1], rows[k]
        return p0 if t1 == t0 else p0 + (p1 - p0) * (x - t0) / (t1 - t0)
    pts = [(a, at(a, i))] + rows[i:j] + [(b, at(b, j))]
    return sum((y[0] - x[0]) * (x[1] + y[1]) / 2 for x, y in zip(pts, pts[1:])), j - i

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pmd-dir", required=True); p.add_argument("--runs", required=True); p.add_argument("--show", nargs="*", default=[])
    a = p.parse_args()
    rows = frames(a.pmd_dir)
    if not rows: print(f"no PMD2X frames in {a.pmd_dir}"); return 2
    ts = [r[0] for r in rows]
    runs = [json.loads(x) for x in open(a.runs) if x.strip()]
    out, skipped = [], []
    for r in runs:
        if not r.get("dc_win_j"): continue
        if any(f.startswith("clock") for f in r.get("flags", [])): skipped.append(r["key"]); continue
        e, n = energy(rows, ts, r["t0"], r["t1"])
        if e is None: skipped.append(r["key"] + " (no frames around its window)"); continue
        e *= r["window_s"] / (r["t1"] - r["t0"])    # the wall stamps and perf_counter differ by microseconds; same window
        out.append((r["key"], r["id"], n, e, r["dc_win_j"], 100 * (e / r["dc_win_j"] - 1)))
    if not out: print("no run could be integrated"); return 2
    worst = max(out, key=lambda x: abs(x[5]))
    print(f"frames {len(rows)}; runs integrated {len(out)}; not judged: {skipped or 'none'}")
    print("| run | id | frames | from the frames, J | dc_win_j of the row, J | difference, % |"); print("|---|---|---|---|---|---|")
    for x in out:
        if x[1] in a.show or x[0] in a.show or abs(x[5]) > 0.05: print(f"| {x[0]} | {x[1]} | {x[2]} | {x[3]:.2f} | {x[4]:.2f} | {x[5]:+.4f} |")
    d = sorted(abs(x[5]) for x in out)
    print(f"difference from dc_win_j over {len(out)} runs: median {d[len(d) // 2]:.4f}%, largest {worst[5]:+.4f}% ({worst[0]}); "
          f"runs above 0.05%: {sum(1 for x in d if x > 0.05)}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
