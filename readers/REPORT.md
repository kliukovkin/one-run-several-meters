# E1 reader controls on the RTX 5080: what cells 1-4 say

Task 0687, 2026-12-23. Runs: task 0685, 2026-12-23 01:57-04:47 PT, Windows host, driver 621.24, plan version 1
(`results/run/`). Rule: `../roadmap-updates.md` section 16, fixed before the data. Modes and fields: `README.md`.

## Answer

A process that reads the energy counter only at the two ends of its window, and makes no other NVML call, loses
energy whenever anything reads the counter between its two reads. All twelve modes with such reads "lose" by the
rule, at full and at half load; no real tool at its defaults does.

What changes in the draft (v0.3, section 5.2), the points against its wording first (2 and 3):

1. **The `GetPowerUsage` confound falls.** The end-only victim loses as the polling victim does (100 Hz: -54.4%
   against -51.3%). Caveat (a) of the draft and the sentence "holds for a victim that also samples power every
   20 ms" go.
2. **One process polling itself loses the same per read as two processes** (100 Hz: 1.74 J against 1.73 J per
   read). On this card the cross-process loss is the single-reader under-read of Dauner et al. seen from another
   process, not a second effect. What remains ours: it lands on a reader that only reads the ends, and it is
   measured against DC power at the card.
3. **The loss per read is not one number.** With a random phase it is 2.2-2.4 J per read from 7 to 37 Hz and
   1.7 J at 100 Hz, at 315 W. The draft's "1.6-2.4 J from 1 to 100 Hz" is consistent with this difference plus the phase.
4. **The wide spread at 10 and 100 Hz was the phase.** A periodic reader at a multiple of the counter's 100 ms
   update keeps one phase for the whole window: 1.15-4.55 J per read at periodic 10 Hz, 2.23-2.41 J when the gaps
   are jittered. The draft's guess (b) is now measured.
5. **The tools at defaults: nothing resolved**, as the draft estimated, now measured for two `nvidia-smi` loops,
   the runner's own query, CodeCarbon and Zeus. DCGM is not measured.

## How the numbers were made and checked

- `python3 readers.py summary --runs results/run/runs.jsonl` gives a file identical, byte for byte, to
  `results/run/summary.md` (checked twice: against the file the run pushed, and again after the read-count fix
  of task 0700 landed and the summary was written again at 05:12 PT). Every `dev`, read count, rate, J/read and call time below is from
  it. `dev` there is against the `none` runs of the same block. The rule speaks of the `none` runs of the same
  stage, so the rule's two tests were run on the stage's ratios; the stage-relative means equal the block-relative
  ones to 0.01 points and the ranges move by at most 0.2 points.
- 135 rows: 130 measured, 5 skipped (DCGM). No run failed, none was dropped, none was shot again, no pause, no
  safety stop (`run.log.txt`: `COMPLETE: 135 runs`; `meters.log`: 201,740 frames, 0 bad reads, Shelly 10,146 ok,
  0 failed, trip None). Windows 59.980-60.003 s; PMD2X 1,192-1,195 frames a window, longest gap 0.061 s; wire at
  most 5.00 A; card 54-72 C.
- Checked by hand from `raw.tar.gz` (the second reader's log and the victim's own file):

| Run | Reads with `pc0 <= pc_s <= pc1` | `(e1 - e0) / 1000`, J | 16-pin + slot, J; scaled to the window, J | counter / DC |
|---|---|---|---|---|
| A/b1/a10 (r0007) | 600 of 668 logged; row: 600 | 16,468.495; row: 16,468.495 | 18,675.37 + 115.79 = 18,791.16; 18,792.23; row: the same | 0.87635; row: the same |
| A/b3/j10 (r0034) | 596 of 665; row: 596 | 17,580.329; row: the same | 18,844.32; 18,843.53; row: the same | 0.93296; row: the same |
| A/b2/self100 (r0024) | 6,000 of 6,001 rows of its own log (the two ends and 5,999 between; one end falls outside by rounding); row: 6,000, booked 5,998, right 5,999 | 11,097.097; row: the same | 19,027.46; 19,025.92; row: the same | 0.58326; row: the same |

  Three more (A/b4/poll-a100, C/b3/a100, B/b2/none) agree in the same way. The reader's own counter difference
  over its reads in the window and the call-time percentiles also reproduce.
