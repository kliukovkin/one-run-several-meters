# E1 core grid on the RTX 5080 (protocol v1, section 5)

One call = one replicate of the core grid, resumable. Plan, queue and deviations: `../roadmap-updates.md` section 15.

| File | What it is |
|---|---|
| `grid.json` | The frozen grid: models with their Hugging Face revisions, concurrency and output levels, open-loop fractions, windows, safety limits, the reference cell. A change is a new `version`, said in the roadmap |
| `run_core.sh` | Entry for the queue: `--night N`, `--night N --only KEY`, `--calibrate`, `--fake`. Finds the pythons, refuses a busy card, second watchdog, resets clocks, pushes summaries |
| `core.py` | The driver: plan, engine launches, load, windows, safety stop, resume. Runs in WSL under the vLLM python |
| `meters.py` | PMD2X (COM3) and Shelly logger under the Windows python, one clock for both; answers window marks |
| `analyze.py`, `REPORT.md` | The verdicts of protocol sections 1 and 6 on `results/night*/cells.jsonl` (standard library; prints the tables of `REPORT.md`, `--json` writes every number to `results/analysis.json`); `tests/test_e1_core_analyze.py` |
| `download.sh` | Fetches the pinned snapshots, no GPU, no token; what cannot be fetched goes to `dropped.json` |
| `probe.sh`, `meters_smoke.sh` | Read-only looks at the PC, no GPU load: pythons, cache, ports; the logger with two marks and the three WSL clocks |
| `results/` | Pushed by the runs: `calib.json`, `dropped.json`, `night<N>/cells.jsonl`, `plan.json`, logs, 1 Hz NVML and Shelly |

On the PC everything is in `C:\e1\core\` (`/mnt/c/e1/core`): `calib.json`, `dropped.json`, `calib\`, `night1..3\`.
Raw PMD2X frames (`pmd_*.csv`, 20 polls a second, all 16 channels) stay there: too large for git.

## One replicate

46 cells with five live models: 30 closed-loop (5 models x {1, 16, max} parallel x output {128, 1024}, input 256),
6 open-loop (Qwen3-1.7B and Qwen3-8B-FP8 at 10/30/70% of their frozen saturation rate, output 256), the reference
cell three times (start, middle, end), 5 idle cells with the model loaded and 2 with no engine (300 s each).
`python3 core.py plan --night N` prints the order: model blocks shuffled per night, cells shuffled inside a block.
A cell: 8 s settle, 45 s warm-up, one 180 s window for every stream, drain. About 4-5 hours.

`max` = the largest number of 1,280-token requests the engine's KV cache holds, at most 64, from the first fit test
and frozen in `calib.json` (so it is the same in every replicate). A model whose KV cache is under 2 GiB, that does
not download (gated, no token) or does not load is dropped with a line in the log; GLM-4-9B-0414 is out from the
start (no AWQ build exists).

## Named cells again: `--night N --only KEY`

For a cell whose windows the exclusion rules left too few of (`llama-3.1-8b-fp8/c1/o128`, power-cap bit in replicates
1 and 2). `run_core.sh --night 4 --only llama-3.1-8b-fp8/c1/o128` (the option may be repeated) runs five cells in
about 26 minutes: no engine, the reference cell once (`sentinel-0`), the cell and its model's idle cell in the order
replicate 4 would have had them, no engine. `python3 core.py plan --night 4 --only KEY` prints it. The cells are the
replicate's own (same key, level, output, seed rule), and windows, safety stops, resume and the summaries push are
the same code; `plan.json` of such a night carries `"only": [keys]`.

- N is a night number not used before. One folder holds one plan: `--only` in a replicate's folder, a replicate or
  other names in a folder of named cells, and a key that is not a closed or open-loop cell of a live model all end
  with `REFUSED` and exit 2 before the meters start: `plan.json` and `cells.jsonl` are not touched, the refusal is
  a line in that folder's `run.log`.
- The named cells are measured only after the night's reference cell has a window: if it failed, the run ends with
  75 and the same command starts from it again, so the two stay next to each other.
- A whole replicate's plan is not touched by the option: `tests/test_e1_core.py` holds `build_plan` against the
  `plan.json` that replicates 1-3 wrote.
- `analyze.py` reads the mark: such a night counts only for its named cells (paired with that night's reference
  repeat), and they are tested if at least three usable windows exist. A window is never run again because of its
  bits: the rule and all windows are in `REPORT.md`.

## A row of `cells.jsonl`

`key`, `kind` (closed, open, idle, noengine, calib), model, `repo`, `revision`, `conc`, `output`, then for the window:
- NVML: `energy_j` (counter difference at the edges), `power_mean_w`, `sm_mhz_mean`, `temp_max_c`, `event_reasons_or`;
- load: `tokens` (by emission time inside the window), `tok_per_s`, latencies, `running_mean` / `kv_usage_mean`
  (achieved batch and KV use from the engine's metrics), `tok_hist_1s`;
- PMD2X on the Windows clock: `pmd16_j` (channel 4, the 16-pin), `slot_j` (channel 7), `pmd_ch_j` (all 16),
  `wire_max_ma`, `pmd_gap_max_s`; Shelly: `shelly_1hz_j` (integral of apower), `shelly_aenergy_j` (counter at the
  window ends);
- `r_a` = counter energy / (16-pin + slot) energy; `j_per_tok` (counter), `dc_j_per_tok`, `wall_j_per_tok`: energy
  over energy or over tokens between the same two instants, no clock in them;
- clocks: `win_window_s` (Windows, where the meters are), `window_s` (WSL CLOCK_MONOTONIC_RAW: tokens and latencies
  are timed by it), `window_wall_s` and `window_slewed_s` (WSL wall clock and CLOCK_MONOTONIC, both slewed by the
  host sync by 1-2%, used for nothing), `clock_ratio` = `win_window_s / window_s - 1` (0.0003 in the 20 s smoke).
  `tok_per_s` = tokens / Windows window;
- `flags`: request_errors, clock, pmd_dropout, shelly_dropout, throttle_or_cap, arrivals_dropped, no_meter_window,
  kv_short (this launch's KV cache is smaller than the cell's streams need). `throttle_or_cap` is any NVML
  clock-event bit except "GPU idle" (0x1) and "Reliability" (0x400): on this card 0x400 is set all the time, idle
  and loaded, on Ubuntu and on Windows; the raw value stays in `event_reasons_or`.
  A flag marks a cell for the exclusion rules of protocol section 6; nothing is removed at run time.

## Safety and what is not measured

A 12 V wire above 9.5 A, PMD2X silent for 5 s, the logger's heartbeat stale for 5 s or the GPU at 87 C for 3 s kills
the engine and ends the run. After a wire trip `C:\e1\core\TRIP_WIRE` blocks every later start until a person has
looked at the cable and removed the file. The SM clocks are reset at the start and on every exit; the power limit is
never changed. Under WSL there is no RAPL, no CPU temperature and no Xid log: the runs do not have them.

## Dry run and tests

`bash run_core.sh --fake` (any machine); `uv run --with pytest pytest -q tests/test_e1_core.py` from the repository
root. The fake uses the real second process and the real mark files; only the devices and the engine are simulated.
