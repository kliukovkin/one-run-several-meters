# Per-sample files from the measurement PC

`recompute-2026-12-22.md` rebuilds the Windows numbers from two folders of the gaming PC (`C:\e1\`). Both were packed
on 2026-12-24 into `pc-raw/`:

- `ab_pmd.tar.gz`: the Windows A/B, with `controls/` and `controls2/`
- `infer.tar.gz`: the vLLM runs, with the idle windows (`raw/00_idle_*`)

Each holds everything of its folder (run tables, per-run JSON, the `_power`, `_pmd`, `_shelly`, `_load` and `_agg`
traces, scripts, logs, smoke runs) except `__pycache__` and the empty or heartbeat process flags (`.hb`, `.ready`,
`.stop`). The first list in this file named only part of the traces; the recompute also reads `_power.csv`, `_pmd.csv`
and `_load.csv`, so they are included.

Check: unpack both into one folder and run `recompute-2026-12-22.py --root <folder>`; on 2026-12-24 its output was
identical to the run on the original folders.