- **The DC energy again from the PMD2X frames, on the PC** (`raw.tar.gz` has no frames; task
  0724-ultron-e1-readers-pmd-recheck, 05:18 PT, `pmd_recheck.py`: channels 4 + 7 of all 201,740 frames, cut by
  the victim's own wall stamps instead of the marks, sorted, trapezoid). 129 windows integrated: the difference
  from the row's `dc_win_j` has a median of 0.0000% and is at most +0.0020% (C/b4/none); no run is above 0.05%.
  The three rows above: r0007 18,792.24 J for 18,792.23; r0034 18,843.51 for 18,843.53; r0024 19,025.93 for
  19,025.92. Not judged: C/b3/a100, the window with the clock step, which wall stamps cannot cut. Also in the
  rows: the six 12 V wire channels sum to the 16-pin channel within 0.013%, and wall energy / DC energy is
  1.349-1.363 in the five full-load runs checked, whatever the counter says.
- The read count of a self-reading victim: the code the run used booked one or two reads short (597-598 and
  5,998-5,999; task 0700). The fix landed while this report was written, and `summary.md` now has 599 and 5,999
  reads in every run, the count of `reader_log.reads_total - 2`. Cell 3 uses it: `self10` 1.83 J per read (1.84
  before the fix), `self100` 1.74 (unchanged).
- What else the drop could be (skill check-the-number). A raised reference: no; DC power is the same in every
  mode (314.1-315.9 W mode means in stage A) and the wall does not fall, it rises by 2-4 W at 100 Hz (424.4 W
  without a reader, 426.9-428.7 W with one). Reads that did not happen: every read is in the log with its time;
  periodic counts are exact (600 and 6,000 for the end-only victim). A second counter: the reader's own increment per second over its
  in-window reads is 0.9995-1.0004 of the victim's as mode means (single runs 0.9989-1.0013); the counter never
  stepped back (0 negative steps in 70 logs). A dead load: checked before, during and after each run by the driver; DC says the same.

## Cell 1: end-only victim against the polling victim

Reference, full load (stage A): counter / DC = 1.00913 over ten `none` runs (1.00754..1.01077, range 0.32%,
sd 0.107% = 20.2 J a window). "Loses" needs every run below 1.00754 and a mean more than 0.64% from the baseline.
Half load (stage C): 1.01722 (1.00981..1.02877, range 1.86%, sd 0.673% = 76.7 J); threshold 3.73%.

| Load | Second reader | End-only victim, dev % (min..max) | J per read | Polling victim (`GetPowerUsage` every 20 ms), dev % | J per read | Its `GetPowerUsage` integral, dev % |
|---|---|---|---|---|---|---|
| full, 315 W | none | 0.00 (-0.10..0.10), n=10 | - | -0.03 (-0.16..0.04) | - | -0.01 (-0.03..0.03) |
| full | 10 Hz periodic | -11.30 (-14.26..-3.54) | 3.59 (1.15..4.55) | -6.36 (-11.42..-3.23) | 2.01 (0.99..3.64) | -0.03 (-0.07..0.04) |
| full | 100 Hz periodic | -54.36 (-64.82..-44.62) | 1.73 (1.43..2.06) | -51.28 (-66.46..-42.63) | 1.63 (1.35..2.10) | -0.03 (-0.14..0.03) |
| half, 190 W | none | 0.00 (-0.93..0.93), n=10 | - | not run | | |
| half | 10 Hz periodic | -5.01 (-11.31..-1.15) | 0.96 (0.31..2.13) | not run | | |
| half | 100 Hz periodic | -37.16 (-45.31..-31.86) | 0.71 (0.61..0.87) | not run | | |

The half-load 100 Hz row holds one run whose reference is less sure (r0135, flag `clock`, see "Runs left out"):
-38.49% without it.

n=5 per mode with a reader; reads in the window 599-600 and 5,998-6,001 (achieved 9.99-10.00 and 100.00 Hz).

- By the rule all six modes with a second reader lose: every run is below every `none` run of its stage, and the
  means are 10 to 85 times the threshold at full load and 1.3 to 10 times at half load. The nearest case is half
  load at 10 Hz: its least affected run is 1.64% under the stage mean, the lowest `none` run 0.73% under.
- The polling victim without a second reader does not lose: -0.03%, inside the 0.117% that five runs resolve in
  this stage. Its own 3,000 `GetPowerUsage` calls a window do not lower its counter.
- The two victims do not differ beyond the spread. At 100 Hz: 1.73 against 1.63 J per read, each with a
  run-to-run range of 0.6-0.75 J. At 10 Hz both readers are periodic and phase-locked (cell 2), ranges
  1.15..4.55 and 0.99..3.64.
- The polling victim repeats 6 December on the measured slot feed: -6.36% and -51.28% here, -6.44% and -57.21%
  there (ranges overlap).
- The integral of `GetPowerUsage` stays within 0.15% of the reference in every run, with a reader at 100 Hz too.

**Verdict.** The confound falls. A victim that makes two counter reads and nothing else loses 11% at 10 Hz and
54% at 100 Hz at full load, and 5% and 37% at half load. Whether the victim's own polling changes the size is not
resolved (0.10 J per read at 100 Hz, inside the spread).

## Cell 2: rates off the grid, jittered and Poisson

Stage A, full load, end-only victim, n=5 per mode. Reads are counted in the log inside the window.

| Reader | Reads in window (min..max) | Achieved Hz | Call time, us: p50 / p95 / longest | dev % (min..max) | J per read (min..max) | sd of J per read over 5 runs | Same value as the read before |
|---|---|---|---|---|---|---|---|
| 7 Hz periodic | 420..420 | 7.00 | 297 / 1,075 / 2,612 | -5.14 (-5.50..-4.51) | 2.33 (2.08..2.46) | 0.15 | 0% |
| 10 Hz periodic | 600..600 | 10.00 | 292 / 352 / 864 | -11.30 (-14.26..-3.54) | 3.59 (1.15..4.55) | 1.40 | 0% |
| 10 Hz jittered | 593..612 | 10.03 | 286 / 1,164 / 3,179 | -7.36 (-7.63..-7.06) | 2.33 (2.23..2.41) | 0.08 | 13% |
| 10 Hz Poisson | 568..602 | 9.74 | 284 / 1,196 / 4,854 | -6.86 (-7.17..-6.57) | 2.24 (2.19..2.33) | 0.06 | 36% |
| 13 Hz periodic | 780..780 | 13.00 | 284 / 1,103 / 2,931 | -9.58 (-10.12..-8.59) | 2.34 (2.09..2.45) | 0.15 | 23% |
| 37 Hz periodic | 2,220..2,220 | 37.00 | 280 / 1,139 / 3,779 | -27.32 (-27.97..-26.83) | 2.35 (2.31..2.40) | 0.04 | 73% |
| 100 Hz periodic | 6,000..6,000 | 100.00 | 261 / 711 / 2,999 | -54.36 (-64.82..-44.62) | 1.73 (1.43..2.06) | 0.24 | 90% |
| 100 Hz jittered | 5,960..6,002 | 99.64 | 269 / 1,076 / 6,208 | -53.50 (-54.67..-52.14) | 1.70 (1.66..1.74) | 0.04 | 90% |

Call time: p50 and p95 are means of the five runs' values, "longest" is the longest single call in the five runs.
The last column is the share of reads that returned the value of the read before: the counter updates every
100 ms, so at 100 Hz nine reads in ten return an old value, and they cost energy all the same.

- Every mode loses by the rule (all runs below every `none` run; means 8 to 85 times the 0.64% threshold).
- Off the grid the loss per read is one value: 2.33, 2.34 and 2.35 J at 7, 13 and 37 Hz, 2.33 J jittered at
  10 Hz, 2.24 J Poisson at 10 Hz. At 315 W that is 7.1-7.5 ms of energy per read.
- At 100 Hz it is lower: 1.70 J jittered (1.66..1.74), 5.4 ms. The difference from 2.33 J is 0.63 J against
  run-to-run sds of 0.04 and 0.08 J. Joules per read is therefore not a constant of the card.
- Is the 10 Hz spread smaller when the phase is random: yes. Sd of J per read 1.40 J periodic, 0.08 J jittered,
  0.06 J Poisson; ranges 1.15..4.55 against 2.23..2.41 and 2.19..2.33. The same at 100 Hz: 0.24 J periodic,
  0.04 J jittered. Read counts were exact in the periodic runs (600 and 6,000 in every run), so the spread is not
  the reader's rate.
- The fifteen periodic 10 Hz runs of cells 1-3 (two victims and the self-reader) span 0.40-4.55 J per read with a
  mean of 2.48 J, next to 2.24-2.33 J with a random phase: a phase-locked reader draws one value from that span
  per window. The mean of the five `a10` runs (3.59 J) is five such draws, not a different effect.

**Verdict.** The loss does not come from the harmonic rates: it is there at 7, 13 and 37 Hz and with jittered
and Poisson gaps, 2.2-2.4 J per achieved read up to 37 Hz and 1.7 J at 100 Hz. The harmonic rates add the
run-to-run spread, nothing else that we can see.

## Cell 3: one process polling itself against two processes

| Rate | One process, energy = last read - first: dev %, J per read (min..max), sd | Two processes, end-only victim: dev %, J per read (min..max), sd |
|---|---|---|
| 10 Hz periodic | -5.75 (-9.51..-1.28); 1.83 (0.40..3.07); 1.01; 599 reads between the ends | -11.30 (-14.26..-3.54); 3.59 (1.15..4.55); 1.40; 600 reads |
| 100 Hz periodic | -54.61 (-62.64..-42.22); 1.74 (1.35..1.99); 0.24; 5,999 reads | -54.36 (-64.82..-44.62); 1.73 (1.43..2.06); 0.24; 6,000 reads |

- Both self-polling modes lose by the rule.
- At 100 Hz the two cases are equal: 1.74 and 1.73 J per read, the same sd.
- At 10 Hz both are phase-locked and their ranges overlap (0.40..3.07 against 1.15..4.55); a difference of the
  means of 1.76 J with a standard error of 0.77 J is not a result on five phases each. The plan has no
  self-polling run with a random phase, which is the run that would compare 10 Hz cleanly
  (`work/papers/NEXT.md` 17b (e), optional).

**Verdict.** The same thing. A single process that polls its own counter loses per read what an end-only reader
loses to a second process. The draft should say that the cross-process case is the known single-reader
under-read reaching a process that did not poll, not a distinct phenomenon.

## Cell 4: real tools at their defaults

Reference (stage B, full load): counter / DC = 1.00865 over ten `none` runs (1.00798..1.01042, range 0.24%,
sd 0.067% = 12.7 J a window; the range is 46 J). `summary.md`: a five-run mean nearer to the baseline than 0.074% (two standard
errors) is not resolved. In a window of 18,896 J that is **X = 14 J**. "Loses" would need every run below
1.00798 and a mean 0.49% away; no tool has either.

| Tool as run | n | dev % (min..max) | Bound | 95% interval of the difference from `none` (Welch) | What the tool itself reported |
|---|---|---|---|---|---|
| `nvidia-smi -l 1` (Windows build 621.24) | 5 | +0.05 (-0.09..0.23) | not resolved below 0.074% (14 J) | -0.08..+0.18% | 1,340 lines of tables in 67.8-68.0 s, ran until stopped |
| `nvidia-smi --query-gpu=timestamp,power.draw,utilization.gpu,temperature.gpu --format=csv -lms 100` (Windows) | 5 | +0.01 (-0.02..0.06) | not resolved below 0.074% | -0.06..+0.09% | 619-623 lines in 67.8-68.0 s (one about every 110 ms), `power.draw` 316.9-320.8 W in the last lines |
| `smi-once`: a new `nvidia-smi --query-gpu=memory.used,utilization.gpu` every second (WSL build 620.73.02) | 5 | +0.02 (-0.03..0.09) | not resolved below 0.074% | -0.07..+0.10% | 68 calls a run, none failed, 60 of them inside the window by the WSL clock (good to one or two), 65 ms a call |
| CodeCarbon 3.3.3, `OfflineEmissionsTracker(country_iso_code="USA")` (WSL) | 5 | -0.03 (-0.07..0.04) | not resolved below 0.074% | -0.10..+0.05% | `measure_power_secs` 15.0; GPU energy 0.00588-0.00595 kWh over 71.8-72.1 s; `gpu_power` 245-249 W |
| Zeus 0.17.0, `ZeusMonitor`, 10 s windows back to back (WSL) | 5 | -0.01 (-0.09..0.09) | not resolved below 0.074% | -0.16..+0.13% | 7 windows a run; total 21,209-21,511 J over 65.2-67.5 s |
| DCGM | 0 | **not measured** | - | - | - |

DCGM, the reason word for word (`results/tools.json`, the same in all five rows): "no dcgm-exporter or dcgmi on
this PC: DCGM has no Windows build, and it is not installed in WSL. It cannot be installed by the task: `sudo -n
true` says: sudo: a password is required; `apt-cache policy datacenter-gpu-manager` says: no output (rc=0)". No
row is `failed`.

- No tool lowered the end-only victim's energy by an amount five runs can see. These are bounds, not "no effect".
- Said plainly: at their defaults the tools that read the counter do it 2 to 12 times in a 60 s window
  (CodeCarbon every 15 s: 4 or 5; Zeus as scripted: about 12; DCGM would be 2). At 2.3 J per read that is 9-12 J
  and about 28 J, against X = 14 J: at or under what five runs resolve, and Zeus's own interval is -30..+24 J.
  The counts come from the tools' settings; their NVML calls were not logged.
- The two `nvidia-smi` loops made about 60 and about 550 queries a window and moved nothing: under 0.23 J and
  under 0.03 J per query. They query power, utilisation and temperature, which cost nothing in the 6 December
  series either.
- `smi-once` bounds the runner's own status query: 60 queries in a window, +0.02%, so one query costs less than
  14 J / 60 = 0.23 J, a tenth of a counter read or less (0.77 J if the whole range of the `none` runs is taken as
  the bound: still a third). One such query in a window is under 0.005% of it.
- Windows that caught the runner's query by chance (`wsl_nvidia_smi_in_window`, nine rows). Among the `none` runs
  only one has the flag: B/b5/none at 1.00848, inside the nine others (1.00798..1.01042) and 0.02% under their
  mean. No `none` run of stages A or C has it. The baselines are therefore used as they are. Of the eight flagged
  runs of other modes four lie inside the range of the unflagged runs of their mode and four outside, two below
  (A/b5/poll-none, C/b1/a100) and two above (A/b2/p10, A/b4/poll-a100); a fifth run falls outside the range of
  three or four others about two times in five by chance. No sign of an effect; all nine stay in the table.
  Without its flagged run `poll-none` is +0.02% instead of -0.03%.
- Outside the question, seen in the tools' own numbers and not examined: Zeus's single 10 s windows read
  292-299 W or 359-369 W (one short last window 431 W) under a steady 314-317 W at the card, while its totals
  are 314-316 W in four runs and 330 W in one. CodeCarbon's energy over its duration is 294-298 W where the
  counter says 316-320 W; its duration is 4-5 s longer than the other tools ran, so start-up time is the likely
  part of it. Both ran under WSL. Neither changes the verdict, which is about the victim.

**Verdict.** At default settings none of the five tools that ran costs the end-only reader more than 0.074% of a
60 s window (14 J at 315 W). "Any dashboard or exporter" is not supported: the loss needs a reader of the energy
counter at a rate of several reads a second. DCGM: not measured.

## Runs left out, and runs kept with a flag

| Run | Status | Reason |
|---|---|---|
| B/b1..b5/dcgm (5 rows) | skipped, not in any number | the DCGM reason above |
| A/b1/a100, A/b2/p10, A/b3/poll-a10, A/b3/a100, A/b4/poll-a100, A/b5/poll-none, A/b5/poll-a10, B/b5/none (one look in ten a second saw the query), C/b1/a100 (two looks) | kept | `wsl_nvidia_smi_in_window`: the runner's status query fell into the window; see cell 4 |
| C/b3/a100 (r0135) | kept | `clock`: 58.569 s between the marks for the victim's 60.001 s, with 1,193 PMD2X frames as in every other window: the Windows wall clock stepped back 1.43 s inside the window (the victim's two wall stamps are 58.566 s apart too). `meters.py` stamps frames with that clock and sums power x time step, so the step enters once with a minus sign and the row's DC energy is that of about 58.57 s; the driver's scaling by 1.024 is then the right first correction, and the wall power agrees (288.4 W scaled, the other four runs 285.1-287.5 W; 281.5 W unscaled). At half load the power at the moment of the step is not the mean, which leaves up to about 1.5% of doubt on this one reference. As written the run is -31.8% and 0.62 J per read (unscaled it would be -30.1%). The mode is -37.16% with it and -38.49% without it (n=4, 0.74 J per read): the verdict is the same |

