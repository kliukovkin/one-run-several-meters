#!/usr/bin/env python3
"""E1 core grid: the pre-registered verdicts of protocol v1 (sections 1 and 6) on results/night*/cells.jsonl.

Standard library only.  `python3 analyze.py` prints the tables as markdown (the part of REPORT.md below its marker
line); `--json FILE` also writes every number.  Rules, in the protocol's words, are quoted next to the code that
applies them.  Nothing is fitted or dropped that the protocol or roadmap-updates.md section 15 does not name; where
a rule can be read two ways both readings are computed and labelled.
"""
import argparse, glob, gzip, json, math, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
T90 = {1: 6.3138, 2: 2.9200, 3: 2.3534, 4: 2.1318, 5: 2.0150,   # two-sided 90% t quantile by df
       6: 1.9432, 7: 1.8946, 8: 1.8595, 9: 1.8331, 10: 1.8125}
BASE_REASONS = 0x1 | 0x400       # "GPU idle" and "Reliability": not a throttle or a cap (core.py, section 15 item 10)
REASON_BITS = {0x2: "applications clock setting", 0x4: "software power cap", 0x8: "hardware slowdown",
               0x10: "sync boost", 0x20: "software thermal slowdown", 0x40: "hardware thermal slowdown",
               0x80: "power-brake slowdown", 0x100: "display clock setting"}
L105, L1075 = math.log(1.05), math.log(1.075)
WIRE_MA = 9500


# ---------------------------------------------------------------- data

def load(root, only_nights=None):
    """{night: [row, ...]} from root/night<N>/cells.jsonl, rows in file order; a key measured twice keeps the last.
    A row the driver wrote for a cell that failed or was skipped holds no window: it is left out, so the cell shows
    as missing from its night until a later start measures it."""
    out = {}
    for path in sorted(glob.glob(os.path.join(root, "night*", "cells.jsonl"))):
        n = int(os.path.basename(os.path.dirname(path)).replace("night", ""))
        if only_nights is not None and n not in only_nights: continue
        rows = {}
        for line in open(path):
            if line.strip():
                r = json.loads(line)
                if r.get("failed") or r.get("skipped"): continue
                rows[r["key"]] = r
        out[n] = list(rows.values())
    return out


def load_plans(root):
    """{night: {"only": [named keys], "keys": [every key of its plan]}} for the nights that hold only named cells
    (`core.py run --night N --only KEY`: their plan.json says so).  A night without the mark is a whole replicate."""
    out = {}
    for path in sorted(glob.glob(os.path.join(root, "night*", "plan.json"))):
        p = json.load(open(path))
        if p.get("only"):
            n = int(os.path.basename(os.path.dirname(path)).replace("night", ""))
            out[n] = {"only": sorted(p["only"]), "keys": [c["key"] for b in p["plan"] for c in b["cells"]]}
    return out


def exclusions(r):
    """Protocol section 6 applied to one row: ([reasons that remove the whole cell], [reasons that remove only the
    wall stream], [notes]).  The throttle rule is recomputed from the raw `event_reasons_or`: replicate 1 was written
    by a driver that still counted the always-on bit 0x400, so its recorded flag is on every row."""
    allr, wall, notes = [], [], []
    flags = set(r.get("flags") or [])
    win = r.get("win_window_s") or r.get("window_s") or 0
    cr = r.get("clock_ratio")
    if "clock" in flags or (cr is not None and abs(cr) > 0.0005):
        allr.append(f"clock: rate off by {cr:+.4%} (limit 0.05%)")
    ev = (r.get("event_reasons_or") or 0) & ~BASE_REASONS
    if ev:
        names = [v for k, v in REASON_BITS.items() if ev & k] or [hex(ev)]
        allr.append(f"throttle or cap: NVML clock-event bits {hex(ev)} ({', '.join(names)}), "
                    f"in {100 * (r.get('powercap_frac') or 0):.1f}% of the 1 Hz samples")
    elif "throttle_or_cap" in flags:
        notes.append("recorded flag throttle_or_cap is stale (only the always-on bit 0x400): not an exclusion")
    if "pmd_dropout" in flags or (r.get("pmd_gap_max_s") or 0) > max(0.5, 0.01 * win):
        allr.append(f"PMD2X dropout: gap {r.get('pmd_gap_max_s')} s")
    if (r.get("wire_max_ma") or 0) > WIRE_MA:
        allr.append(f"wire current {r.get('wire_max_ma')} mA above {WIRE_MA}")
    for f, why in (("no_meter_window", "no meter window"), ("request_errors", "request errors"),
                   ("arrivals_dropped", "open-loop arrivals dropped"), ("kv_short", "KV cache too small for the cell")):
        if f in flags: allr.append(f"{why} (driver flag {f}; not in the protocol's list, the cell is not its regime)")
    if "shelly_dropout" in flags:
        wall.append(f"wall meter dropout: {r.get('shelly_fail')} of {(r.get('shelly_n') or 0) + (r.get('shelly_fail') or 0)}"
                    f" 1 Hz reads missed (limit 1%)")
    return allr, wall, notes


def regime(r):
    """Q1b: "a regime = one model x concurrency cell".  The reference repeats belong to the reference cell's regime."""
    if r["kind"] == "closed": return f"{r['model']}/c{r['conc']}"
    if r["kind"] == "open": return r["key"]
    return None


def cell_id(r, ref_key):
    return ref_key if r.get("sentinel") else r["key"]


def prep(nights, ref_key):
    """Flat list of windows with the derived quantities; excluded cells keep their row and carry `excl`."""
    out = []
    for n, rows in sorted(nights.items()):
        for i, r in enumerate(rows):
            allr, wallr, notes = exclusions(r)
            win = r.get("win_window_s") or r.get("window_s")
            dc = r.get("gpu_dc_j") or ((r.get("pmd16_j") or 0) + (r.get("slot_j") or 0)) or None
            w = {"night": n, "pos": i, "key": r["key"], "kind": r["kind"], "model": r.get("model"), "conc": r.get("conc"),
                 "output": r.get("output"), "sentinel": bool(r.get("sentinel")), "excl": allr, "wall_excl": wallr,
                 "notes": notes, "regime": regime(r), "win": win, "tokens": r.get("tokens") or 0,
                 "tok_per_s": r.get("tok_per_s"), "r_a": r.get("r_a"),
                 "r_a16": r["energy_j"] / r["pmd16_j"] if r.get("pmd16_j") else None,
                 "p_cnt": r["energy_j"] / win if win and r.get("energy_j") is not None else None,
                 "p_dc": dc / win if dc and win else None,
                 "p_16": r["pmd16_j"] / win if r.get("pmd16_j") and win else None,
                 "p_wall_1hz": r["shelly_1hz_j"] / win if r.get("shelly_1hz_j") and win else None,
                 "p_wall_cnt": r["shelly_aenergy_j"] / win if r.get("shelly_aenergy_j") and win else None,
                 "j_cnt": r.get("j_per_tok"), "j_dc": r.get("dc_j_per_tok"), "temp": r.get("temp_max_c"),
                 "ev": r.get("event_reasons_or"), "cap_frac": r.get("powercap_frac"),
                 "mark_rt_ms": r.get("mark_rt_ms"), "pmd_fps": r["pmd_frames"] / win if r.get("pmd_frames") and win else None,
                 "tw0": r.get("tw0"), "tw1": r.get("tw1"), "cr": r.get("clock_ratio"), "gap": r.get("pmd_gap_max_s"),
                 "wire": r.get("wire_max_ma"), "errors": r.get("errors"), "shelly_fail": r.get("shelly_fail")}
            # Wall power, three readings.  "dev12" is section 15 item 12, written before the replicates: the 1 Hz
            # integral, and for a cell flagged shelly_dropout the plug's own counter at the window ends.
            w["p_wall_dev12"] = w["p_wall_cnt"] if wallr else w["p_wall_1hz"]
            w["p_wall_strict"] = None if wallr else w["p_wall_1hz"]
            w["j_wall"] = w["p_wall_dev12"] * win / w["tokens"] if w["tokens"] and w["p_wall_dev12"] else None
            out.append(w)
    return out


