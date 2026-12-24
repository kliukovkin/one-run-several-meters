# E1 reader controls on the RTX 5080

The runs the review of draft v0.1 asks for before the reader-effect section can pass
(`../council-draft-v0.1-2026-12-22.md`; open list in `../draft-v0.3-changes.md`). Plan, cost and queue:
`../roadmap-updates.md` section 16. Verdicts go to `REPORT.md` (written by the analysis task, not by the driver).

Question: a process reads the NVML energy counter (`nvmlDeviceGetTotalEnergyConsumption`) only at the two ends of
its window and makes no other NVML call. Does its energy still come out short when someone else reads the counter,
by how much per read, and does it depend on the rate, the timing or the tool?

| File | What it is |
|---|---|
| `plan.json` | The frozen plan: modes, stages, repeats, windows, seed, safety limits, tool versions. A change is a new `version`, said in the roadmap |
| `run_readers.sh` | Entry for the queue: the run, `--smoke`, `--clocklock`, `--setup-tools`, `--fake`. Finds the pythons, refuses a busy card, pushes the summaries |
| `readers.py` | The driver (WSL, any python 3): order, processes, marks, safety, pause, resume, the summary table |
| `victim.py` | The reader under test: `ends` (two counter reads, nothing between), `poll20` (plus `GetPowerUsage` every 20 ms, the victim of 6 December), `self` (reads the counter itself at a rate) |
| `aggressor.py` | The second reader: periodic, jittered or Poisson reads of the counter; every read logged with its time, value and call duration |
| `tool_reader.py` | A real tool as the second reader at its defaults: two `nvidia-smi` loops, CodeCarbon, Zeus, DCGM |
| `load.py` | The matmul load of 6 December, full or half; half has random burst lengths |
| `nv.py` | NVML for these processes, and the simulated card of the dry run |
| `clocklock5.py` | Optional cell 5: five interleaved pairs unlocked / 2,475 MHz on the batch workload, on core's engine and meters |
| `results/` | Pushed by the runs: `run/`, `smoke/`, `clocklock5/` (`runs.jsonl` or `cells.jsonl`, `summary.md`, `plan.json`, logs, Shelly 1 Hz, `raw.tar.gz`), `tools.json` |