Nothing was dropped or failed, so nothing was shot again.

## What the runs do not show

- One card (RTX 5080), one driver (621.24), Windows only; CodeCarbon, Zeus and `smi-once` ran from WSL. The Linux
  column of the draft is not touched by these runs.
- PMD2X is not calibrated and the 3.3 V slot rails are unconfirmed: every statement is relative to the `none`
  runs of the same stage, and the absolute counter / DC of 1.009 (full) and 1.017 (half) is not a claim.
- The runner's status query fell into nine windows. Bounded by `smi-once`, not removed.
- A synthetic matmul load; no serving engine in this series. No 1 Hz and no 20 Hz reader. Half load: end-only
  victim and periodic readers only, and its baseline is six times noisier (0.67% a run).
- Five runs per mode. A phase-locked mode's mean is five phases.
- The tools' own NVML calls were not logged; DCGM is missing; one version of each tool.
- No mechanism is shown. The data say how much is missing per read, not why.

## Clock lock, five pairs (task 0686)

Task 0686, 2026-12-23 04:56-05:09 PT, exit 0; `results/clocklock5/` (`cells.jsonl`, 10 cells, no errors in any:
every request started was completed). `clocklock5.py summary` on it reproduces the pushed `summary.md`. vLLM under
WSL2 on the Windows host, Qwen3-1.7B, batch (64 parallel, 256 in, 512 out), 60 s windows, saving computed inside
each pair.