# ---------------------------------------------------------------- statistics

def mean_sd(xs):
    xs = [x for x in xs if x is not None]
    if not xs: return None, None, 0
    return statistics.fmean(xs), (statistics.stdev(xs) if len(xs) > 1 else None), len(xs)


def t_interval(ds):
    """90% t-interval of the mean of ds (df = n - 1); None bounds with fewer than two values."""
    m, sd, n = mean_sd(ds)
    if n < 2: return {"n": n, "mean": m, "sd": None, "lo": None, "hi": None}
    h = T90[n - 1] * sd / math.sqrt(n)
    return {"n": n, "mean": m, "sd": sd, "lo": m - h, "hi": m + h}


def ols(xs, ys):
    """y = a + b x by least squares: (a, b, residual sd, n)."""
    n = len(xs)
    if n < 2: return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0: return None
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    res = [y - a - b * x for x, y in zip(xs, ys)]
    return {"a": a, "b": b, "resid_sd": math.sqrt(sum(e * e for e in res) / (n - 2)) if n > 2 else 0.0, "n": n,
            "x_min": min(xs), "x_max": max(xs)}


# ---------------------------------------------------------------- Q1a

def by_cell(ws, field, ref_key, sentinels=False):
    """{cell: {night: value}} over cells that are not excluded; the reference repeats are left out unless asked
    (then they are averaged with the grid's reference cell, geometric mean)."""
    acc = {}
    for w in ws:
        if w["excl"] or w.get(field) is None or w["kind"] not in ("closed", "open"): continue
        if w["sentinel"] and not sentinels: continue
        acc.setdefault(cell_id(w, ref_key), {}).setdefault(w["night"], []).append(w[field])
    return {c: {n: math.exp(statistics.fmean(map(math.log, v))) for n, v in d.items()} for c, d in acc.items()}


def q1a(ws, ref_key, contrast, field="r_a", ref_mode="grid", partial=None):
    """Section 1: "Constant": every core cell's 90% t-interval of log(R_cell / R_ref) lies within +-log(1.05).
    "Varies": the pre-specified contrast has a 90% CI for the log ratio entirely outside +-log(1.075).
    The log ratio is taken inside a replicate (the protocol's "SD of its log-ratio difference", df = 2).
    `partial` (load_plans): nights that hold only named cells.  Such a night is a replicate of its own cells only:
    the other cells are not short of it.  It does not hold the grid's reference cell, so its cells are paired with
    its reference repeat (sentinel); a whole replicate never gets that stand-in.  A named cell follows the rule
    fixed before its extra nights (REPORT.md "Open" item 1, 2026-12-23): tested on its usable windows if at least
    three exist, else not tested; and not while a night planned for it has no window of it yet (`pending`)."""
    partial = partial or {}
    cells = by_cell(ws, field, ref_key)
    if ref_mode == "grid":
        ref = dict(cells.get(ref_key, {})); ref_src = {n: "grid cell" for n in ref}
        held = {w["night"] for w in ws if w["key"] == ref_key}       # measured there, usable or not
        rep = by_cell([w for w in ws if w["sentinel"] and w["night"] in partial and w["night"] not in held],
                      field, ref_key, sentinels=True)
        for n, v in rep.get(ref_key, {}).items(): ref[n] = v; ref_src[n] = "reference repeat"
    else:
        ref = by_cell(ws, field, ref_key, sentinels=True).get(ref_key, {}); ref_src = {n: "mean of the reference measurements" for n in ref}
    all_keys = sorted({cell_id(w, ref_key) for w in ws if w["kind"] in ("closed", "open")})
    nights = sorted({w["night"] for w in ws})
    named = {k for p in partial.values() for k in p["only"]}
    rows, ok, short = [], True, []
    for c in all_keys:
        if c == ref_key: continue
        vals = cells.get(c, {})
        ds = [math.log(vals[n] / ref[n]) for n in nights if n in vals and n in ref]
        ti = t_interval(ds)
        ti["cell"] = c; ti["r"] = {n: vals.get(n) for n in nights}
        ti["planned"] = [n for n in nights if n not in partial or c in partial[n]["keys"]]
        if c in named:
            have = {w["night"] for w in ws if w["key"] == c}
            ti["pending"] = [n for n in ti["planned"] if n not in have]    # planned, no window yet: no reading at all
            if ti["n"] < 3 or ti["pending"]: ti["lo"] = ti["hi"] = None    # the fixed rule: no test on fewer than three
        ti["within"] = None if ti["lo"] is None else (ti["lo"] > -L105 and ti["hi"] < L105)
        if ti["n"] < len(ti["planned"]): short.append(c)
        if ti["within"] is not True: ok = False
        rows.append(ti)
    a, b = cells.get(contrast[0], {}), cells.get(contrast[1], {})
    cds = [math.log(a[n] / b[n]) for n in nights if n in a and n in b]
    ct = t_interval(cds)
    ct["outside"] = None if ct["lo"] is None else (ct["lo"] > L1075 or ct["hi"] < -L1075)
    means = [math.exp(statistics.fmean(map(math.log, v.values()))) for v in cells.values() if v]
    return {"field": field, "ref_mode": ref_mode, "ref": {n: ref.get(n) for n in nights},
            "ref_src": {n: ref_src.get(n) for n in nights}, "rows": rows,
            "all_within": ok, "short": short, "n_cells": len(rows),
            "worst": max((r for r in rows if r["lo"] is not None), key=lambda r: max(abs(r["lo"]), abs(r["hi"])), default=None),
            "contrast": ct, "max_over_min": max(means) / min(means) if means else None,
            "r_min": min(means) if means else None, "r_max": max(means) if means else None}


