#!/usr/bin/env python3
r"""E1 core runs: PMD2X and Shelly logger. On the gaming PC it runs under the Windows python (COM3 is not visible in
WSL), so both meters are stamped by one clock, the Windows one. Read-only towards both devices: PMD2X gets DTR and
command 0x04 only, Shelly gets Switch.GetStatus only.

usage: meters.py --dir DIR [--port COM3] [--shelly-json C:\e1\shelly\find.json] [--wire-ma 9500] [--gap-s 5] [--fake]

Files in DIR:
  pmd_<start>.csv     every good frame, all 16 channels (4 = 16-pin total, 7 = slot feed, 10-15 = the six 12 V wires)
  shelly_<start>.csv  one Switch.GetStatus a second (apower, voltage, current, aenergy.total, round trip)
  meters.hb           heartbeat, rewritten 4 times a second; the driver stops the engine when it stops changing
  TRIP                written once when a wire goes above --wire-ma ("wire ...") or PMD2X gives no good frame for
                      --gap-s ("pmd ..."); the driver kills the engine. Logging goes on, so the event is in the data.
  marks/<id>.req      written by the driver at a window edge; answered with marks/<id>.json: this clock's time, a fresh
                      Shelly reading (aenergy.total at the window end) and, when the request names the mark that opened
                      the window ("since"), the energy of every PMD2X channel and of the wall over that window.
  STOP                made by the driver: the logger ends.
The address of the plug is read from --shelly-json at run time; it is never written to the repository.
--fake: no devices; power comes from DIR/fake_power.txt (written by core.py --fake), for the dry run and the tests."""
import argparse, collections, json, os, re, struct, threading, time, urllib.request

FRAME, OFF, WIRES = 192, 8, range(10, 16)

def fake_power(d):
    try: return float(open(os.path.join(d, "fake_power.txt")).read())
    except Exception: return 40.0

class FakeSerial:
    """NVML reads 6 W above the 16-pin, the slot feed is 1.8 W: the shape of the 2026-12-22 measurements."""
    def __init__(self, d):
        self.d, self.t0 = d, time.time()
    def write(self, b): pass
    def reset_input_buffer(self): pass
    def read(self, n):
        age = time.time() - self.t0
        die = float(os.environ.get("E1_FAKE_PMD_DIE_AFTER_S", "0"))
        if die and age > die:
            time.sleep(0.2); return b""
        p = max(fake_power(self.d) - 6.0, 1.0); ma = int(p / 12.0 / 6 * 1000)
        spike = float(os.environ.get("E1_FAKE_WIRE_AFTER_S", "0"))
        if spike and age > spike: ma = 9600
        ch = [(0, 0, 0)] * 16
        ch[4] = (12000, int(p / 12.0 * 1000), int(p * 1000)); ch[7] = (12000, 150, 1800)
        for k in WIRES: ch[k] = (12000, ma, 12 * ma)
        return b"\0" * OFF + b"".join(struct.pack("<hii", *c) for c in ch) + b"\0" * (FRAME - OFF - 160)

def open_serial(a):
    if a.fake: return FakeSerial(a.dir)
    import serial
    s = serial.Serial(a.port, 115200, timeout=0.5, rtscts=False, dsrdtr=False)
    s.dtr = True; s.read(16); s.reset_input_buffer()
    return s

def shelly_address(path):
    """find.json of repo/scripts/pc/windows/shelly/find.py: {"<ip>": {...}}; or any JSON that holds one IPv4."""
    try:
        txt = open(path).read()
    except Exception:
        return None
    m = re.search(r'"(\d{1,3}(?:\.\d{1,3}){3})"', txt)
    return m.group(1) if m else None