| Pair | Order | SM MHz unlocked / locked | J/token by the counter, unlocked / locked | Saving: counter, % | DC, % | Wall, % | p95 locked / unlocked | Card, C: unlocked / locked |
|---|---|---|---|---|---|---|---|---|
| 1 | unlocked first | 2808 / 2460 | 0.04631 / 0.03926 | 15.22 | 15.64 | 10.47 | 1.039 | 66 / 61 |
| 2 | locked first | 2804 / 2460 | 0.04713 / 0.03872 | 17.86 | 18.49 | 12.86 | 1.038 | 68 / 58 |
| 3 | unlocked first | 2804 / 2460 | 0.04745 / 0.03975 | 16.24 | 16.86 | 11.57 | 1.039 | 69 / 64 |
| 4 | unlocked first | 2803 / 2460 | 0.04754 / 0.03979 | 16.31 | 17.01 | 11.74 | 1.038 | 69 / 64 |
| 5 | unlocked first | 2804 / 2460 | 0.04761 / 0.03987 | 16.27 | 16.85 | 11.75 | 1.039 | 69 / 64 |

| Over five pairs | Mean | Range | 95% t-interval (t = 2.776, 4 degrees of freedom) |
|---|---|---|---|
| Saving by the counter, % | 16.38 | 15.22..17.86 | 15.20..17.55 |
| Saving by DC (16-pin + slot), % | 16.97 | 15.64..18.49 | 15.71..18.23 |
| Saving at the wall, % | 11.68 | 10.47..12.86 | 10.63..12.73 |
| p95 end-to-end latency, locked / unlocked | 1.039 | 1.038..1.039 | 1.038..1.039 |
| Tokens per second, change, % | -3.60 | -3.74..-3.55 | -3.70..-3.51 |