def measured_again(ws, partial, q, field="r_a"):
    """Every window of each cell named in a night of its own, with its NVML bits, and the reading by the fixed rule:
    tested on the usable windows if at least three exist; with fewer it is not tested, and when the cap bit is why,
    the cell is the protocol's power-cap stratum.  Nothing is chosen here: the rows are all there are.
    `status`: "pending" while a planned night has no window of the cell (no reading from fewer nights than planned);
    "tested"; "stratum" only when the cell's own clean windows are fewer than three and the cap bit is among the
    reasons; "untested" when the windows are clean but their reference is lost (said, not called a stratum).
    `same_ref`: the same windows, each against `sentinel-0` of its own night (in a whole replicate the primary
    reference is the grid's cell, measured mid-run; in a night of named cells it is the repeat at the start)."""
    s0 = {w["night"]: w[field] for w in ws if w["key"] == "sentinel-0" and not w["excl"] and w.get(field)}
    out = []
    for c in sorted({k for p in partial.values() for k in p["only"]}):
        wins = []
        for w in sorted((w for w in ws if w["key"] == c), key=lambda w: w["night"]):
            n = w["night"]; ref = q["ref"].get(n); extra = (w["ev"] or 0) & ~BASE_REASONS
            wins.append({"night": n, "in": "named cells" if n in partial else "replicate", "ev": w["ev"],
                         "bits": [v for k, v in REASON_BITS.items() if extra & k] or ([hex(extra)] if extra else []),
                         "cap_frac": w["cap_frac"], "excl": w["excl"], "r": w[field], "ref_src": q["ref_src"].get(n),
                         "r_ref": ref, "d": math.log(w[field] / ref) if w[field] and ref else None,
                         "d_s0": math.log(w[field] / s0[n]) if w[field] and n in s0 else None,
                         "p_cnt": w["p_cnt"], "tok_per_s": w["tok_per_s"], "j_cnt": w["j_cnt"]})
        row = next((r for r in q["rows"] if r["cell"] == c), None)
        usable = row["n"] if row else 0; capped = sum(1 for x in wins if (x["ev"] or 0) & 0x4)
        clean = sum(1 for x in wins if not x["excl"]); pending = (row or {}).get("pending") or []
        status = ("pending" if pending or not row else "tested" if usable >= 3
                  else "stratum" if clean < 3 and capped else "untested")
        out.append({"cell": c, "windows": wins, "n_windows": len(wins), "planned": len((row or {}).get("planned") or []),
                    "pending": pending, "clean": clean, "usable": usable, "capped": capped, "status": status,
                    "no_ref": [x["night"] for x in wins if not x["excl"] and x["d"] is None],
                    "same_ref": t_interval([x["d_s0"] for x in wins if not x["excl"] and x["d_s0"] is not None]),
                    "same_ref_all": t_interval([x["d_s0"] for x in wins if x["d_s0"] is not None]),
                    "same_ref_bit": t_interval([x["d_s0"] for x in wins if (x["ev"] or 0) & 0x4 and x["d_s0"] is not None]),
                    "same_ref_no_bit": t_interval([x["d_s0"] for x in wins if not (x["ev"] or 0) & 0x4 and x["d_s0"] is not None]),
                    "t": T90.get(usable - 1), **{k: (row or {}).get(k) for k in ("mean", "sd", "lo", "hi", "within")}})
    return out


def load_1hz(root, nights):
    """{night: [(time, W, clock-event reasons), ...]} from root/night<N>/nvml_1hz.csv.gz (columns: time, W, SM MHz,
    C, reasons; the driver's 1 Hz sampler, the source of `event_reasons_or` and `powercap_frac`).  A night without
    the file is left out."""
    out = {}
    for n in nights:
        path = os.path.join(root, f"night{n}", "nvml_1hz.csv.gz")
        if not os.path.exists(path): continue
        rows = []
        with gzip.open(path, "rt") as f:
            for line in f:
                p = line.strip().split(",")
                try: rows.append((float(p[0]), float(p[1]), int(p[4])))
                except (ValueError, IndexError): continue
        out[n] = rows
    return out


def cap_bit(root, ws):
    """Description, no rule: every 1 Hz sample that carries the software power cap bit and where it fell (inside a
    cell's window, or before the window of the cell then being warmed up), and every window of the cells it was
    seen at, with the samples the window holds.  A window is excluded when one of its samples carries the bit."""
    logs = load_1hz(root, sorted({w["night"] for w in ws}))
    if not logs: return None
    hits = []
    for n, S in logs.items():
        cells = sorted((w for w in ws if w["night"] == n and w["tw0"] and w["tw1"]), key=lambda w: w["tw0"])
        for t, p, ev in S:
            if not ev & 0x4: continue
            ins = next((w for w in cells if w["tw0"] <= t <= w["tw1"]), None)
            nxt = None if ins else next((w for w in cells if w["tw0"] > t), None)
            hits.append({"night": n, "t": t, "w": p, "inside": ins["key"] if ins else None,
                         "at_s": t - ins["tw0"] if ins else None, "before": nxt["key"] if nxt else None,
                         "before_s": nxt["tw0"] - t if nxt else None})
    wins = []
    for k in sorted({h["inside"] or h["before"] for h in hits} - {None}):
        for w in sorted((w for w in ws if w["key"] == k and w["tw0"] and w["night"] in logs), key=lambda w: w["night"]):
            S = [x for x in logs[w["night"]] if w["tw0"] <= x[0] <= w["tw1"]]
            wins.append({"key": k, "night": w["night"], "n": len(S), "cap": sum(1 for x in S if x[2] & 0x4),
                         "ev": w["ev"], "r_a": w["r_a"], "p_cnt": w["p_cnt"], "tok_per_s": w["tok_per_s"]})
    return {"nights": sorted(logs), "samples": sum(len(S) for S in logs.values()), "with_bit": len(hits),
            "hits": hits, "windows": wins}


def other_day(ws, partial):
    """Description, no rule: what the nights of named cells say next to the whole replicates.  The first reference
    repeat (`sentinel-0`, the first loaded cell of every night), the idle and no-engine windows, and the largest
    readings the exclusion rules look at."""
    s0 = [{k: w[k] for k in ("night", "r_a", "p_cnt", "p_dc", "tok_per_s", "j_cnt", "j_wall", "temp")}
          for w in sorted(ws, key=lambda w: w["night"]) if w["key"] == "sentinel-0" and not w["excl"]]
    def side(field, part):
        return mean_sd([x[field] for x in s0 if (x["night"] in partial) == part])[0]
    shift = {f: (side(f, True) / side(f, False) - 1 if side(f, True) and side(f, False) else None)
             for f in ("r_a", "p_cnt", "p_dc", "tok_per_s", "j_cnt", "j_wall")}
    idle = lambda part: [w for w in ws if w["kind"] in ("idle", "noengine") and not w["excl"] and (w["night"] in partial) == part]
    rng = lambda xs: [min(xs), max(xs)] if xs else None
    span = {name: {"n": len(idle(part)), "p_cnt": rng([w["p_cnt"] for w in idle(part)]), "p_dc": rng([w["p_dc"] for w in idle(part)]),
                   "diff": rng([w["p_cnt"] - w["p_dc"] for w in idle(part)]), "r_a": rng([w["r_a"] for w in idle(part)])}
            for name, part in (("replicates", False), ("named", True))}
    pw = [w for w in ws if w["night"] in partial]
    mx = lambda f: max((abs(w[f]) for w in pw if w[f] is not None), default=None)
    return {"sentinel0": s0, "shift": shift, "idle_span": span,
            "idle": [{"night": w["night"], "key": w["key"], "r_a": w["r_a"], "p_cnt": w["p_cnt"], "p_dc": w["p_dc"],
                      "p_wall": w["p_wall_dev12"], "temp": w["temp"]} for w in idle(True)],
            "max": {"clock": mx("cr"), "gap_s": mx("gap"), "wire_ma": mx("wire"), "temp": mx("temp"),
                    "errors": sum(w["errors"] or 0 for w in pw), "shelly_fail": sum(w["shelly_fail"] or 0 for w in pw),
                    "windows": len(pw)}}