On the PC everything is in `C:\e1\readers\` (`/mnt/c/e1/readers`). Raw PMD2X frames (`pmd_*.csv`, 20 a second, 16
channels) stay there. `raw.tar.gz` in git holds every read of every second reader, the victims' own files and what
the tools reported, so the tables can be recomputed without the PC.

## The cells

One run = one 60 s window of the victim under a steady matmul load. Five blocks per stage; inside a block every mode
once, in random order, so drift over the session is spread over the modes. 135 runs, about 3.2 hours.

| Stage | Cell of the task | Modes | Runs |
|---|---|---|---|
| A, full load | 1 | `none`, `a10`, `a100`: victim `ends`, second reader at 0 / 10 / 100 Hz. `poll-none`, `poll-a10`, `poll-a100`: the same with the 6 December victim, as the contrast in one session | 35 (`none` twice per block) |
| A | 2 | `a7`, `a13`, `a37` (periodic, off the 100 ms and 20 ms grids), `j10`, `j100` (gaps uniform 0.5-1.5 periods), `p10` (Poisson) | 30 |
| A | 3 | `self10`, `self100`: one process reads the counter itself, energy = last read minus first (the single-reader case of Dauner et al.) | 10 |
| B, full load | 4 | `none` (twice), `smi-l1`, `smi-q100`, `smi-once`, `codecarbon`, `zeus`, `dcgm` | 40 |
| C, half load | 1 | `none` (twice), `a10`, `a100`, victim `ends` | 20 |

Tools, exactly: `nvidia-smi -l 1`; `nvidia-smi --query-gpu=timestamp,power.draw,utilization.gpu,temperature.gpu
--format=csv -lms 100`; `smi-once`: a new `nvidia-smi --query-gpu=memory.used,utilization.gpu` process every second
from WSL (the queue runner's own status query, which it makes about every 10 minutes, here 60 times as often);
CodeCarbon 3.3.3 `OfflineEmissionsTracker(country_iso_code="USA")`, all else default: the counter every 15 s and
NVML utilisation every second (the online tracker differs only by a location lookup of the machine's address,
which we do not send); Zeus 0.17.0 `ZeusMonitor` with 10 s windows back to back and `sync_execution=False` (no
torch, no CUDA context of its own); DCGM host engine watching fields 155 and 156 every 30 s (`dcgm-exporter` if
present, else `dcgmi dmon`). A tool that is not on the PC is a `skipped` row with the reason; a tool that ran
without reading the card (no GPU energy in its own report, no output) is a `failed` row. Either is reported as not
measured, never as "no effect". At defaults CodeCarbon and DCGM read the counter 2-4 times in a 60 s window and
Zeus as scripted about 12 times: at 2 J a read that is 8-24 J in 18,900 J, at or under what five runs resolve (the
table prints that limit from the spread of the `none` runs). These rows are upper bounds, not effect sizes.

## A row of `runs.jsonl`

`key` (stage/block/mode), `id` (names the raw files), `victim`, `reader` (the mode's second reader), `seed`, then:
- window: `t0`, `t1` (Windows wall clock at the two counter reads), `window_s` (the victim's `perf_counter`),
  `win_window_s` (between the two marks as meters.py saw them), `edge_call_us` (how long each end read took);
- counter: `e0_mj`, `e1_mj`, `de_j`, `counter_w`;
- reference: `pmd16_j` (channel 4), `slot_j` (channel 7), `dc_j` = their sum, `dc_win_j` = `dc_j` scaled from the
  marks' window to the victim's (the marks lag the reads by a few ms), `pmd_ch_j` (all 16), `pmd_frames`,
  `pmd_gap_max_s`, `wire_max_ma`; wall: `shelly_1hz_j`, `shelly_aenergy_j`, `wall_w`;
- `r_a` = `de_j / dc_win_j`. The table compares it with the same stage's `none` runs; nothing is fitted;
- outside the window, before the first read and after the last: `sm_mhz`, `temp_c`, `power_w` (two values each);
- `extra_reads`: counter reads inside the window besides the victim's two: counted from the second reader's log, and
  for a self-reading victim the victim's own count (rows written before 2026-12-23 hold it 0-2 short; the summary
  takes `reader_log.reads_total - 2` for them, `reads_of`); `reader_log`:
  `reads_in_window`, `hz_in_window`, gaps, `dur_us_p50_p95_max`, `repeat_share` (reads that returned the same value),
  `inc_mj_p5_p50_p95` (steps of the counter as the reader saw them), `neg_incs`, `reader_de_j` over `reader_span_s`.
  In a `self` row `reader_log` covers the victim's own two end reads too: `reads_in_window` = `extra_reads` + 2,
  `hz_in_window` = (reads between + 2) / window (rows written before task 0705 landed, 2026-12-23, lack none, one
  or both end reads at random: the log's times have six decimals, the window's ends are whole floats);
- `poll20` only: `nvml_power_j` (trapezoid of `GetPowerUsage`, scaled to the window), `power_n`, `power_dt_max_ms`;
- tools: `tool` (version, what the tool itself reported);
- `wsl_smi_seen`: how many of the driver's ten looks a second found an `nvidia-smi` process in WSL while the window
  was open (the queue runner's status query, another task);
- `flags`: no_meter_window, pmd_dropout, reader_partial (the run has no usable reference: it is written as
  `dropped` and shot again), shelly_dropout, clock, sm_clock_moved, wsl_nvidia_smi_in_window (kept; the analysis
  looks at them). A run with `dropped` (also: a game appeared), `failed` or `skipped` is not counted as measured;
  dropped and failed runs are shot once more at the end of their block.

`summary.md` (also `readers.py summary --runs FILE`): per stage and mode the deviation of counter/DC from the
`none` runs of the same block, reads in the window, achieved rate, joules missing per read (for the polling victim
against `poll-none`, so its own polling is not booked to the second reader), call duration, DC and wall power, and
per stage the spread of the baseline with the smallest deviation five runs can resolve.

## What the driver itself does to the card

Nothing while a window is open. The driver and the wrapper hold no NVML handle; `nvidia-smi` is called to reset the
clocks at the start and the end and, between runs, to look for a game. The victim reads clock, temperature and
power once before its first counter read and once after its last. Not under our control: the queue runner starts
`nvidia-smi --query-gpu=memory.used,utilization.gpu` when it writes its status, about every 10 minutes, so in a
3-hour session some twenty windows of any mode see one. Each such window is marked (`wsl_smi_seen`), and
`smi-once` measures what sixty of these calls in one window do. The victim's own second read costs what any read costs: about
2 J in 18,900 J.

## Safety, pause, resume

A 12 V wire above 9.5 A, PMD2X silent for 5 s or the logger's heartbeat stale for 5 s stops the load at once and
ends the run (exit 5 or 6); `TRIP_WIRE` is left in `C:\e1\readers\` and `C:\e1\core\` and blocks both drivers until a
person has looked at the cable. 87 C at a window end ends the run (exit 7): with no NVML sampler the temperature is
read every 75 s, and the card's own limit is the protection between. The load ends by itself 5 s after the driver
stops writing its heartbeat, every second reader after its time limit.

Games: `C:\e1\core\pause.bat` and `resume.bat`, the same files as for the core grid. The PAUSE file is looked at
twice a second; a GPU process that was not on the card at the start is looked for between runs (a look during a
window would be an NVML client). The load stops, the open run is not written, and the run after a game that started
unannounced is written as `dropped` and shot again. Pauses are in `pauses.log`.

A window over a dead load is never written: the load is checked before the run, before the window and at its end,
and started again. Three failed runs in a row, three dead loads, or a stage without a usable `none` end with exit 4:
nothing to analyse, and the queue does not call that done.

Finished runs are lines of `runs.jsonl`; the same command goes on (exit 75 = runs left).

## Dry run and tests

`bash run_readers.sh --fake` (any machine, 2 minutes; `--fake --clocklock` for cell 5);
`uv run --with pytest pytest -q tests/test_e1_readers.py` from the repository root. Every process is the real one;
the card is `nv.py`'s: one counter for all processes that loses 1.9 J per read. A green run therefore also shows
that the table gets 1.9 J per read back from the logs.

Not covered by the dry run: the Windows python started from WSL, files through `/mnt/c`, `taskkill`, the real
tools. All of it ran on the PC on 2026-12-23 (task 0684): two smokes, exit 0 both, 23 measured rows each and DCGM
skipped, no failed or dropped run, the load never ended by itself; a stuck Windows python was ended by its pid with
`readers.taskkill`. The two smokes are `results/smoke-1/` and `results/smoke/`: 10 s windows, one run per mode, so
they show that the path works and nothing about effect sizes.

Clocks: the WSL wall clock is not the Windows one (0.7 s behind on 2026-12-23, and it stepped back 2 s inside one
run). Windows, marks and read counts use the Windows processes' clocks only. The times of `smi-once` calls and
`wsl_smi_seen` are WSL times: against a window they are good to about 2 s, so a count of those calls inside a
window is known to one or two calls.