**Verdict against the frozen rule of 0255 (at least 15% fewer joules per output token at a p95 of at most
1.05x): met, with the interval.** By the counter, the boundary the rule was frozen on, the saving is 16.4% with a
95% interval of 15.2..17.6%, all five pairs at or above 15.2%, at a p95 ratio of 1.039 in every pair. The DC meter
says 17.0% (15.7..18.2).

What goes with that number:
- The lower end of the interval is 0.2 points above the threshold. The width comes from two pairs, each the first
  after an engine start and in opposite orders: pair 1 (unlocked first, 15.2%) and pair 2 (locked first, 17.9%;
  its locked cell ran on the coolest card, 58 C). Pairs 3-5, on a warm card, are 16.24, 16.31 and 16.27%. J per
  token drifts up by 1-3% as the card warms, and four of the five pairs drew "unlocked first", so the drift does
  not cancel over the pairs.
- Section 16 planned one engine launch. Pair 1 is the smoke pair of task 0684 (launch of 01:26 PT), which the
  driver kept as measured; pairs 2-5 are one launch at 04:56 PT. Without pair 1: 16.67% (15.40..17.93, n=4).
- At the wall the saving is 11.7% (10.6..12.7), under 15%: the rest of the machine draws the same while the
  window yields 3.6% fewer tokens. The rule was frozen on GPU energy (run 0255 had the counter only), so this is
  a statement about the boundary, as in section 5.3 of the draft, not the rule's test.
- One workload, one model, one card, Windows + WSL2. The draft's table `tab:clock` is the native Ubuntu run of
  22 December (16.7% by the counter, two repeats); these five pairs are a second environment, not more repeats
  of that table.

## For the draft

Replacements made in `../draft-v0.3.tex` section 5.2 and listed in `../draft-v0.3-changes.md` (2026-12-23,
reader controls). The clock-lock pairs are listed there as a replacement for one sentence of section 5.3; that
section had no PENDING mark and is not edited here. The abstract and the introduction still describe the 6 December victim; the text thread
rewrites them with claim 2 as worded in the cell 3 verdict.