def affine(ws, y="p_cnt", x="p_dc", kinds=("closed", "open", "idle", "noengine")):
    """Counter W = a + b * DC W: one fit per replicate and one pooled, over the windows that are not excluded."""
    pts = [w for w in ws if not w["excl"] and w["kind"] in kinds and w.get(x) and w.get(y)]
    per = {}
    for n in sorted({w["night"] for w in pts}):
        p = [w for w in pts if w["night"] == n]
        per[n] = ols([w[x] for w in p], [w[y] for w in p])
    pooled = ols([w[x] for w in pts], [w[y] for w in pts])
    fits = [f for f in per.values() if f]
    return {"per_night": per, "pooled": pooled, "a": t_interval([f["a"] for f in fits]),
            "b": t_interval([f["b"] for f in fits])}


# ---------------------------------------------------------------- Q1b

def q1b(ws, wall="p_wall_dev12", anchors=True):
    """Section 1: P_wall = a + b * P_NVML (no P_RAPL: WSL has none); each regime in turn is held out, the line is
    fitted on everything else and predicts it.  Night 0 was never run, so its place in the training set is taken by
    the idle and no-engine cells of the same replicates (`anchors`); they are never a held-out regime of the rule.
    "Claim ... if the median absolute error < 5% and max < 10%"."""
    pts = [w for w in ws if not w["excl"] and w.get(wall) and w.get("p_cnt")]
    load = [w for w in pts if w["regime"]]
    anc = [w for w in pts if not w["regime"]] if anchors else []
    regs, errs = [], []
    for g in sorted({w["regime"] for w in load}):
        train = [w for w in load if w["regime"] != g] + anc
        f = ols([w["p_cnt"] for w in train], [w[wall] for w in train])
        held = [w for w in load if w["regime"] == g]
        e = [(f["a"] + f["b"] * w["p_cnt"] - w[wall]) / w[wall] for w in held]
        errs += [abs(x) for x in e]
        regs.append({"regime": g, "n": len(held), "p_cnt": statistics.fmean(w["p_cnt"] for w in held),
                     "p_wall": statistics.fmean(w[wall] for w in held), "mean_err": statistics.fmean(e),
                     "mean_abs": statistics.fmean(map(abs, e)), "max_abs": max(map(abs, e))})
    full = ols([w["p_cnt"] for w in load + anc], [w[wall] for w in load + anc])
    load_only = ols([w["p_cnt"] for w in load], [w[wall] for w in load])
    idle = [w for w in pts if not w["regime"]]
    idle_err = [(load_only["a"] + load_only["b"] * w["p_cnt"] - w[wall]) / w[wall] for w in idle] if load_only else []
    if not regs: return {"wall": wall, "anchors": anchors, "regimes": [], "passes": None}
    rm = [r["mean_abs"] for r in regs]
    res = {"wall": wall, "anchors": anchors, "regimes": regs, "n_windows": len(errs), "n_regimes": len(regs),
           "median_window": statistics.median(errs), "max_window": max(errs),
           "median_regime": statistics.median(rm), "max_regime": max(rm), "fit": full, "fit_load_only": load_only,
           "idle_from_load_fit": {"n": len(idle_err), "mean": statistics.fmean(idle_err) if idle_err else None,
                                  "max_abs": max(map(abs, idle_err)) if idle_err else None}}
    # the rule is met only if it holds under the stricter of the two readings of "error" (per window)
    res["passes"] = res["median_window"] < 0.05 and res["max_window"] < 0.10
    return res


def wall_agreement(ws):
    """Plug counter against the 1 Hz integral on windows with no missed read."""
    r = [w["p_wall_cnt"] / w["p_wall_1hz"] - 1 for w in ws
         if not w["excl"] and not w["wall_excl"] and w["p_wall_cnt"] and w["p_wall_1hz"]]
    m, sd, n = mean_sd(r)
    return {"n": n, "mean": m, "sd": sd, "min": min(r) if r else None, "max": max(r) if r else None}


# ---------------------------------------------------------------- drift, J/token

def drift(ws, ref_key):
    out = {}
    for n in sorted({w["night"] for w in ws}):
        s = sorted([w for w in ws if w["night"] == n and w["sentinel"] and not w["excl"]], key=lambda w: w["pos"])
        g = [w for w in ws if w["night"] == n and w["key"] == ref_key and not w["excl"]]
        row = {"sentinels": [{k: w[k] for k in ("key", "r_a", "p_cnt", "p_dc", "j_cnt", "j_dc", "j_wall", "tok_per_s", "temp")} for w in s],
               "grid": {k: g[0][k] for k in ("r_a", "p_cnt", "j_cnt", "j_dc", "j_wall", "tok_per_s")} if g else None}
        for k in ("r_a", "p_cnt", "j_cnt", "j_dc", "j_wall", "tok_per_s"):
            v = [w[k] for w in s if w[k] is not None]
            if len(v) >= 2: row[f"{k}_last_vs_first"] = v[-1] / v[0] - 1
            a = v + ([g[0][k]] if g and g[0][k] is not None else [])
            if a: row[f"{k}_range"] = max(a) / min(a) - 1
        out[n] = row
    return out


def j_per_token(ws, ref_key):
    out = []
    keys = []
    for w in ws:
        if w["kind"] in ("closed", "open") and not w["sentinel"] and w["key"] not in keys: keys.append(w["key"])
    for c in sorted(keys):
        row = {"cell": c}
        for f in ("j_cnt", "j_dc", "j_wall", "tok_per_s", "p_cnt"):
            v = [w[f] for w in ws if w["key"] == c and not w["excl"] and w[f] is not None]
            m, sd, n = mean_sd(v)
            row[f] = {"n": n, "mean": m, "sd": sd, "cv": sd / m if sd is not None and m else None,
                      "min": min(v) if v else None, "max": max(v) if v else None}
        out.append(row)
    return out


