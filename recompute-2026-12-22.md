# E1 draft v0.1: sections 5.2 and 5.4 recomputed from the raw files (2026-12-22, task 0590)

Draft: `draft-v0.1.tex` (not edited). Map of sources: `draft-v0.1-numbers.md` (item 2 of its "to verify" list).
Script: `recompute-2026-12-22.py` (stdlib Python, read-only). Run on Ultron (WSL):
`python3 -I work/papers/e1-energy/recompute-2026-12-22.py --root /mnt/c/e1`, 15 s. Nothing on the GPU, nothing
written under `C:\e1`.

## What was checked and how

The 5-6 December reports say their numbers came from the session summaries. This check goes back to the per-sample
files and rebuilds every number in two layers, so a wrong number can be traced to the step that produced it:

- **Layer A, raw files to per-run energies.** For each of 208 runs (56 A/B, 30 controls, 75 controls2, 47 vLLM), the
  script reads the counter increment from the victim JSON (`e1_mJ − e0_mJ`). It integrates NVML power from
  `<run>_power.csv` (trapezoid), PMD2X channel 4 from `<run>_pmd.csv` (value held until the next frame, over the
  victim's `[pc_t0, pc_t1]`) and the Shelly from `<run>_shelly.csv` (trapezoid, linear at the edges), and counts
  output tokens from `<run>_load.csv`. These integrals are its own code, not the session's. The results are then
  compared with the session's `runs.csv`.
- **Layer B, per-run energies to the draft.** Each table cell and each number in the text of 5.2 and 5.4 is rebuilt
  from the layer-A values. The rule is the draft's: reference = PMD ch4 integral + a slot constant fitted on the
  no-aggressor runs of the same series and load (vLLM: of the same concurrency). Each result is compared with the
  draft value at the draft's rounding.

## Result

**Layer A:** all 208 runs reproduce `runs.csv` exactly: largest relative difference 1.2e-12 % (floating point).
The session tables were built from the data the meters recorded.

**Layer B:** 48 items checked; 46 match within rounding, 2 do not. All 30 table cells on the Windows side match:
the observer table's Windows column, the monitor table (9 cells with min…max, plus the three throughput cells) and
every number in 5.4. The two mismatches are in the text, not the tables:

1. **"and the wall reading does not change"** (5.2, Result). Under counter aggressors, the wall changes by
   −1.6…+3.9 W (≤ 0.9 %). It never falls, but at 100 Hz it rises by 2.4 W (full load) and 3.9 W (half load): this is
   the aggressor's own CPU work. Suggested wording: "the wall reading does not fall (it rises by up to 4 W at 100 Hz:
   the aggressor's CPU)".
2. **"At half load the loss per read is 0.8–1.5 J"** (5.2, The loss is per read). This range comes from the Linux
   report, which cannot be checked from Windows. On Windows at half load the recomputed loss is 1.87 / 1.04 / 0.79 J
   per read at 1 / 10 / 100 Hz, i.e. 0.8–1.9 J. The conclusion holds on both systems: the loss per read is smaller
   than at full load (1.6–2.4 J), so time is lost, not a fixed energy. Say which OS the range is for, or give both.

Matches with a caveat (worth a word in the draft or in the reply to reviewers):

- "∫NVML within 0.1 % (Windows)" and "PMD2X integral within 0.3 %" hold for **cell means** (max 0.09 % and 0.30 %).
  Single runs reach 0.23 % and 0.88 %. Write "cell means within…" or give the single-run range.
- "56 runs on Windows" includes the 6 recovery runs (120 s windows); the observer table rests on 50 cell runs.
  "None discarded" is true on Windows: no row has an error in any of the 161 Windows A/B and control runs.
- The Windows 20 Hz row (controls2) uses that series' slot constant, 4.09 W; the main series uses 4.06 W. Effect
  on the row: 0.03 W in 315 W, about 0.01 points. This is the mixing that `draft-v0.1-numbers.md` item 3 flags.
- Phase fold "from about 31.2 to 28.1 J": the mean of the first and last bin of each 20 ms step is 31.19 → 28.17 J.
  28.1 is the lowest bin (28.11). This is fine under "about".
- Update period 100.0 ms: the mean spacing of counter changes in each 1×100 Hz log is 100.0 ms in all 5 runs.
- "Aggressor's increment = victim's to 0.0 J in 25 runs": checked without clock alignment. In every one of the 35
  aggressor logs of the 25 runs, both of the victim's edge values (e0, e1) appear among the aggressor's own reads.
- vLLM: the first cell (concurrency 16, no monitor, rep 1, cold card) is 240.7 W against 249.6–250.3 W in the
  other four. It is inside the 248.0 W mean, the concurrency-16 slot constant and the throughput baseline. Without
  it (slot refitted on 4 runs: 5.9 W) the mean is 249.6 W, and J/token is 0.102 at the GPU and 0.154 at the wall
  (draft 0.153). The source report mentions it; the draft does not.
- Monitor runs: ∫NVML is −0.09…+0.32 % from the reference (the report says ±0.3 %; the draft does not state this).

## The Linux column

Not checked on 2026-12-22 (the files are on the PC's Ubuntu disk); recomputed on 2026-12-23, section "Linux (task
0591)" at the end. The 0.8–1.5 J of mismatch 2 above is confirmed there as the Linux half-load range.

## Layer A: raw files against `runs.csv`

| Series | Field | Runs | Largest relative difference, % | Run |
|---|---|---|---|---|
| ab_pmd (Windows A/B) | dE_J | 56 | 0.00e+00 | 56_cell_full_none_r1 |
| ab_pmd (Windows A/B) | nvml_J | 56 | 0.00e+00 | 56_cell_full_none_r1 |
| ab_pmd (Windows A/B) | pmd_J | 56 | 7.03e-13 | 07_cell_full_e10_r4 |
| ab_pmd (Windows A/B) | shelly_J | 56 | 0.00e+00 | 56_cell_full_none_r1 |
| ab_pmd/controls | dE_J | 30 | 0.00e+00 | 30_2x100_r5 |
| ab_pmd/controls | nvml_J | 30 | 0.00e+00 | 30_2x100_r5 |
| ab_pmd/controls | pmd_J | 30 | 6.24e-13 | 28_none_r3 |
| ab_pmd/controls | shelly_J | 30 | 0.00e+00 | 30_2x100_r5 |
| ab_pmd/controls2 | dE_J | 75 | 0.00e+00 | 75_e5_r1 |
| ab_pmd/controls2 | nvml_J | 75 | 0.00e+00 | 75_e5_r1 |
| ab_pmd/controls2 | pmd_J | 75 | 7.02e-13 | 69_e1_r5 |
| ab_pmd/controls2 | shelly_J | 75 | 0.00e+00 | 75_e5_r1 |
| infer (vLLM) | dE_J | 47 | 0.00e+00 | 99_idle_noserver_c0_none_r1 |
| infer (vLLM) | nvml_J | 47 | 0.00e+00 | 99_idle_noserver_c0_none_r1 |
| infer (vLLM) | pmd_J | 47 | 1.22e-12 | 00_idle_server_c0_none_r1 |
| infer (vLLM) | shelly_J | 47 | 0.00e+00 | 99_idle_noserver_c0_none_r1 |
| infer (vLLM) | tokens_resp | 45 | 0.00e+00 | 45_cell_c64_e10_r5 |


## Layer B: every number of 5.2 (Windows) and 5.4

"Raw files" names the files each value was rebuilt from (layer A); all paths are under `C:\e1\`.

| Section | Item | Draft | Recomputed | Match | Raw files | Note |
|---|---|---|---|---|---|---|
| 5.2 design | Windows main runs, none discarded | 56 runs, none discarded | 56 rows in runs.csv (50 cells + 6 recovery), 0 with error | yes | C:\e1\ab_pmd\runs.csv | 56 includes the 6 recovery runs (120 s windows); the observer table itself rests on 50 cell runs |
| 5.2 design | slot constant, Windows full / half (W) | 4.06 / 4.79 | 4.06 / 4.79 | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv | per-load fit on no-aggressor cells; source report, not printed in the draft |
| 5.2 Table observer, Windows | none | 0.00 (-0.09…+0.05) | 0.00 (-0.09…0.05) | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv |  |
| 5.2 Table observer, Windows | counter 1 Hz | -0.60 (-0.96…-0.11) | -0.60 (-0.96…-0.11) | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv |  |
| 5.2 Table observer, Windows | counter 10 Hz | -6.44 (-9.72…-3.92) | -6.44 (-9.72…-3.92) | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv |  |
| 5.2 Table observer, Windows | counter 100 Hz | -57.21 (-67.76…-44.32) | -57.21 (-67.76…-44.32) | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv |  |
| 5.2 Table observer, Windows | GetPowerUsage 1 kHz | +0.06 | 0.06 | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv |  |
| 5.2 text | ∫NVML within 0.1% of reference (Windows) | within 0.1% | cell means max abs 0.09%; single runs max abs 0.23% | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv | holds for cell means; single runs reach the value shown |
| 5.2 text | PMD2X integral within 0.3% (vs the no-aggressor cell) | within 0.3% | cell means max abs 0.30%; single runs max abs 0.88% | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv | holds for cell means (half, 100 Hz: +0.30); single runs reach the value shown |
| 5.2 text | wall reading does not change (counter aggressors) | does not change | full 1 Hz -1.6 W; full 10 Hz -1.0 W; full 100 Hz +2.4 W; half 1 Hz -1.4 W; half 10 Hz +0.4 W; half 100 Hz +3.9 W | **NO** | C:\e1\ab_pmd\raw\*_shelly.csv | it does not fall; at 100 Hz the wall rises by the aggressor's own CPU work |
| 5.2 text | GetPowerUsage 1 kHz adds 18–20 W at the wall (full / half) | 18 / 20 | 18 / 20 | yes | C:\e1\ab_pmd\raw\*_shelly.csv |  |
| 5.2 text | GetPowerUsage 1 kHz leaves the counter within 0.15% | within 0.15% | max abs 0.148% over 10 runs | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv |  |
| 5.2 text | recovery, full load: first / second half (%) | -54.3 / +0.01 | -54.3 / 0.01 | yes | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv (recovery runs, victim mid-read) |  |
| 5.2 text | half load: loss per read 0.8–1.5 J | 0.8–1.5 J | Windows half load: 1.87 / 1.04 / 0.79 J at 1 / 10 / 100 Hz | **NO** | C:\e1\ab_pmd\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv | the draft range is the Linux report's (not reachable here); Windows half load gives 0.8–1.9 J |
| 5.2 design | slot constant, controls series 1 (W) | 4.08 | 4.08 | yes | C:\e1\ab_pmd\controls\raw\ |  |
| 5.2 text | 2×50 Hz / 1×100 Hz / 1×100 Hz from WSL2 (%) | -49.3 / -51.6 / -50.5 | -49.3 / -51.6 / -50.5 | yes | C:\e1\ab_pmd\controls\raw\ |  |
| 5.2 text | aggressor's increment = victim's to 0.0 J in all 25 Windows control runs | 25 of 25 | 25 of 25 runs (35 aggressor logs): the victim's e0 and e1 values both occur in every aggressor's own read log, so the aggressor's increment over the window is identical | yes | C:\e1\ab_pmd\controls\raw\*_agg*.csv |  |
| 5.2 text | counter update period (ms), 1×100 Hz logs, mean per run (min…max) | 100.0 (100.0…100.0) | 100.0 (100.0…100.0) | yes | C:\e1\ab_pmd\controls\raw\*_1x100_*_agg1.csv | mean spacing of value changes over the whole log; a 10 ms reader sees each change up to 10 ms late, but the mean over ~600 changes is not biased by that |
| 5.2 design | control runs on Windows | 105 | 30 + 75 = 105; 0 with error | yes | controls\runs.csv, controls2\runs.csv |  |
| 5.2 design | slot constant, controls series 2 (W) | 4.09 | 4.09 | yes | C:\e1\ab_pmd\controls2\raw\ |  |
| 5.2 Table observer, Windows | counter 20 Hz (controls2) | -11.29 (-16.23…-8.12) | -11.29 (-16.23…-8.12) | yes | C:\e1\ab_pmd\controls2\raw\ |  |
| 5.2 text | GetTemperature / GetUtilizationRates at 100 Hz (%) | +0.02 / +0.04 | 0.02 / 0.04 | yes | C:\e1\ab_pmd\controls2\raw\ |  |
| 5.2 text | 1 Hz paired difference, points (mean, 95% CI), n=20 | -0.62 (-0.79…-0.45) | -0.62 (-0.79…-0.45) | yes | C:\e1\ab_pmd\controls2\raw\ |  |
| 5.2 text | 1 Hz pairs negative | 20 of 20 | 20 of 20 | yes | C:\e1\ab_pmd\controls2\raw\ |  |
| 5.2 text | loss per read, Windows full load, 1–100 Hz: range of cell means (J) | 1.6 / 2.4 | 1.6 / 2.4 | yes | C:\e1\ab_pmd\controls2\raw\ and C:\e1\ab_pmd\controls\raw\ | per cell: e1 1.95 J / 6.2 ms, e2 1.69 J / 5.4 ms, e5 2.36 J / 7.5 ms, e9.9 1.89 J / 6.0 ms, e10 1.86 J / 5.9 ms, e20 1.78 J / 5.6 ms, 1x50 2.41 J / 7.7 ms, 1x100 1.63 J / 5.2 ms |
| 5.2 text | same in ms of energy (draft: 'about 6 ms'), mean over cells | 6 | 6 | yes | C:\e1\ab_pmd\controls2\raw\ and C:\e1\ab_pmd\controls\raw\ | range 5.2–7.7 ms |
| 5.2 text | phase fold at 9.9 Hz: 'falling from about 31.2 to 28.1 J within the step' | 31.2 → 28.1 | 31.19 → 28.17 (mean of the 5 first / last bins of each step) | yes | C:\e1\ab_pmd\controls2\raw\*_e9.9_*_agg1.csv | bin means range 28.11…31.32 J; start bins 31.32, 31.15, 31.15, 31.17, 31.17; end bins 28.11, 28.14, 28.17, 28.17, 28.24. Draft 28.1 = lowest bin; 'about' covers 0.1 J |
| 5.2/5.4 | vLLM runs: 45 cells, all valid | 45, all valid | 45 cells, 0 with error | yes | C:\e1\infer\runs.csv |  |
| 5.4 | slot constant per concurrency 4 / 16 / 64 (W) | 6.9 / 6.1 / 5.0 | 6.9 / 6.1 / 5.0 | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv | fitted per concurrency on no-monitor cells; the draft calls it 'slot constant' |
| 5.2 Table monitor | concurrency 4, monitor 1 Hz | -0.95 (-1.77…-0.24) | -0.95 (-1.77…-0.24) | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.2 Table monitor | concurrency 4, monitor 10 Hz | -9.21 (-15.00…-2.29) | -9.21 (-15.00…-2.29) | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.2 Table monitor | concurrency 4, tokens/s change | ±0.3% | cell means abs 0.11%; single runs -0.29…+0.02% | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv | the draft value is the largest single-run deviation from the no-monitor mean |
| 5.2 Table monitor | concurrency 16, monitor 1 Hz | -0.89 (-1.58…-0.27) | -0.89 (-1.58…-0.27) | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.2 Table monitor | concurrency 16, monitor 10 Hz | -4.94 (-8.37…-2.69) | -4.94 (-8.37…-2.69) | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.2 Table monitor | concurrency 16, tokens/s change | ±0.4% | cell means abs 0.16%; single runs -0.36…+0.15% | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv | the draft value is the largest single-run deviation from the no-monitor mean |
| 5.2 Table monitor | concurrency 64, monitor 1 Hz | -0.55 (-0.90…-0.27) | -0.55 (-0.90…-0.27) | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.2 Table monitor | concurrency 64, monitor 10 Hz | -9.46 (-16.29…-2.73) | -9.46 (-16.29…-2.73) | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.2 Table monitor | concurrency 64, tokens/s change | ±0.6% | cell means abs 0.21%; single runs -0.15…+0.63% | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv | the draft value is the largest single-run deviation from the no-monitor mean |
| 5.2 text | vLLM: 'DC power stays within 1% and throughput within 0.6%' | DC ±1%, tokens/s ±0.6% | PMD single runs -0.69…+0.97%; tokens/s -0.36…+0.63% | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv | not in the draft: ∫NVML vs reference -0.09…+0.32% (source report says ±0.3%) |
| 5.4 | GPU power, cable + slot constant, conc 4 / 16 / 64 (W) | 214.6 / 248.0 / 296.4 | 214.6 / 248.0 / 296.4 | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.4 | wall power (W) | 333.6 / 373.3 / 431.1 | 333.6 / 373.3 / 431.1 | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.4 | GPU share of the wall (%) | 64.3 / 66.4 / 68.7 | 64.3 / 66.4 / 68.7 | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.4 | J/token at the wall | 0.452 / 0.153 / 0.079 | 0.452 / 0.153 / 0.079 | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.4 | J/token at the GPU | 0.291 / 0.102 / 0.055 | 0.291 / 0.102 / 0.055 | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.4 | wall / GPU J/token ratio, range | 1.45 / 1.55 | 1.45 / 1.55 | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv | per concurrency: 1.554, 1.505, 1.455 |
| 5.4 | fold between conc 4 and 64: GPU / wall | 5.3 / 5.7 | 5.3 / 5.7 | yes | C:\e1\infer\raw\*.json, *_power.csv, *_pmd.csv, *_shelly.csv, *_load.csv |  |
| 5.4 | idle wall: server up / no server (W) | 91.2 / 84.9 | 91.2 / 84.9 | yes | C:\e1\infer\raw\00_idle_* | one 60 s window each |
| 5.4 | idle server costs about 6 W at the wall | 6 | 6 | yes | C:\e1\infer\raw\00_idle_* |  |

48 items, 46 match, 2 do not.

## Linux (task 0591), 2026-12-23

Same script, Linux branch: `python3 -I recompute-2026-12-22.py --linux ~/e1-linux/ab_pmd_linux` on Ultron (WSL). The
Windows part of its output is byte for byte what it was. The PC was not booted into Ubuntu: its disk was mounted from
WSL read-only (`ro,noload`), `~/e1/ab_pmd_linux` copied to `~/e1-linux/` in WSL, compared with `diff -r` (identical),
and the disk detached.

The format differs from Windows: no `runs.csv`, one PMD2X and one Shelly log for the whole session, `.npy` arrays per
run, one clock for all (CLOCK_MONOTONIC_RAW). Layer A compares with the session's `<run>_result.json`. The
reference is the same: PMD ch4 integral + a slot constant fitted on the no-reader runs of the same load.

**Result.** All 60 runs reproduce (largest relative difference 4e-14 %). All six Linux rows of the observer table
match, as do the run count, the slot constants, "within 0.4 %" for ∫NVML and both joule ranges per read. Three
sentences do not hold for Linux as written:

1. **"the cable integral changes by at most 0.3 % between cells"** (v0.1 and v0.5 name no OS). Linux full load:
   at most 0.33 %. Linux half load: +2.9 % at 1 Hz, +1.1 % at 10 Hz, +10.8 % at 100 Hz, +11.3 % with GetPowerUsage at
   1 kHz. There the card drew more; the half load itself moves 9.3–10.0 kJ between runs with no reader. The
   observer table is not affected: it is full load, and each run is compared with its own cable integral.
   Suggested: "at full load … by at most 0.3 % between cells on both systems", and the Linux half load in the limits.
2. **"the wall … rises by up to 4 W at 100 Hz"** (v0.5). True at full load on Linux (+4.0 W); at half load +25.5 W,
   for the same reason as 1. Suggested: add "at full load" for Linux. The "18–20 W" of GetPowerUsage at 1 kHz is
   Windows only: Linux is +22.2 W at full load.
3. **"about 8–10 ms" per read** (v0.1; not in v0.5). Cell means are 7.8–10.9 ms: write "about 8–11 ms".

Also: "read counts were not logged" (v0.5, about the first series) is not true of Linux: every aggressor read is in
`raw/*_aggr.npy`, and the joules per read here are per logged read. The victim's and the aggressor's increments at 100 Hz
agree to 0.000 J in all 10 runs, so "both readers see the same loss" can cite Linux too.

### Linux, layer A: raw files against `<run>_result.json`

| Series | Field | Runs | Largest relative difference, % | Run |
|---|---|---|---|---|
| ab_pmd_linux | dE | 60 | 0.00e+00 | half_p1000_r5 |
| ab_pmd_linux | nvml | 60 | 3.53e-14 | half_e1_r1 |
| ab_pmd_linux | pmd | 60 | 1.94e-14 | full_e10_r2 |
| ab_pmd_linux | shelly | 60 | 2.76e-14 | full_e1_r5 |
| ab_pmd_linux | reads_win | 50 | 0.00e+00 | half_p1000_r5 |

### Linux, layer B: draft numbers

"Raw files" are under `ab_pmd_linux/`.

| Section | Item | Draft | Recomputed | Match | Raw files | Note |
|---|---|---|---|---|---|---|
| 5.2 design | Linux runs | 60 (12 cells of 5), all kept | 60 runs in 12 cells, 60 planned in order.json, 0 planned but missing | yes | raw/order.json, raw/*_victim.json | unreadable meter lines: PMD 0, Shelly 0 |
| 5.2 design | one aborted earlier launch, kept apart | discarded, not in the results | 5 runs in raw_aborted_stdout_bug/ (full_e1_r1, full_p1000_r1, half_e10_r1, half_e1_r1, half_p1000_r1) | yes | raw_aborted_stdout_bug/, run_aborted.log | the report says the load hung; none of its files is read here |
| 5.2 design | slot constant, Linux full / half (W) | 4.04 / 3.95 | 4.04 / 3.95 | yes | raw/*_victim.json, pmd.csv | from the source report; the reference of every row below uses it |
| 5.2 Table observer, Linux | none | 0.00 (-0.09…+0.09) | 0.00 (-0.09…0.09) | yes | raw/*_victim.json, pmd.csv |  |
| 5.2 Table observer, Linux | counter 1 Hz | -0.94 (-1.46…-0.31) | -0.94 (-1.46…-0.31) | yes | raw/*_victim.json, pmd.csv |  |
| 5.2 Table observer, Linux | counter 10 Hz | -7.81 (-11.73…-1.44) | -7.81 (-11.73…-1.44) | yes | raw/*_victim.json, pmd.csv |  |
| 5.2 Table observer, Linux | counter 20 Hz | -21.86 (-27.03…-14.61) | -21.86 (-27.03…-14.61) | yes | raw/*_victim.json, pmd.csv |  |
| 5.2 Table observer, Linux | counter 100 Hz | -82.66 (-88.29…-71.42) | -82.66 (-88.29…-71.42) | yes | raw/*_victim.json, pmd.csv |  |
| 5.2 Table observer, Linux | GetPowerUsage 1 kHz | -0.04 (-0.09…+0.03) | -0.04 (-0.09…0.03) | yes | raw/*_victim.json, pmd.csv |  |
| 5.2 text | ∫NVML within 0.4% of reference (Linux) | within 0.4% | cell means max abs 0.19%; single runs max abs 0.37% (half_e1_r5) | yes | raw/*_vpower.npy, pmd.csv |  |
| 5.2 text | PMD2X integral within 0.3% of the no-reader cell: does it hold on Linux? | within 0.3% (written without an OS) | full load e1 +0.02%, e10 +0.15%, e100 +0.33%, e20 +0.04%, e9.9 +0.09%, p1000 +0.26%; half load e1 +2.85%, e10 +1.13%, e100 +10.83%, p1000 +11.32% | **NO** | raw/pmd.csv |  |
| 5.2 text (v0.5) | wall does not fall, rises by up to 4 W at 100 Hz: does it hold on Linux? | up to 4 W (written without an OS) | full e1 +0.1 W; full e10 +1.0 W; full e100 +4.0 W; full e20 +0.5 W; full e9.9 +0.5 W; full p1000 +22.2 W; half e1 +5.5 W; half e10 +2.8 W; half e100 +25.5 W; half p1000 +50.0 W | **NO** | raw/shelly.csv | full load holds; at half load the card itself draws more (cable row above) |
| 5.2 text | loss per read, Linux full load, range of cell means (J) | 2.5 / 3.5 | 2.5 / 3.5 | yes | raw/*_victim.json, pmd.csv, *_aggr.npy | e1 2.96 J / 9.4 ms, e10 2.47 J / 7.8 ms, e100 2.62 J / 8.3 ms, e20 3.46 J / 10.9 ms, e9.9 3.02 J / 9.5 ms; single runs 0.46…4.61 J |
| 5.2 text | same in ms of energy | 8 / 10 | 8 / 11 | **NO** | raw/*_victim.json, pmd.csv, *_aggr.npy | mean over the cells 9.2 ms |
| 5.2 text | loss per read, Linux half load, range of cell means (J) | 0.8 / 1.5 | 0.8 / 1.5 | yes | raw/*_victim.json, pmd.csv, *_aggr.npy | e1 0.77 J / 4.6 ms, e10 1.55 J / 9.5 ms, e100 1.27 J / 7.1 ms; single runs 0.38…2.21 J |
| source report | 100 Hz, full load: victim's / aggressor's increment (J) | 3301 / 3301 | 3301 / 3301 | yes | raw/full_e100_*_victim.json, *_aggr.npy | largest difference in one run: 0.000 J over the 10 runs at 100 Hz |
| source report | both of the victim's edge values occur among the aggressor's own reads | one counter for every reader | 15 of 15 runs at 20 and 100 Hz; 40 of 40 over all rates | yes | raw/*_victim.json, *_aggr.npy | edge values compared with the aggressor's whole log, not only its reads inside the window |
| limits | synthetic half load unstable on Linux | 9.3--10.0 kJ per window with no reader | PMD 9.3…10.0 kJ (mean 9.55); counter 9.6…10.2 kJ | yes | raw/half_none_*, pmd.csv |  |

18 items, 15 match, 3 do not.
