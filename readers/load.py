"""Reader controls, the GPU load: bf16 matmul 8192x8192, the load of the 6 December runs.

usage: load.py full|half --ready FILE --stop FILE --hb FILE --out JSON [--fake DIR]

  full   back-to-back matmuls (synchronised every 10)
  half   bursts of matmuls 30-70 ms long with 30-70 ms sleeps between them, lengths drawn at random, so the load has
         no fixed period that could line up with a reader (6 December used a fixed 50/50 ms; its review asked for this)

Dead-man switch: the driver rewrites the heartbeat file twice a second; when its content has not changed for 5 s, or
the stop file appears, the load ends. The check uses this process's own clock only.
--fake: no torch; writes the simulated card's power (315 W full, 190 W half) to DIR/fake_power.txt."""
import argparse, json, os, random, time

def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("full", "half")); p.add_argument("--ready", required=True)
    p.add_argument("--stop", required=True); p.add_argument("--hb", required=True); p.add_argument("--out", required=True)
    p.add_argument("--fake", default=None); p.add_argument("--seed", type=int, default=1)
    a = p.parse_args()
    rng = random.Random(a.seed); pc = time.perf_counter
    if a.fake:
        with open(os.path.join(a.fake, "fake_power.txt"), "w") as f: f.write("315" if a.mode == "full" else "190")
        def burst(s): time.sleep(min(s, 0.05)); return 1
    else:
        import torch
        x = torch.randn(8192, 8192, device="cuda", dtype=torch.bfloat16); y = torch.randn_like(x); torch.cuda.synchronize()
        def burst(s):
            t = pc(); n = 0
            if s is None:
                for _ in range(10): z = x @ y
                torch.cuda.synchronize(); return 10
            while pc() - t < s:
                z = x @ y; torch.cuda.synchronize(); n += 1
            return n
    start = pc(); busy = 0.0; iters = 0; ready = False; hb, hb_t, looked = None, pc(), 0.0
    die = float(os.environ.get("E1_FAKE_LOAD_DIE_AFTER_S", "0")) if a.fake else 0.0      # dry run: a load that ends by itself
    while True:
        now = pc()
        if die and now - start > die: break
        if now - looked >= 0.25:
            looked = now
            if os.path.exists(a.stop): break
            try: v = open(a.hb).read()
            except Exception: v = hb
            if v != hb: hb, hb_t = v, now
            if now - hb_t > 5.0: break
        t = pc()
        if a.mode == "full": iters += burst(None if not a.fake else 0.05)
        else: iters += burst(rng.uniform(0.03, 0.07))
        busy += pc() - t
        if a.mode == "half": time.sleep(rng.uniform(0.03, 0.07))
        if not ready and pc() - start > 2.0:
            with open(a.ready, "w") as f: f.write(str(os.getpid()))
            ready = True
    total = pc() - start
    if a.fake:
        with open(os.path.join(a.fake, "fake_power.txt"), "w") as f: f.write("40")
    with open(a.out, "w") as f:
        json.dump({"mode": a.mode, "iters": iters, "total_s": total, "busy_s": busy, "duty": busy / total if total else None}, f)

if __name__ == "__main__":
    main()