def marks(ws, slow_ms=500):
    """The window edges are the logger's marks, taken when the counter is read.  A mark that took long, or whose
    round trip was not recorded, may cut the DC and wall energy up to that much away from the counter's edge: the
    bound on R_a is the round trip over the window.  The protocol's "offset > 5 ms" cannot be applied to these rows
    (no NTP offset is recorded; section 15 item 9 applies the rate rule only), so such windows are listed, not removed."""
    rts = [x for w in ws for x in (w["mark_rt_ms"] or []) if x is not None]
    odd = []
    for w in ws:
        m = w["mark_rt_ms"] or [None, None]
        if any(x is None for x in m) or max(m) > slow_ms:
            known = [x for x in m if x is not None]
            odd.append({"night": w["night"], "key": w["key"], "mark_rt_ms": m, "r_a": w["r_a"],
                        "bound": max(known) / 1000 / w["win"] if known else None})
    fps = [w["pmd_fps"] for w in ws if w["pmd_fps"]]
    return {"median_ms": statistics.median(rts) if rts else None, "odd": odd,
            "pmd_fps_min": min(fps) if fps else None, "pmd_fps_max": max(fps) if fps else None}


def completeness(nights, ws, partial=None):
    """A whole replicate is held against every key seen in the whole replicates, a night of named cells against its
    own plan: what it never meant to run is not missing."""
    partial = partial or {}
    keys = sorted({w["key"] for w in ws if w["night"] not in partial})
    missing = {n: [k for k in (partial[n]["keys"] if n in partial else keys) if k not in {r["key"] for r in rows}]
               for n, rows in nights.items()}
    return {"cells_per_night": {n: len(rows) for n, rows in nights.items()}, "missing": missing,
            "models": {n: sorted({r["model"] for r in rows if r.get("model")}) for n, rows in nights.items()}}


def analyze(root, grid=None, only_nights=None):
    grid = grid or json.load(open(os.path.join(HERE, "grid.json")))
    ref = grid["reference"]
    ref_key = f"{ref['model']}/c{ref['conc']}/o{ref['output']}"
    # Section 1, "Varies": Qwen3-1.7B c=1 out 128 against Qwen3-8B-FP8 c=max out 1,024
    contrast = ("qwen3-1.7b-bf16/c1/o128", "qwen3-8b-fp8/cmax/o1024")
    nights = load(root, only_nights)       # `only_nights`: the report's tables name the nights they were built from
    partial = {n: p for n, p in load_plans(root).items() if n in nights}
    ws_all_nights = prep(nights, ref_key)
    # A night of named cells enters the exclusion lists, the marks, its cells' rows of the equivalence test and the
    # table of cells measured again.  The fits, Q1b, drift and J/token stay the whole replicates': three more
    # windows of one regime and nine idle windows would weigh on lines and spreads they were not planned for.
    ws = [w for w in ws_all_nights if w["night"] not in partial]
    q = lambda **kw: q1a(ws_all_nights, ref_key, contrast, partial=partial, **kw)
    res = {"ref_key": ref_key, "contrast_cells": contrast, "nights": sorted(nights),
           "partial": {n: {"only": p["only"], "cells": len(nights[n])} for n, p in partial.items()},
           "complete": completeness(nights, ws_all_nights, partial),
           "excluded": [{"night": w["night"], "key": w["key"], "reasons": w["excl"]} for w in ws_all_nights if w["excl"]],
           "wall_excluded": [{"night": w["night"], "key": w["key"], "reasons": w["wall_excl"]} for w in ws_all_nights if w["wall_excl"]],
           "stale_flags": {n: sum(1 for w in ws_all_nights if w["night"] == n and w["notes"]) for n in sorted(nights)},
           "q1a": {"slot_grid": q(), "slot_sentinels": q(ref_mode="sentinels"), "pin16_grid": q(field="r_a16")},
           "affine": {"all": affine(ws), "load": affine(ws, kinds=("closed", "open")),
                      "all_pin16": affine(ws, x="p_16"), "idle": affine(ws, kinds=("idle", "noengine"))},
           "idle": [{"night": w["night"], "key": w["key"], "r_a": w["r_a"], "p_cnt": w["p_cnt"], "p_dc": w["p_dc"],
                     "p_wall": w["p_wall_dev12"]} for w in ws if w["kind"] in ("idle", "noengine") and not w["excl"]],
           "q1b": {"dev12": q1b(ws), "strict": q1b(ws, wall="p_wall_strict"), "plug_counter": q1b(ws, wall="p_wall_cnt"),
                   "dev12_no_anchors": q1b(ws, anchors=False)},
           "marks": dict(marks(ws), odd=marks(ws_all_nights)["odd"]), "wall_agreement": wall_agreement(ws), "drift": drift(ws, ref_key), "j_per_token": j_per_token(ws, ref_key)}
    # Sensitivity: the same IUT with the excluded cells put back (never the verdict).
    ws_all = [dict(w, excl=[]) for w in ws_all_nights]
    res["q1a"]["slot_grid_no_exclusions"] = q1a(ws_all, ref_key, contrast, partial=partial)
    res["again"] = measured_again(ws_all_nights, partial, res["q1a"]["slot_grid"])
    res["cap_bit"] = cap_bit(root, ws_all_nights)
    res["other_day"] = other_day(ws_all_nights, partial) if partial else None
    return res


# ---------------------------------------------------------------- markdown

def pct(x, d=2): return "n/a" if x is None else f"{100 * x:+.{d}f}%"
def apct(x, d=2): return "n/a" if x is None else f"{100 * x:.{d}f}%"
def num(x, d=3): return "n/a" if x is None else f"{x:.{d}f}"