def integral(rows, a, b, val, slack=5.0):
    """Trapezoid of val(row) over [a, b] for rows (t, ...) sorted by time. The value at an edge is interpolated between
    the samples around it, or held from the nearest one. None when no sample lies within `slack` seconds of the window."""
    w = [r for r in rows if a - slack <= r[0] <= b + slack]
    if not w: return None
    def at(x):
        lo = [r for r in w if r[0] <= x]; hi = [r for r in w if r[0] >= x]
        if lo and hi:
            l, h = lo[-1], hi[0]
            return val(l) if h[0] == l[0] else val(l) + (val(h) - val(l)) * (x - l[0]) / (h[0] - l[0])
        return val(lo[-1] if lo else hi[0])
    pts = [(a, at(a))] + [(r[0], val(r)) for r in w if a < r[0] < b] + [(b, at(b))]
    return sum((y[0] - x[0]) * (x[1] + y[1]) / 2 for x, y in zip(pts, pts[1:]))

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True); p.add_argument("--port", default="COM3")
    p.add_argument("--shelly-json", default=r"C:\e1\shelly\find.json")
    p.add_argument("--wire-ma", type=int, default=9500); p.add_argument("--gap-s", type=float, default=5.0)
    p.add_argument("--max-hours", type=float, default=12.0); p.add_argument("--fake", action="store_true")
    a = p.parse_args()
    d = a.dir; marks = os.path.join(d, "marks"); os.makedirs(marks, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S"); born = time.time()
    pmd = collections.deque(maxlen=20 * 60 * 25)      # 25 minutes of frames: longer than any window
    sh = collections.deque(maxlen=3600)
    st = {"ok": time.perf_counter(), "frames": 0, "bad": 0, "trip": None, "stop": False, "sh_fail": 0, "sh_ok": 0, "over": 0}
    logf = open(os.path.join(d, "meters.log"), "a", encoding="utf-8")
    def log(msg):
        logf.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n"); logf.flush()
    def trip(kind, msg):
        if st["trip"] is None:
            st["trip"] = f"{kind} {msg}"
            with open(os.path.join(d, "TRIP"), "w") as f: f.write(f"{kind} {time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
            log("TRIP " + st["trip"])

    def pmd_loop():
        try:
            ser = open_serial(a)
        except Exception as e:
            trip("pmd", f"cannot open {a.port}: {e!r}"); return
        with open(os.path.join(d, f"pmd_{stamp}.csv"), "w") as f:
            f.write("unix_s,rt_ms," + ",".join(f"ch{c}_{u}" for c in range(16) for u in ("mV", "mA", "mW")) + "\n")
            while not st["stop"]:
                t0 = time.perf_counter()
                try:
                    ser.write(b"\x04"); b = ser.read(FRAME)
                except Exception:
                    b = b""
                u = time.time()
                v = [struct.unpack_from("<hii", b, OFF + 10 * k) for k in range(16)] if len(b) == FRAME else None
                if v and not 10000 <= v[4][0] <= 14000: v = None      # a shifted frame after a short read: 16-pin is ~12 V
                if v:
                    st["ok"] = time.perf_counter(); st["frames"] += 1
                    top = max(v[k][1] for k in WIRES)
                    pmd.append((u, [x[2] for x in v], top))
                    f.write(f"{u:.4f},{(time.perf_counter() - t0) * 1000:.1f}," + ",".join(str(x) for c in v for x in c) + "\n")
                    st["over"] = st["over"] + 1 if top > a.wire_ma else 0
                    if st["over"] >= 2: f.flush(); trip("wire", f"current {top} mA > {a.wire_ma} mA on a 12 V wire in two frames in a row")
                    if st["frames"] % 20 == 0: f.flush()
                else:
                    st["bad"] += 1
                    try: ser.reset_input_buffer()
                    except Exception: pass
                time.sleep(max(0.0, 0.05 - (time.perf_counter() - t0)))

    ip = None if a.fake else shelly_address(a.shelly_json)
    fake_wh = [0.0, time.time()]; sh_lock = threading.Lock()   # the plug answers one request at a time (smoke 0587)
    def shelly_get(timeout=0.9):
        with sh_lock: return shelly_get1(timeout)
    def shelly_get1(timeout):
        t = time.perf_counter()
        if a.fake:
            now = time.time(); w = 60.0 + fake_power(d) / 0.9
            fake_wh[0] += w * (now - fake_wh[1]) / 3600.0; fake_wh[1] = now
            s = {"apower": w, "voltage": 120.0, "current": w / 120.0, "freq": 60.0, "aenergy": {"total": fake_wh[0]}}
        else:
            with urllib.request.urlopen(f"http://{ip}/rpc/Switch.GetStatus?id=0", timeout=timeout) as r: s = json.loads(r.read())
        return s, (time.perf_counter() - t) * 1000
    def shelly_loop():
        if not a.fake and not ip:
            log(f"no Shelly address in {a.shelly_json}: the wall is not logged"); return
        with open(os.path.join(d, f"shelly_{stamp}.csv"), "w") as f:
            f.write("unix_s,rtt_ms,apower_W,voltage_V,current_A,freq_Hz,aenergy_total_Wh,aenergy_minute_ts,temp_C\n")
            nxt = time.perf_counter()
            while not st["stop"]:
                try:
                    s, rtt = shelly_get(); u = time.time(); ae = s.get("aenergy") or {}
                    sh.append((u, float(s["apower"]), ae.get("total"), rtt)); st["sh_ok"] += 1
                    f.write(f"{u:.3f},{rtt:.1f},{s.get('apower')},{s.get('voltage')},{s.get('current')},{s.get('freq')},"
                            f"{ae.get('total')},{ae.get('minute_ts')},{(s.get('temperature') or {}).get('tC')}\n")
                except Exception:
                    st["sh_fail"] += 1; f.write(f"{time.time():.3f},,,,,,,,\n")
                f.flush(); nxt += 1.0
                dly = nxt - time.perf_counter()
                if dly > 0: time.sleep(dly)
                else: nxt = time.perf_counter()

    ths = [threading.Thread(target=pmd_loop, daemon=True), threading.Thread(target=shelly_loop, daemon=True)]
    for t in ths: t.start()
    log(f"started: port {a.port}, wire limit {a.wire_ma} mA, gap {a.gap_s} s, shelly {'fake' if a.fake else ('yes' if ip else 'NO')}")
    seen, answered = {}, set()
    with open(os.path.join(d, "meters.pid"), "w") as f: f.write(str(os.getpid()))
    def hb_loop():      # own thread: a slow Shelly answer at a mark must not stop the heartbeat or the gap check
        n, drv, drv_t = 0, None, None
        while not st["stop"]:
            now = time.perf_counter()
            if st["trip"] is None and now - st["ok"] > a.gap_s:
                trip("pmd", f"PMD2X gave no good frame for {a.gap_s} s ({st['frames']} frames, {st['bad']} bad reads so far)")
            n += 1
            try:
                with open(os.path.join(d, "meters.hb"), "w") as f: f.write(f"{n} {st['frames']} {time.time():.3f}")
            except Exception:
                pass
            try: x = open(os.path.join(d, "driver.hb")).read()
            except Exception: x = None
            if x and x != drv: drv, drv_t = x, now
            if drv_t is not None and now - drv_t > 60:      # the driver was here and is gone (killed): free COM3
                log("driver heartbeat stale for 60 s: ending"); st["stop"] = True
            time.sleep(0.25)
    threading.Thread(target=hb_loop, daemon=True).start()
    last_hb = 0.0

    def answer(mid, req):
        t = time.time(); out = {"id": mid, "t": t, "frames": st["frames"], "bad": st["bad"], "trip": st["trip"],
                                "shelly_ok": st["sh_ok"], "shelly_fail": st["sh_fail"]}
        out["shelly"] = None
        for attempt in (1, 2):                         # aenergy.total at the window end; two tries, never in parallel
            try:
                s, rtt = shelly_get(1.2)
                out["shelly"] = {"aenergy_wh": (s.get("aenergy") or {}).get("total"), "apower_w": s.get("apower"),
                                 "rtt_ms": round(rtt, 1), "lag_s": round(time.time() - t, 3)}
                out.pop("shelly_error", None); break
            except Exception as e:
                out["shelly_error"] = repr(e)[:120]
        seen[mid] = out
        a0 = seen.get(req.get("since") or "")
        if a0:
            t0 = a0["t"]; time.sleep(0.06)            # let the frame that covers the edge arrive
            near = [r for r in list(pmd) if t0 - 5 <= r[0] <= t + 5]; rows = [r for r in near if t0 <= r[0] <= t]
            ts = [t0] + [r[0] for r in rows] + [t]
            w = {"window_s": t - t0, "pmd_frames": len(rows), "pmd_bad": st["bad"] - a0["bad"],
                 "pmd_gap_max_s": round(max(y - x for x, y in zip(ts, ts[1:])), 3),
                 "wire_max_ma": max((r[2] for r in rows), default=None),
                 "pmd_ch_j": [None if not near else round(integral(near, t0, t, lambda r, k=k: r[1][k]) / 1000.0, 2) for k in range(16)],
                 "shelly_n": len([r for r in list(sh) if t0 <= r[0] <= t]), "shelly_fail": st["sh_fail"] - a0["shelly_fail"]}
            e = integral(list(sh), t0, t, lambda r: r[1])
            w["shelly_1hz_j"] = None if e is None else round(e, 1)
            s0, s1 = a0.get("shelly"), out.get("shelly")
            if s0 and s1 and s0["aenergy_wh"] is not None and s1["aenergy_wh"] is not None:
                w["shelly_aenergy_j"] = round((s1["aenergy_wh"] - s0["aenergy_wh"]) * 3600.0, 1)
            out["window"] = w
        tmp = os.path.join(marks, mid + ".tmp")
        with open(tmp, "w") as f: json.dump(out, f)
        os.replace(tmp, os.path.join(marks, mid + ".json"))

    while True:
        now = time.perf_counter()
        if now - last_hb >= 0.25:
            last_hb = now
            if st["stop"] or os.path.exists(os.path.join(d, "STOP")) or time.time() - born > a.max_hours * 3600: break
        try:
            names = [x for x in os.listdir(marks) if x.endswith(".req") and x[:-4] not in answered]
        except Exception:
            names = []
        for name in sorted(names):
            try:
                req = json.load(open(os.path.join(marks, name)))
            except Exception:
                continue                               # still being written: next round
            answered.add(name[:-4])
            try: answer(name[:-4], req)
            except Exception as e: log(f"mark {name}: {e!r}")
        time.sleep(0.01)
    st["stop"] = True
    for t in ths: t.join(3)
    try: os.remove(os.path.join(d, "meters.pid"))      # a pid file is left only by an unclean end
    except Exception: pass
    log(f"ended: {st['frames']} frames, {st['bad']} bad reads, shelly {st['sh_ok']} ok / {st['sh_fail']} failed, trip {st['trip']}")

if __name__ == "__main__":
    main()