def report(res):
    L = []; P = L.append
    nights = res["nights"]; c = res["complete"]; part = res.get("partial") or {}
    whole = [n for n in nights if n not in part]; miss = {n: v for n, v in c["missing"].items() if n not in part}
    P("## Tables (written by `analyze.py`; do not edit by hand)\n")
    P("### Completeness and exclusions\n")
    P("Cells per replicate: " + ", ".join(f"{n}: {c['cells_per_night'][n]}" for n in whole) + ". Missing cells: "
      + ("none" if not any(miss.values()) else json.dumps(miss)) + ". Models per replicate: "
      + ", ".join(f"{n}: {len(c['models'][n])}" for n in whole) + ".\n")
    if part:
        P("Nights that hold only named cells (`run_core.sh --night N --only KEY`: no engine, the reference cell once, "
          "the named cells with their model's idle cell, no engine): "
          + "; ".join(f"{n}: {p['cells']} cells, named {', '.join(p['only'])}, missing from its plan: "
                      f"{', '.join(c['missing'][n]) or 'none'}" for n, p in sorted(part.items()))
          + ". They enter the lists of this section, the named cells' rows of the equivalence test and the table of "
          "cells measured again; the fits, Q1b, drift and J/token are the whole replicates' only.\n")
    P("Excluded from every stream (protocol section 6):\n")
    P("| Replicate | Cell | Reason |\n|---|---|---|")
    for e in res["excluded"]: P(f"| {e['night']} | {e['key']} | {'; '.join(e['reasons'])} |")
    if not res["excluded"]: P("| | none | |")
    P("\nWall stream only, more than 1% of the 1 Hz reads missed (the cell stays in Q1a, drift and counter / DC "
      "J/token; in Q1b its wall energy is the plug's counter under item 12, or the cell is dropped under the strict reading):\n")
    P("| Replicate | Cell | Reason |\n|---|---|---|")
    for e in res["wall_excluded"]: P(f"| {e['night']} | {e['key']} | {'; '.join(e['reasons'])} |")
    if not res["wall_excluded"]: P("| | none | |")
    P("\nRows whose recorded flag `throttle_or_cap` is stale (raw value is only the always-on bit 0x400), not excluded: "
      + ", ".join(f"replicate {n}: {v}" for n, v in res["stale_flags"].items() if n not in part or v) + ".\n")

    m = res["marks"]
    P(f"Window marks: median round trip {num(m['median_ms'], 0)} ms; PMD2X frames per second in a window "
      f"{num(m['pmd_fps_min'], 2)} .. {num(m['pmd_fps_max'], 2)}. Windows with a mark slower than 500 ms or not timed "
      "(listed, not removed; the bound is the round trip over the window):\n")
    P("| Replicate | Cell | Mark round trips, ms (start, end) | R_a | Bound on R_a from the mark |\n|---|---|---|---|---|")
    for o in m["odd"]:
        P(f"| {o['night']} | {o['key']} | {', '.join('not recorded' if x is None else format(x, '.0f') for x in o['mark_rt_ms'])} | {num(o['r_a'], 5)} | {apct(o['bound'])} |")
    if not m["odd"]: P("| | none | | | |")
    P("")
    P("### Q1a: R_a = counter / (16-pin + slot) per cell and replicate, and the equivalence test\n")
    q = res["q1a"]["slot_grid"]
    P(f"Reference cell `{res['ref_key']}`: R_ref = "
      + ", ".join(f"{num(q['ref'][n], 5)}" + (f" (night {n}: its reference repeat)" if q["ref_src"][n] == "reference repeat" else "") for n in nights)
      + f". Margin: ±log(1.05) = ±{L105:.4f}; t(0.95, df 2) = 2.920. d = log(R_cell / R_ref) inside a replicate.\n")
    if part:
        P("A night of named cells does not hold the grid's reference cell: in every reading below its cells are paired "
          "with the one reference repeat of the same night. \"–\" = the cell is not in that night's plan. A cell "
          "measured again has its own n, df and t, not df 2 (table of cells measured again).\n")
    P("| Cell | " + " | ".join(f"R_a {'night' if n in part else 'rep'} {n}" for n in nights) + " | n | mean d | sd d | 90% interval of d | within ±0.0488 |\n|---|" + "---|" * (len(nights) + 5))
    for r in q["rows"]:
        iv = "no interval" if r["lo"] is None else f"{r['lo']:+.4f} .. {r['hi']:+.4f}"
        ok = {True: "yes", False: "NO", None: "not testable"}[r["within"]]
        P(f"| {r['cell']} | " + " | ".join(num(r["r"][n], 5) if r["r"][n] else ("no usable window" if n in r["planned"] else "–") for n in nights)
          + f" | {r['n']} | {'n/a' if r['mean'] is None else format(r['mean'], '+.4f')} | {'n/a' if r['sd'] is None else format(r['sd'], '.4f')} | {iv} | {ok} |")
    P("")
    P("| Reading | Core cells | With all replicates | Inside the margin | Widest interval end | max / min of cell means | Contrast d (90% interval) | Contrast outside ±0.0723 |\n|---|---|---|---|---|---|---|---|")
    for name, lab in (("slot_grid", "16-pin + slot, reference = grid cell (primary)"),
                      ("slot_sentinels", "16-pin + slot, reference = mean of the 4 reference measurements"),
                      ("pin16_grid", "16-pin only (no channel 7), reference = grid cell"),
                      ("slot_grid_no_exclusions", "primary with the excluded cells put back (sensitivity only)")):
        x = res["q1a"][name]; w = x["worst"]; ct = x["contrast"]
        P(f"| {lab} | {x['n_cells']} | {x['n_cells'] - len(x['short'])} | {sum(1 for r in x['rows'] if r['within'])} of {sum(1 for r in x['rows'] if r['within'] is not None)} testable, "
          f"{sum(1 for r in x['rows'] if r['within'] is None)} not testable | "
          f"{'n/a' if not w else format(max(abs(w['lo']), abs(w['hi'])), '.4f') + ' (' + w['cell'] + ')'} | {num(x['max_over_min'], 4)} "
          f"({num(x['r_min'], 4)} .. {num(x['r_max'], 4)}) | "
          f"{'n/a' if ct['lo'] is None else format(ct['mean'], '+.4f') + ' (' + format(ct['lo'], '+.4f') + ' .. ' + format(ct['hi'], '+.4f') + ')'} | "
          f"{ {True: 'yes', False: 'no', None: 'n/a'}[ct['outside']] } |")
    P("")
    if res.get("again"):
        P("### Q1a: cells measured again in nights of their own\n")
        P("Rule, fixed before these nights (the report's \"Open\" item 1 of 2026-12-23): every window of the cell is "
          "listed with its NVML bits; the cell is tested on the windows that section 6 does not exclude if at least "
          "three exist; with fewer it is not tested and is reported as the protocol's power-cap stratum. No window is "
          "run again because of its bits.\n")
        P("| Cell | Night | Night holds | NVML clock-event reasons, raw | Bits beyond 0x401 | 1 Hz samples with the cap bit | Excluded | R_a | Reference of that night | R_ref | d | d against `sentinel-0` of that night | counter W | tokens/s | J/tok counter |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for a in res["again"]:
            for w in a["windows"]:
                P(f"| {a['cell']} | {w['night']} | {'the named cells' if w['in'] == 'named cells' else 'the whole grid'} | "
                  f"{'n/a' if w['ev'] is None else w['ev']} | {', '.join(w['bits']) or 'none'} | {apct(w['cap_frac'], 1)} | "
                  f"{'yes: ' + '; '.join(w['excl']) if w['excl'] else 'no'} | {num(w['r'], 5)} | {w['ref_src'] or 'none'} | "
                  f"{num(w['r_ref'], 5)} | {'n/a' if w['d'] is None else format(w['d'], '+.4f')} | "
                  f"{'n/a' if w['d_s0'] is None else format(w['d_s0'], '+.4f')} | {num(w['p_cnt'], 1)} | "
                  f"{num(w['tok_per_s'], 1)} | {num(w['j_cnt'], 4)} |")
        P("")
        for a in res["again"]:
            head = (f"`{a['cell']}`: {a['n_windows']} of {a['planned']} planned windows measured, {a['clean']} of them "
                    f"clean, {a['usable']} usable (clean, with a usable reference in the same night), the cap bit in {a['capped']}. ")
            if a["no_ref"]: head += f"Clean but without a usable reference: night {', '.join(map(str, a['no_ref']))}. "
            if a["status"] == "pending":
                P(head + f"PENDING: no window of the cell yet in night {', '.join(map(str, a['pending'])) or '?'}; "
                  "no reading before every planned night is in.\n")
            elif a["status"] == "tested":
                P(head + f"Tested on the usable ones: n = {a['usable']}, df = {a['usable'] - 1}, t = {a['t']:.3f}, mean d "
                  f"{a['mean']:+.4f}, sd {a['sd']:.4f}, 90% interval {a['lo']:+.4f} .. {a['hi']:+.4f}, within ±{L105:.4f}: "
                  f"{'yes' if a['within'] else 'NO'}.\n")
            elif a["status"] == "stratum":
                P(head + "Fewer than three clean: not tested; the cell is reported as the protocol's power-cap stratum.\n")
            else:
                P(head + "Fewer than three usable although three or more are clean: not tested, and not the power-cap "
                  "stratum either; the reference was lost.\n")
            sr = a["same_ref"]
            if sr["n"] >= 2:
                P(f"Sensitivity, not the rule: the clean windows each against `sentinel-0` of their own night (the same "
                  f"kind of reference in whole replicates and in nights of named cells): n = {sr['n']}, mean d {sr['mean']:+.4f}, "
                  f"sd {sr['sd']:.4f}, 90% interval {sr['lo']:+.4f} .. {sr['hi']:+.4f}.\n")
            sa, sb, sn = a["same_ref_all"], a["same_ref_bit"], a["same_ref_no_bit"]
            if sa["n"] >= 2 and sa["n"] > sr["n"]:
                P(f"Every window, the excluded ones too, against `sentinel-0` of its own night (description: section 6 "
                  f"keeps a window with the bit out of the test): n = {sa['n']}, t = {T90[sa['n'] - 1]:.3f}, mean d {sa['mean']:+.4f}, "
                  f"sd {sa['sd']:.4f}, 90% interval {sa['lo']:+.4f} .. {sa['hi']:+.4f}."
                  + (f" The {sb['n']} windows with the cap bit: mean d {sb['mean']:+.4f}; the {sn['n']} without: mean d {sn['mean']:+.4f}."
                     if sb["n"] and sn["n"] else "") + "\n")
    cb = res.get("cap_bit")
    if cb and cb["with_bit"]:
        P("### The software power cap bit in the 1 Hz log (description, no rule)\n")
        P(f"`nvml_1hz.csv.gz` of nights {', '.join(map(str, cb['nights']))}: {cb['with_bit']} of {cb['samples']:,} samples carry bit 0x4. "
          "A window's `event_reasons_or` is the OR of its samples, so one sample excludes the window.\n")
        P("| Night | Counter W at the sample | Where |\n|---|---|---|")
        for h in cb["hits"]:
            where = (f"inside the window of {h['inside']}, second {h['at_s']:.0f}" if h["inside"] else
                     f"outside every window, {h['before_s']:.0f} s before the window of {h['before']}" if h["before"] else "after the last window")
            P(f"| {h['night']} | {num(h['w'], 1)} | {where} |")
        P("\nEvery window of the cells the bit was seen at or just before:\n")
        P("| Cell | Night | 1 Hz samples in the window | With the bit | Raw reasons of the row | R_a | counter W | tokens/s |\n|---|---|---|---|---|---|---|---|")
        for w in cb["windows"]:
            P(f"| {w['key']} | {w['night']} | {w['n']} | {w['cap']} | {w['ev']} | {num(w['r_a'], 5)} | {num(w['p_cnt'], 1)} | {num(w['tok_per_s'], 1)} |")
        tot = sum(w["n"] for w in cb["windows"]); cap = sum(w["cap"] for w in cb["windows"])
        P(f"\nIn these {len(cb['windows'])} windows: {cap} of {tot:,} samples ({apct(cap / tot if tot else None)}), "
          f"{sum(1 for w in cb['windows'] if w['cap'])} windows with at least one.\n")
    od = res.get("other_day")
    if od:
        P("### Nights of named cells next to the whole replicates (description, no rule)\n")
        P("The first reference repeat (`sentinel-0`, the first loaded cell of every night):\n")
        P("| Night | Night holds | R_a | counter W | DC W | tokens/s | J/tok counter | J/tok wall | hottest, C |\n|---|---|---|---|---|---|---|---|---|")
        for x in od["sentinel0"]:
            P(f"| {x['night']} | {'the named cells' if x['night'] in part else 'the whole grid'} | {num(x['r_a'], 5)} | {num(x['p_cnt'], 1)} | "
              f"{num(x['p_dc'], 1)} | {num(x['tok_per_s'], 0)} | {num(x['j_cnt'], 5)} | {num(x['j_wall'], 5)} | {num(x['temp'], 0)} |")
        sh = od["shift"]
        P(f"\nMean of the nights of named cells against the mean of the whole replicates: R_a {pct(sh['r_a'])}, counter W "
          f"{pct(sh['p_cnt'])}, DC W {pct(sh['p_dc'])}, tokens/s {pct(sh['tok_per_s'])}, J/token counter {pct(sh['j_cnt'])}, "
          f"J/token wall {pct(sh['j_wall'])}.\n")
        P("Idle and no-engine windows of the nights of named cells (300 s; in no fit):\n")
        P("| Night | Cell | counter W | DC W | counter − DC, W | R_a | wall W | hottest, C |\n|---|---|---|---|---|---|---|---|")
        for w in od["idle"]:
            P(f"| {w['night']} | {w['key']} | {num(w['p_cnt'], 2)} | {num(w['p_dc'], 2)} | {num(w['p_cnt'] - w['p_dc'], 2)} | {num(w['r_a'], 3)} | {num(w['p_wall'], 1)} | {num(w['temp'], 0)} |")
        for name, lab in (("replicates", "whole replicates"), ("named", "nights of named cells")):
            sp = od["idle_span"][name]
            if sp["n"]:
                P(f"\nRange over the {sp['n']} such windows of the {lab}: counter "
                  f"{sp['p_cnt'][0]:.2f} .. {sp['p_cnt'][1]:.2f} W, DC {sp['p_dc'][0]:.2f} .. {sp['p_dc'][1]:.2f} W, difference "
                  f"{sp['diff'][0]:.2f} .. {sp['diff'][1]:.2f} W, R_a {sp['r_a'][0]:.3f} .. {sp['r_a'][1]:.3f}.")
        m = od["max"]
        P(f"\nOver the {m['windows']} windows of the nights of named cells: largest clock rate difference {apct(m['clock'], 4)} "
          f"(limit 0.05%), largest PMD2X gap {num(m['gap_s'], 3)} s, largest wire current {num(m['wire_ma'], 0)} mA (limit {WIRE_MA}), "
          f"hottest {num(m['temp'], 0)} C, request errors {m['errors']}, missed 1 Hz plug reads {m['shelly_fail']}.\n")
    P("### Q1a, affine reading: counter W = a + b × DC W\n")
    P("| Fit | Windows | DC range, W | a, W: " + ", ".join(f"rep {n}" for n in whole) + " | a mean (90% t-interval) | b: " + ", ".join(f"rep {n}" for n in whole) + " | b mean (90% t-interval) | pooled a, b | pooled residual sd, W |\n|---|---|---|---|---|---|---|---|---|")
    for name, lab in (("all", "all windows, DC = 16-pin + slot"), ("load", "load windows only"),
                      ("all_pin16", "all windows, DC = 16-pin only"), ("idle", "idle and no-engine windows only")):
        f = res["affine"][name]; p = f["pooled"]
        if not p: continue
        pa = ", ".join(num(f["per_night"][n]["a"], 2) if f["per_night"].get(n) else "n/a" for n in whole)
        pb = ", ".join(num(f["per_night"][n]["b"], 4) if f["per_night"].get(n) else "n/a" for n in whole)
        ia = f["a"]; ib = f["b"]
        P(f"| {lab} | {p['n']} | {p['x_min']:.0f} .. {p['x_max']:.0f} | {pa} | {num(ia['mean'], 2)} ({num(ia['lo'], 2)} .. {num(ia['hi'], 2)}) | {pb} | "
          f"{num(ib['mean'], 4)} ({num(ib['lo'], 4)} .. {num(ib['hi'], 4)}) | {num(p['a'], 2)}, {num(p['b'], 4)} | {num(p['resid_sd'], 2)} |")
    P("")
    P("Idle and no-engine windows (300 s):\n")
    P("| Replicate | Cell | counter W | DC W | counter − DC, W | R_a | wall W |\n|---|---|---|---|---|---|---|")
    for w in res["idle"]:
        P(f"| {w['night']} | {w['key']} | {num(w['p_cnt'], 2)} | {num(w['p_dc'], 2)} | {num(w['p_cnt'] - w['p_dc'], 2)} | {num(w['r_a'], 3)} | {num(w['p_wall'], 1)} |")
    P("")

    P("### Q1b: P_wall = a + b × P_NVML, one regime held out at a time\n")
    P("| Reading | Regimes | Windows | Median abs error, windows | Max abs error, one window | Median of regime means | Worst regime mean | a, W | b | Rule (median < 5%, max < 10%) |\n|---|---|---|---|---|---|---|---|---|---|")
    for name, lab in (("dev12", "primary: 1 Hz integral, plug counter where reads were missed (item 12); idle cells in training"),
                      ("strict", "strict: cells with missed reads dropped; idle cells in training"),
                      ("plug_counter", "plug counter for every cell; idle cells in training"),
                      ("dev12_no_anchors", "primary wall reading, load cells only in training")):
        x = res["q1b"][name]
        if not x["regimes"]: continue
        P(f"| {lab} | {x['n_regimes']} | {x['n_windows']} | {apct(x['median_window'])} | {apct(x['max_window'])} | {apct(x['median_regime'])} | "
          f"{apct(x['max_regime'])} | {num(x['fit']['a'], 1)} | {num(x['fit']['b'], 3)} | {'met' if x['passes'] else 'NOT met'} |")
    x = res["q1b"]["dev12"]; il = x["idle_from_load_fit"]; wa = res["wall_agreement"]
    P(f"\nLoad-only line ({num(x['fit_load_only']['a'], 1)} W + {num(x['fit_load_only']['b'], 3)} × P_NVML) carried down to the "
      f"{il['n']} idle and no-engine windows: mean error {pct(il['mean'], 1)}, largest {apct(il['max_abs'], 1)} (description, not part of the rule).")
    P(f"Plug counter against the 1 Hz integral on the {wa['n']} windows with no missed read: mean {pct(wa['mean'])}, "
      f"sd {apct(wa['sd'])}, range {pct(wa['min'])} .. {pct(wa['max'])}.\n")
    P("Primary reading, per held-out regime:\n")
    P("| Regime | Windows | counter W | wall W | mean error | mean abs error | max abs error |\n|---|---|---|---|---|---|---|")
    for r in x["regimes"]:
        P(f"| {r['regime']} | {r['n']} | {num(r['p_cnt'], 1)} | {num(r['p_wall'], 1)} | {pct(r['mean_err'])} | {apct(r['mean_abs'])} | {apct(r['max_abs'])} |")
    P("")

    P("### Drift inside a replicate: the reference cell at the start, middle and end\n")
    P("| Replicate | R_a start, middle, end | grid cell R_a | R_a end vs start | counter W end vs start | J/token (counter) end vs start | J/token (wall) end vs start | tokens/s end vs start | R_a range of the 4 | J/token (counter) range of the 4 |\n|---|---|---|---|---|---|---|---|---|---|")
    for n, d in res["drift"].items():
        P(f"| {n} | " + ", ".join(num(s["r_a"], 5) for s in d["sentinels"]) + f" | {num(d['grid']['r_a'], 5) if d['grid'] else 'n/a'} | "
          f"{pct(d.get('r_a_last_vs_first'))} | {pct(d.get('p_cnt_last_vs_first'))} | {pct(d.get('j_cnt_last_vs_first'))} | "
          f"{pct(d.get('j_wall_last_vs_first'))} | {pct(d.get('tok_per_s_last_vs_first'))} | {apct(d.get('r_a_range'))} | {apct(d.get('j_cnt_range'))} |")
    P("")

    P("### J per output token: mean over the replicates, spread as CV (sd / mean) and range\n")
    P("| Cell | n | tokens/s | counter W | J/tok counter | CV | J/tok DC | CV | J/tok wall | CV | wall range |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for r in res["j_per_token"]:
        a, b, w = r["j_cnt"], r["j_dc"], r["j_wall"]
        P(f"| {r['cell']} | {a['n']} | {num(r['tok_per_s']['mean'], 0)} | {num(r['p_cnt']['mean'], 0)} | {num(a['mean'], 4)} | {apct(a['cv'])} | "
          f"{num(b['mean'], 4)} | {apct(b['cv'])} | {num(w['mean'], 4)} | {apct(w['cv'])} | {num(w['min'], 4)} .. {num(w['max'], 4)} |")
    P("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.join(HERE, "results"))
    ap.add_argument("--json"); ap.add_argument("--grid")
    ap.add_argument("--nights", help="only these nights, e.g. 1,2,3 (default: every night under the root); "
                    "REPORT.md's marker line carries the list its tables were built from")
    a = ap.parse_args(argv)
    res = analyze(a.root, json.load(open(a.grid)) if a.grid else None,
                  {int(x) for x in a.nights.split(",")} if a.nights else None)
    if a.json:
        with open(a.json, "w") as f: json.dump(res, f, indent=1)
    sys.stdout.write(report(res))


if __name__ == "__main__":
    main()
