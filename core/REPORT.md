# E1 core grid on the RTX 5080: the pre-registered verdicts (task 0586, 2026-12-23; one cell again, task 0708)

Rules: `../e1-protocol-v1.md` sections 1 and 6. Runs and their deviations: `../roadmap-updates.md` sections 15 and 17.
Code: `analyze.py` (standard library; `tests/test_e1_core_analyze.py`); every number below is printed by it from
`results/night1..6/` (`cells.jsonl`, and `nvml_1hz.csv.gz` for the power-cap bit), and the tables under the marker
line are its output, checked by the test (a sentence marked "by hand" is not printed by it). Nights 1-3 are the three
replicates of the whole grid (22 Dec 14:35 PT to
23 Dec 01:02 PT). Nights 4-6 hold one cell measured again, five cells each (23 Dec 06:40 to 07:58 PT, queue task
0707, rc 0, every planned cell measured); they enter that cell's test and the descriptions named after them, and no
fit, Q1b, drift or J/token number.

## Verdicts

| Question | Rule (protocol section 1) | Result | Verdict |
|---|---|---|---|
| Q1a "varies" | 90% interval of log(R_a Qwen3-1.7B c=1 out 128 / R_a Qwen3-8B-FP8 c=max out 1,024) entirely outside ±log(1.075) = ±0.0723 | −0.0004 (−0.0016 .. +0.0008), n = 3 | **Not "varies".** |
| Q1a "constant" | every core cell's 90% t-interval (df 2) of log(R_cell / R_ref) inside ±log(1.05) = ±0.0488 | 35 of 35 cells inside, widest interval end 0.0124. The 35th, `llama-3.1-8b-fp8/c1/o128`, is tested on its three windows without the power-cap bit, of six measured: +0.0032 (+0.0027 .. +0.0037) | **Not declared.** The arithmetic now holds for every cell, but two conditions of the protocol are not met: night 0 was never run and the slot rails are not settled (below). By its letter: inconclusive, reported as gain and offset. |
| Q1a, affine reading | counter W = a + b × DC W | a = 6.23 W (90% t-interval over the three replicates 6.14 .. 6.31), b = 0.9949 (0.9944 .. 0.9954), residual sd 0.38 W, 136 windows from 10 to 289 W | **The counter is the DC reading plus about 6 W**, not a multiple of it. |
| Q1b | hold each regime out, predict it from the rest: median absolute error < 5% and maximum < 10% | median 1.36%, maximum 4.87% (115 windows, 21 regimes) | **Met:** P_wall = 52.1 W + 1.234 × P_NVML works for the serving regimes of this machine. Without night 0 and without P_RAPL (below). |

### Q1a in words

Under load the counter reads 1.4% to 3.2% above the cable plus slot feed in every cell (cell means of R_a from
1.0144 to 1.0316, largest over smallest 1.0170; the test's own bound is 1.1025), and this ratio repeats between
replicates to 0.01-0.22% (sd of d). No cell comes near the ±5% margin: the widest interval end is 0.0124
(Qwen3-8B-FP8 open loop at 10%, the lowest-power load cell at 178 W).

Why "constant" is still not the verdict (reason 1 is closed, 2 and 3 stand):
1. **No longer a reason since 2026-12-23: the cell that could not be tested is tested by the rule fixed before
   its extra launches, and it is inside.**
   `llama-3.1-8b-fp8/c1/o128` carried the NVML "software power cap" bit in replicates 1 and 2, the protocol excludes
   a power-cap flag outside its stratum, and one replicate gives no interval. The cell was launched three more times
   (nights 4, 5, 6) under a rule written before those runs ("Open" item 1): report all six windows with their bits,
   test on the clean ones if at least three exist, otherwise report the cell as the power-cap stratum, and launch
   nothing again because of the bits. The six windows:

   | Window | Cap bit | 1 Hz samples with it | Counter W | R_a | Reference of that night, R_ref | d | In the test |
   |---|---|---|---|---|---|---|---|
   | replicate 1 | yes | 1 of 185 (0.5%) | 230.1 | 1.0261 | grid cell, 1.0212 | +0.0048 | no |
   | replicate 2 | yes | 3 of 188 (1.6%) | 228.8 | 1.0258 | grid cell, 1.0207 | +0.0051 | no |
   | replicate 3 | no | 0 of 191 | 232.5 | 1.0254 | grid cell, 1.0221 | +0.0032 | yes |
   | night 4 | yes | 2 of 180 (1.1%) | 233.2 | 1.0245 | reference repeat, 1.0207 | +0.0037 | no |
   | night 5 | no | 0 of 180 | 233.2 | 1.0246 | reference repeat, 1.0211 | +0.0035 | yes |
   | night 6 | no | 0 of 180 | 231.3 | 1.0237 | reference repeat, 1.0207 | +0.0029 | yes |

   Reading by the rule: three clean windows exist (replicate 3, nights 5 and 6), so the cell is tested: n = 3, df 2,
   mean d +0.0032, sd 0.0003, 90% interval +0.0027 .. +0.0037, inside ±0.0488; the interval's end is 13 times under
   the margin. The bit came again in one of the three new launches (night 4: 2 of 180 samples, 1.1%, at 231 and
   233 W), next to 0.5% and 1.6% in replicates 1 and 2. It belongs to this model serving one stream (the power level
   alone does not bring it) and is not noise that more launches would remove: next section. Which three of the six
   windows the test rests on was decided by the flag, and the next section shows that the flag picks windows close
   to chance. The conclusion does not rest on that choice: every reading of the six windows, with or without the
   excluded ones, is ten or more times inside the margin.

   What is different about nights 4-6; deviation 16 named all three before the data. (i) Another session. It said
   "another day"; in fact they ran on the morning of 23 Dec, 5.6 hours after replicate 3 ended, and by the runner's
   heartbeat on the same boot (`status/Ultron/runner.json` on the queue-status branch: booted 22 Dec 11:15 PT; the
   result folders do not record it). So they are less of a new day than planned. (ii) The reference. They do not
   hold the grid's reference cell, so the cell is paired with the reference repeat at the start of its night
   (`sentinel-0`), while replicate 3 is paired with the grid's cell. (iii) The block. It holds two cells, not seven:
   in nights 4 and 5 the cell is the first after the engine's load (as in replicate 1), in night 6 it follows the
   idle cell (as in replicate 2), and never a loaded cell, as it did in replicate 3, the one clean window of the
   replicates. The test therefore mixes two sessions, two kinds of reference and two positions.

   The one-sided shift expected from the pairing (d of nights 4-6 lower by 0.001-0.002) is not visible in d: +0.0035
   and +0.0029 against +0.0032 in replicate 3. That is two offsets meeting, not its absence. Against `sentinel-0`
   of the same night the replicates give +0.0031, +0.0027, +0.0024 and nights 4-6 +0.0037, +0.0035, +0.0029: the
   cell read about 0.0006 higher against the same kind of reference that morning, and the repeat itself read
   1.0207-1.0211, the level of the replicates' grid cell (1.0207-1.0221) and 0.2% under their first repeat
   (1.0229-1.0231; "How far to trust this"). The sd of 0.0003 in the test is therefore partly luck; the 0.0005 of
   the readings against `sentinel-0` is the fairer spread. Sensitivity, not the rule: the three clean windows each
   against `sentinel-0` of
   their own night give +0.0029 (+0.0021 .. +0.0038); all six windows that way, the three with the bit included,
   +0.0030 (+0.0027 .. +0.0034, df 5); the primary reading with the three excluded windows put back +0.0039
   (+0.0031 .. +0.0046, df 5). Every reading is inside with the interval's end ten or more times under the margin.
2. **Night 0 was never run**, so the PMD2X residual nonlinearity is unknown, and the protocol makes "constant"
   answerable only when twice that number is under 5%.
3. **The slot is not settled.** Channel 7 is measured and added, but whether the 12 V and the 3.3 V slot rails pass
   through it is not confirmed; the protocol then allows only the gain-and-offset result. Without channel 7 nothing
   changes in the verdicts (35 of 35 inside, widest end 0.0161).

### The power-cap bit: one operating point, and an exclusion by chance

Tables "The software power cap bit in the 1 Hz log". Over the six nights 8 of 41,918 one-second samples carry the
bit, and every one of them was taken while Llama-3.1-8B-FP8 served one stream, at 223-233 W by the counter (in
each of the eight the mask reads exactly 0x4: bit 0x400, on in the other 41,910 samples, is off there). The
board's limit is 360 W, and cells next to it in power never show the bit (Qwen3-8B-FP8 at one stream, 221-222 W;
Qwen3-1.7B open loop at 30%, 233-235 W). Six of the eight fall inside windows of `c1/o128` (1, 3 and 2 samples in
replicates 1, 2 and night 4), one falls 10 s before the "clean" window of replicate 3, and one 30 s before the window
of `c1/o1024` in replicate 1. Nights 5 and 6 hold none from start to end. The nine one-stream windows of this model
(six of `c1/o128`, three of `c1/o1024`) hold 6 samples with the bit of 1,666 (0.36%), in 3 windows of 9; `c1/o128`
alone 6 of 1,104 (0.54%), in 3 windows of 6.

At the scale of a second the bit does mark something. By hand from the 1 Hz logs (found by the second reader,
recomputed for this report; not in the tables): each of the six samples with the bit inside a window sits 1.8 to
2.5 W under the median of the ten samples around it. Such dips (more than 1.5 W under) are 17-21% of the samples
without the bit in every window of `c1/o128`, the clean ones too (32 to 40 a window), and 16-21% in Qwen3-8B-FP8 at
one stream and 128 tokens, which never shows the bit; `c1/o1024` of Llama has none in its windows. Six of six on a
dip by accident has a chance of about 5 in 100,000. So the flag comes with a momentary drop of the power (probably
the gap between two short requests; these runs do not show that), and every window of this cell has dozens of such
drops, flagged or not.

At the scale of a window it marks nothing these runs can detect. R_a with it: 1.0261, 1.0258, 1.0245; without:
1.0254, 1.0246, 1.0237. The raw means differ by 0.09%, but two of the three capped windows are from replicates 1
and 2, where the reference repeat also read 0.2% higher. Against `sentinel-0` of the same night d is +0.0032 with
the bit and +0.0029 without: a difference of +0.0002 ± 0.0009 (90%, by hand), not detected, which with three
windows against three is not the same as shown equal. In the rule's own pairing the removed windows read +0.0048,
+0.0051 and +0.0037 and the kept ones +0.0029 to +0.0035: up to 0.002 apart, a tenth of the margin at most. Inside
nights 4-6 the capped window (1.0245) lies between the two clean ones (1.0246 and 1.0237). Throughput is 94.9-95.0
tokens/s in all six windows; counter power 228.8-233.2 W with the bit and 231.3-233.2 W without.

What this means for the exclusion rule, as a limit of the method for the paper and not as a reason to change the
rule after the data. The driver reads the flag once a second, and a window is excluded when one of its samples
carries it (180 samples in nights 4-6, 185 to 191 in the replicates, whose logs hold slightly more than one a
second). A flag that is set in 0.4-0.5% of the samples at this model and one stream is caught by a 180-sample window
about half the time (1 − 0.9964^180 = 0.48 from the nine windows' rate, 0.62 from the rate of `c1/o128` alone, if
the samples were independent; 3 of 9 and 3 of 6 windows were caught). So the rule removed windows of this cell more
or less by chance. `c1/o1024` of the same model kept all three replicates, in
replicate 1 only because the sample fell 30 s before its window, and the clean window of replicate 3 missed one by
10 s. "Clean" here means that no sample caught the bit, not that the cap never acted between two samples. The three
windows the test rests on are the ones the sampling happened to pass, and they do not differ detectably from the
three it removed; had the bit come in two of the three new launches, the cell would be reported as the power-cap
stratum with
the same R_a. For the paper: on this card the flag appears at one model and one stream at about 64% of the power
limit, with a momentary dip of about 2 W, the windows with it do not differ detectably from those without in ratio
(0.0002 ± 0.0009), power or throughput, and an exclusion keyed to a 1 Hz sample of such a flag is close to a coin
toss per window. A rule would
need the share of samples above a threshold, or a faster read. Why the driver raises the flag there is not known.

And the ratio is the wrong summary of this card anyway. At idle the counter reads 16.8-17.3 W where the DC side
reads 10.4-11.3 W: R_a 1.52 to 1.62, a difference of 5.9-6.5 W (the nine idle and no-engine windows of nights 4-6,
in no fit, read 16.9-17.4 W against 11.0-11.6 W: R_a 1.50 to 1.56, a difference of 5.8-6.1 W; the same picture, a
little outside the replicates' ranges at both ends, on a card that started at 33 C instead of 28-30 C). The
equivalence test passes because the core grid only holds cells between 168 and 289 W, where a 4-6 W offset is
1.4-3.2%. One line through idle and load gives
6.23 W + 0.9949 × DC. Inside the load range alone the line is 9.2 W (8.2 .. 10.2) + 0.983 (0.979 .. 0.987) × DC: the
difference shrinks from about 6.3 W at 168 W to about 4.3 W at 289 W. So "near-constant offset of 4-6 W" (sections
13 and 14 of the roadmap) holds on five model builds and three launches; a slope 1.7% under one inside the load range
may be the counter or the gain of the uncalibrated PMD2X, and these runs cannot tell which.

### Q1b in words

The rule is met under all four readings we computed: the primary one (1 Hz integral, the plug's own counter for the
windows with missed reads (40 flagged, 39 of them in use), as written in section 15 item 12 before the runs) 1.36% /
4.87%; strictly without
those windows 1.57% / 4.67% (80 windows); the plug counter everywhere 1.36% / 4.58%; without the idle cells in the
training set 1.24% / 4.33%.

What the pass does not cover:
- **No night 0.** The protocol fits on a calibration ladder and then adds the other regimes. There is no ladder;
  the 21 idle and no-engine windows of the same replicates stand in for its low end. This is a deviation, chosen
  before looking at the errors.
- **No P_RAPL** (WSL has none), so the line has no CPU term, and the errors show it: at one stream the line
  predicts 1.4-3.2% too much, at 64 streams of Qwen3-1.7B 4.3% too little (over 5,000 tokens a second: the CPU side of
  the server works hardest there). The worst regime sits at 4.3-4.9%, close to the 5% bound for a median, far from
  the 10% bound for a maximum.
- **Load only.** A line fitted on load cells (21.7 W + 1.355 × P) misses the idle windows by 40%; the line with
  idle in it (52.1 W + 1.234 × P) is a chord over a curve. "A fixed affine correction works" is true between
  about 173 and 293 W of counter power and not below.

### Drift inside a replicate

Reference cell at the start, middle and end of each replicate: R_a falls by 0.11%, 0.15%, 0.15% (same sign three
times, the size of one window's resolution), counter power rises by 0.4-0.7% and J/token by the counter by
0.6-0.7%. The four measurements of the reference cell in a replicate span 0.15-0.24% in R_a and 1.0-1.2% in J/token.
Small against every margin above; for J/token it sets the floor: differences between cells under about 1% are
not resolved by these runs.

### J per output token

Table at the end. Closed loop: the three replicates agree within a CV of 0.81% by the counter, 0.82% at the DC
side and 1.61% at the wall (the wall mixes two readings, 1 Hz integral and plug counter, which differ by 0.9% on
average). Open loop is much looser: 1.5-3.4% for Qwen3-1.7B and 5-16% for Qwen3-8B-FP8, because a 180 s window at
0.5 requests a second holds about 90 Poisson arrivals and the three seeds gave 74, 105 and 98. That spread is the
arrival count, not the meters (R_a of the same cells repeats to 0.1%); the open-loop J/token of the 8B model is
not a number to quote to better than ±15%.

## What was excluded

- Whole cell: 3 windows of 153 (138 in the three replicates, 15 in nights 4-6), all `llama-3.1-8b-fp8/c1/o128`
  (replicates 1 and 2, night 4), software power cap bit.
- Wall stream only: 40 windows (18 in replicate 1, 22 in replicate 2, none in replicate 3, none in nights 4-6)
  with more than 1% of the
  1 Hz plug reads missed (Wi-Fi). They stay in Q1a; in Q1b see above.
- Not exclusions: replicate 1 carries `throttle_or_cap` on 45 rows because its driver still counted the always-on
  bit 0x400 (fixed before replicate 2); the raw `event_reasons_or` is 1024 there and the rule is recomputed from it.
- No clock failure (largest rate difference 0.006% against the 0.05% limit), no PMD2X gap over 0.11 s, largest wire
  current 4.98 A against 9.5 A, hottest 69 C, no request error, no dropped arrival, every closed cell at 95-100% of
  its nominal batch. "Foreground GPU use" has no flag in these rows: the no-engine windows read 16.8-17.1 W.
- Nights 4-6, 15 windows: largest clock rate difference 0.004%, largest PMD2X gap 0.06 s, largest wire current
  4.25 A, hottest 68 C, no request error, no missed plug read, no mark slower than 0.5 s; the no-engine windows read
  16.9-17.2 W; the cell ran at 98% of its nominal batch of one (98-99% in its three replicates).
- Complete: 46 cells and 5 models in each replicate; 5 of 5 planned cells in each of nights 4-6; nothing to re-queue
  for completeness.

## How far to trust this (check-the-number)

- **Run count and spread** are next to each number: n = 3 launches per cell, intervals with t = 2.920. The cell
  measured again: six launches, three windows in its test (replicate 3, nights 5 and 6), also t = 2.920; its
  interval spans two sessions and two kinds of reference ("Why constant is still not the verdict", item 1).
- **What a later session adds: the first numbers.** Nights 4-6 start with the same reference cell as every
  replicate (`sentinel-0`, the first loaded cell), 9 to 17 hours after the replicates measured theirs, on the same
  boot by the runner's heartbeat. Its
  R_a is 1.0207-1.0211 against 1.0229-1.0231 (−0.21%, where the three replicates agree among themselves to 0.02%);
  counter power is +1.0% (246.9-247.8 W against 244.6-244.8 W), DC power +1.3%, throughput the same (−0.1%), J/token
  +1.2% by the counter and +1.4% to +1.5% at the wall (by hand: +1.35% with the 1 Hz integral in all six; the
  table's +1.47% takes the plug counter for replicate 2, whose repeat missed reads). The card was warmer (33 C in the
  first no-engine window against
  28-30 C; hottest 67-68 C in the reference cell against 65-66 C). The three new R_a are inside the range of the
  twelve reference measurements of the replicates (1.0207 .. 1.0231, 0.24%), at its low end, and 0.21% from the
  like-for-like measurement: as much as the four reference measurements of one replicate span (0.15-0.24%). So the
  sd inside the intervals does understate a new session: by about 0.2% in R_a, harmless against ±5%, and by
  1.2-1.5% in J/token (counter to wall), which is not harmless against the 0.8% CV quoted for closed-loop J/token.
  One later session,
  three launches, two cells: a first number, not a variance. Which meter moved is not known (DC power rose more than
  the counter).
- **What bounds the resolution.** Counter and DC energy are cut at the same two marks; a mark takes 0.06-0.15 s and
  the counter updates every 0.1 s, so one 180 s window resolves R_a to about 0.1%. The observed sd of d is
  0.01-0.22%: we are at the floor of the method, and the margins are 20 to 50 times wider.
- **What else R_a could be.** Not a clock artefact (energy over energy, no time in it). Not errors or idle windows
  (checked above). Not a calibrated truth either: the PMD2X is not calibrated and the 3.3 V slot rails may be
  missing from the DC side, so 6 W is "counter minus what we measure on the cable and the slot feed", an upper bound
  on the counter's own offset.
- **Window edges.** The protocol's clock rule has two parts; only the rate is applied (section 15 item 9), because
  the rows hold no NTP offset. The edges are the logger's marks (median round trip in the first table below). A few
  marks were slow or not timed; they are listed there with the bound each puts on R_a (under 1%), not removed, and
  their R_a values do not stand out from the other replicates of the same cells.
- **An independent recomputation** by a second script, written from the protocol's words without reading
  `analyze.py`, gave the same numbers for the equivalence test (34 inside, widest end 0.0124), the contrast, both
  lines and the Q1b errors (1.36% / 4.87%), and found no bug in the script (task 0586, the three replicates, when one
  cell was still
  untested). The text and numbers on nights 4-6 were recomputed twice from the raw rows and the 1 Hz logs without
  `analyze.py` (by hand in task 0708, then by a second reader who had not seen the reading): about 200 numbers, all
  the same. The reader's objections were to wording and are worked in: the dips under the flag, the block position,
  the two offsets behind the pairing, "not detected" instead of "the same".

**Where three replicates run back to back are weaker than the protocol's three nights.** The three launches ran in
one stretch of ten and a half hours (22 Dec 14:35 PT to 23 Dec 01:02 PT), ten minutes apart, on a machine that was
never rebooted or cooled in between. The sd inside each t-interval is therefore launch-to-launch scatter within one
warm session. It does not contain what a different night would add: room temperature, a cold power supply, the
PMD2X zero after days, a driver or Windows state after a reboot. The intervals are too narrow by an unknown factor.
For Q1a this does not threaten the reading: the worst cell would stay inside ±0.0488 with an sd twelve times
larger. For Q1b and for J/token at the wall it matters more: the wall line and the 1% reproducibility are those of
one day, and the plug's missed reads were an evening effect (18, 22, then 0 cells; none on the morning of nights
4-6). The paper says "three independent launches within one day", not "three nights", and gives no night variance.
Nights 4-6 are one later session of the same boot, not a night: their shift (bullet "What a later session adds")
is the first measured piece of that unknown factor.

## Open, in order

1. **Done on 2026-12-23 (tasks 0696, 0707, 0708): the capped cell is tested and inside; nothing is launched
   again.** Three more launches of `llama-3.1-8b-fp8/c1/o128` ran as nights 4, 5 and 6 with the driver's
   one-cell option (`run_core.sh --night N --only KEY`; `README.md` "Named cells again"). Rule, fixed on
   2026-12-23 before these runs and not changed after them: all six windows are reported with their bits;
   the cell is tested on the clean ones if at least three exist, and if the bit keeps coming it is reported as the
   protocol's power-cap stratum. No window is run again until it is clean. `analyze.py` applies it as written
   (section "cells measured again" of the tables): in nights 4-6 the cell is paired with that night's reference
   repeat at the start of the night, because the grid's reference cell is not run there. This is a one-sided shift,
   known before the data: in replicates 1-3 the first reference repeat reads 0.0008 to 0.0024 above the grid's
   reference cell in log R_a (R_a falls through a replicate), so d of nights 4-6 was expected about 0.001-0.002
   lower than d of replicate 3; the margin is 0.0488. The tables also print the six windows against the first
   repeat of their own night.
   Result: the bit in one of the three new windows, three clean windows of six, n = 3, +0.0032 (+0.0027 .. +0.0037),
   inside. Added to `analyze.py` after the data (task 0708), description only, no rule or verdict touched: the
   column and the line with every window against `sentinel-0` of its own night (the first version printed that
   only for the clean windows), the section on the bit in the 1 Hz log, and the section that sets nights 4-6 next
   to the replicates. Left for the paper's text: one sentence on the 1 Hz flag in the limits, and "within about
   1.5% between sessions" next to the J/token reproducibility (`../draft-v0.4-changes.md`).
   The tables below are built from the nights named in the marker line (`analyze.py --nights 1,2,3,4,5,6`).
2. Night 0 on native Ubuntu (PMD2X nonlinearity, PSU curve, CPU ladder with RAPL): turns Q1a "not declared" into a
   verdict and gives Q1b its calibration set and its CPU term.
3. Slot rails: the jumper positions on the BENCHLAB (owner's photo was unreadable).

<!-- tables: python3 analyze.py --nights 1,2,3,4,5,6 -->
## Tables (written by `analyze.py`; do not edit by hand)

### Completeness and exclusions

Cells per replicate: 1: 46, 2: 46, 3: 46. Missing cells: none. Models per replicate: 1: 5, 2: 5, 3: 5.

Nights that hold only named cells (`run_core.sh --night N --only KEY`: no engine, the reference cell once, the named cells with their model's idle cell, no engine): 4: 5 cells, named llama-3.1-8b-fp8/c1/o128, missing from its plan: none; 5: 5 cells, named llama-3.1-8b-fp8/c1/o128, missing from its plan: none; 6: 5 cells, named llama-3.1-8b-fp8/c1/o128, missing from its plan: none. They enter the lists of this section, the named cells' rows of the equivalence test and the table of cells measured again; the fits, Q1b, drift and J/token are the whole replicates' only.

Excluded from every stream (protocol section 6):

| Replicate | Cell | Reason |
|---|---|---|
| 1 | llama-3.1-8b-fp8/c1/o128 | throttle or cap: NVML clock-event bits 0x4 (software power cap), in 0.5% of the 1 Hz samples |
| 2 | llama-3.1-8b-fp8/c1/o128 | throttle or cap: NVML clock-event bits 0x4 (software power cap), in 1.6% of the 1 Hz samples |
| 4 | llama-3.1-8b-fp8/c1/o128 | throttle or cap: NVML clock-event bits 0x4 (software power cap), in 1.1% of the 1 Hz samples |

Wall stream only, more than 1% of the 1 Hz reads missed (the cell stays in Q1a, drift and counter / DC J/token; in Q1b its wall energy is the plug's counter under item 12, or the cell is dropped under the strict reading):

| Replicate | Cell | Reason |
|---|---|---|
| 1 | noengine-0 | wall meter dropout: 4 of 300 1 Hz reads missed (limit 1%) |
| 1 | qwen3-4b-bf16/c16/o128 | wall meter dropout: 3 of 180 1 Hz reads missed (limit 1%) |
| 1 | qwen3-4b-bf16/c1/o128 | wall meter dropout: 2 of 180 1 Hz reads missed (limit 1%) |
| 1 | qwen3-4b-bf16/c1/o1024 | wall meter dropout: 3 of 181 1 Hz reads missed (limit 1%) |
| 1 | qwen3-4b-bf16/cmax/o128 | wall meter dropout: 3 of 180 1 Hz reads missed (limit 1%) |
| 1 | llama-3.1-8b-fp8/cmax/o1024 | wall meter dropout: 14 of 179 1 Hz reads missed (limit 1%) |
| 1 | llama-3.1-8b-fp8/c16/o1024 | wall meter dropout: 4 of 180 1 Hz reads missed (limit 1%) |
| 1 | llama-3.1-8b-fp8/c1/o1024 | wall meter dropout: 5 of 180 1 Hz reads missed (limit 1%) |
| 1 | qwen3-1.7b-bf16/idle | wall meter dropout: 13 of 299 1 Hz reads missed (limit 1%) |
| 1 | qwen3-1.7b-bf16/open30 | wall meter dropout: 5 of 180 1 Hz reads missed (limit 1%) |
| 1 | qwen3-8b-fp8/open70 | wall meter dropout: 5 of 180 1 Hz reads missed (limit 1%) |
| 1 | qwen3-8b-fp8/cmax/o1024 | wall meter dropout: 4 of 180 1 Hz reads missed (limit 1%) |
| 1 | qwen3-8b-awq/cmax/o1024 | wall meter dropout: 3 of 180 1 Hz reads missed (limit 1%) |
| 1 | qwen3-8b-awq/cmax/o128 | wall meter dropout: 4 of 179 1 Hz reads missed (limit 1%) |
| 1 | qwen3-8b-awq/c16/o1024 | wall meter dropout: 3 of 180 1 Hz reads missed (limit 1%) |
| 1 | qwen3-8b-awq/c1/o1024 | wall meter dropout: 10 of 180 1 Hz reads missed (limit 1%) |
| 1 | sentinel-2 | wall meter dropout: 2 of 180 1 Hz reads missed (limit 1%) |
| 1 | noengine-1 | wall meter dropout: 9 of 300 1 Hz reads missed (limit 1%) |
| 2 | noengine-0 | wall meter dropout: 6 of 300 1 Hz reads missed (limit 1%) |
| 2 | sentinel-0 | wall meter dropout: 6 of 179 1 Hz reads missed (limit 1%) |
| 2 | qwen3-1.7b-bf16/cmax/o128 | wall meter dropout: 9 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-1.7b-bf16/open10 | wall meter dropout: 2 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-1.7b-bf16/open30 | wall meter dropout: 5 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-1.7b-bf16/c16/o128 | wall meter dropout: 5 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-1.7b-bf16/open70 | wall meter dropout: 17 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-1.7b-bf16/c1/o1024 | wall meter dropout: 10 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-1.7b-bf16/c1/o128 | wall meter dropout: 10 of 179 1 Hz reads missed (limit 1%) |
| 2 | qwen3-1.7b-bf16/c16/o1024 | wall meter dropout: 3 of 179 1 Hz reads missed (limit 1%) |
| 2 | qwen3-8b-fp8/cmax/o1024 | wall meter dropout: 2 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-8b-fp8/c1/o1024 | wall meter dropout: 3 of 179 1 Hz reads missed (limit 1%) |
| 2 | qwen3-8b-fp8/c16/o1024 | wall meter dropout: 4 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-8b-fp8/open30 | wall meter dropout: 7 of 179 1 Hz reads missed (limit 1%) |
| 2 | qwen3-8b-fp8/c16/o128 | wall meter dropout: 2 of 179 1 Hz reads missed (limit 1%) |
| 2 | qwen3-8b-fp8/c1/o128 | wall meter dropout: 6 of 180 1 Hz reads missed (limit 1%) |
| 2 | llama-3.1-8b-fp8/cmax/o128 | wall meter dropout: 2 of 180 1 Hz reads missed (limit 1%) |
| 2 | llama-3.1-8b-fp8/cmax/o1024 | wall meter dropout: 3 of 180 1 Hz reads missed (limit 1%) |
| 2 | llama-3.1-8b-fp8/c1/o128 | wall meter dropout: 2 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-8b-awq/cmax/o128 | wall meter dropout: 2 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-4b-bf16/cmax/o1024 | wall meter dropout: 6 of 180 1 Hz reads missed (limit 1%) |
| 2 | qwen3-4b-bf16/c16/o128 | wall meter dropout: 11 of 180 1 Hz reads missed (limit 1%) |

Rows whose recorded flag `throttle_or_cap` is stale (raw value is only the always-on bit 0x400), not excluded: replicate 1: 45, replicate 2: 0, replicate 3: 0.

Window marks: median round trip 136 ms; PMD2X frames per second in a window 19.85 .. 19.91. Windows with a mark slower than 500 ms or not timed (listed, not removed; the bound is the round trip over the window):

| Replicate | Cell | Mark round trips, ms (start, end) | R_a | Bound on R_a from the mark |
|---|---|---|---|---|
| 1 | qwen3-8b-awq/c16/o128 | 1260, 154 | 1.01496 | 0.70% |
| 1 | noengine-1 | 2684, 181 | 1.53604 | 0.89% |
| 2 | qwen3-8b-awq/c1/o128 | not recorded, 268 | 1.02097 | 0.15% |

### Q1a: R_a = counter / (16-pin + slot) per cell and replicate, and the equivalence test

Reference cell `qwen3-1.7b-bf16/c16/o128`: R_ref = 1.02120, 1.02066, 1.02211, 1.02067 (night 4: its reference repeat), 1.02107 (night 5: its reference repeat), 1.02072 (night 6: its reference repeat). Margin: ±log(1.05) = ±0.0488; t(0.95, df 2) = 2.920. d = log(R_cell / R_ref) inside a replicate.

A night of named cells does not hold the grid's reference cell: in every reading below its cells are paired with the one reference repeat of the same night. "–" = the cell is not in that night's plan. A cell measured again has its own n, df and t, not df 2 (table of cells measured again).

| Cell | R_a rep 1 | R_a rep 2 | R_a rep 3 | R_a night 4 | R_a night 5 | R_a night 6 | n | mean d | sd d | 90% interval of d | within ±0.0488 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| llama-3.1-8b-fp8/c1/o1024 | 1.02569 | 1.02575 | 1.02372 | – | – | – | 3 | +0.0036 | 0.0018 | +0.0006 .. +0.0067 | yes |
| llama-3.1-8b-fp8/c1/o128 | no usable window | no usable window | 1.02538 | no usable window | 1.02463 | 1.02366 | 3 | +0.0032 | 0.0003 | +0.0027 .. +0.0037 | yes |
| llama-3.1-8b-fp8/c16/o1024 | 1.02272 | 1.02111 | 1.02074 | – | – | – | 3 | +0.0002 | 0.0014 | -0.0022 .. +0.0026 | yes |
| llama-3.1-8b-fp8/c16/o128 | 1.02127 | 1.02048 | 1.01816 | – | – | – | 3 | -0.0013 | 0.0022 | -0.0050 .. +0.0024 | yes |
| llama-3.1-8b-fp8/cmax/o1024 | 1.02010 | 1.01991 | 1.01839 | – | – | – | 3 | -0.0018 | 0.0016 | -0.0045 .. +0.0009 | yes |
| llama-3.1-8b-fp8/cmax/o128 | 1.01941 | 1.01828 | 1.01877 | – | – | – | 3 | -0.0025 | 0.0008 | -0.0037 .. -0.0012 | yes |
| qwen3-1.7b-bf16/c1/o1024 | 1.02206 | 1.02157 | 1.02192 | – | – | – | 3 | +0.0005 | 0.0006 | -0.0005 .. +0.0015 | yes |
| qwen3-1.7b-bf16/c1/o128 | 1.02116 | 1.02292 | 1.02220 | – | – | – | 3 | +0.0008 | 0.0013 | -0.0014 .. +0.0029 | yes |
| qwen3-1.7b-bf16/c16/o1024 | 1.02181 | 1.02170 | 1.02226 | – | – | – | 3 | +0.0006 | 0.0004 | -0.0001 .. +0.0013 | yes |
| qwen3-1.7b-bf16/cmax/o1024 | 1.01656 | 1.01746 | 1.01795 | – | – | – | 3 | -0.0039 | 0.0007 | -0.0051 .. -0.0027 | yes |
| qwen3-1.7b-bf16/cmax/o128 | 1.01295 | 1.01549 | 1.01467 | – | – | – | 3 | -0.0068 | 0.0016 | -0.0095 .. -0.0042 | yes |
| qwen3-1.7b-bf16/open10 | 1.02587 | 1.02873 | 1.02739 | – | – | – | 3 | +0.0059 | 0.0018 | +0.0029 .. +0.0088 | yes |
| qwen3-1.7b-bf16/open30 | 1.02206 | 1.02318 | 1.02381 | – | – | – | 3 | +0.0017 | 0.0008 | +0.0003 .. +0.0030 | yes |
| qwen3-1.7b-bf16/open70 | 1.01724 | 1.01649 | 1.01795 | – | – | – | 3 | -0.0040 | 0.0001 | -0.0042 .. -0.0038 | yes |
| qwen3-4b-bf16/c1/o1024 | 1.02050 | 1.01859 | 1.01796 | – | – | – | 3 | -0.0023 | 0.0017 | -0.0051 .. +0.0006 | yes |
| qwen3-4b-bf16/c1/o128 | 1.01948 | 1.01888 | 1.01839 | – | – | – | 3 | -0.0024 | 0.0011 | -0.0042 .. -0.0005 | yes |
| qwen3-4b-bf16/c16/o1024 | 1.02045 | 1.02105 | 1.01956 | – | – | – | 3 | -0.0010 | 0.0015 | -0.0034 .. +0.0015 | yes |
| qwen3-4b-bf16/c16/o128 | 1.02022 | 1.01950 | 1.01913 | – | – | – | 3 | -0.0017 | 0.0011 | -0.0035 .. +0.0002 | yes |
| qwen3-4b-bf16/cmax/o1024 | 1.01765 | 1.01634 | 1.01783 | – | – | – | 3 | -0.0040 | 0.0004 | -0.0047 .. -0.0033 | yes |
| qwen3-4b-bf16/cmax/o128 | 1.01487 | 1.01593 | 1.01543 | – | – | – | 3 | -0.0058 | 0.0010 | -0.0075 .. -0.0041 | yes |
| qwen3-8b-awq/c1/o1024 | 1.02199 | 1.02137 | 1.01978 | – | – | – | 3 | -0.0003 | 0.0017 | -0.0032 .. +0.0027 | yes |
| qwen3-8b-awq/c1/o128 | 1.02125 | 1.02097 | 1.02015 | – | – | – | 3 | -0.0005 | 0.0012 | -0.0026 .. +0.0015 | yes |
| qwen3-8b-awq/c16/o1024 | 1.01445 | 1.01491 | 1.01438 | – | – | – | 3 | -0.0066 | 0.0010 | -0.0083 .. -0.0050 | yes |
| qwen3-8b-awq/c16/o128 | 1.01496 | 1.01628 | 1.01417 | – | – | – | 3 | -0.0061 | 0.0017 | -0.0090 .. -0.0031 | yes |
| qwen3-8b-awq/cmax/o1024 | 1.01588 | 1.01516 | 1.01395 | – | – | – | 3 | -0.0062 | 0.0016 | -0.0088 .. -0.0036 | yes |
| qwen3-8b-awq/cmax/o128 | 1.01599 | 1.01513 | 1.01424 | – | – | – | 3 | -0.0061 | 0.0014 | -0.0085 .. -0.0037 | yes |
| qwen3-8b-fp8/c1/o1024 | 1.02506 | 1.02620 | 1.02475 | – | – | – | 3 | +0.0039 | 0.0014 | +0.0015 .. +0.0063 | yes |
| qwen3-8b-fp8/c1/o128 | 1.02630 | 1.02645 | 1.02508 | – | – | – | 3 | +0.0045 | 0.0014 | +0.0021 .. +0.0069 | yes |
| qwen3-8b-fp8/c16/o1024 | 1.02247 | 1.02256 | 1.02176 | – | – | – | 3 | +0.0009 | 0.0011 | -0.0010 .. +0.0028 | yes |
| qwen3-8b-fp8/c16/o128 | 1.02058 | 1.02207 | 1.02109 | – | – | – | 3 | -0.0001 | 0.0013 | -0.0022 .. +0.0021 | yes |
| qwen3-8b-fp8/cmax/o1024 | 1.02157 | 1.02410 | 1.02188 | – | – | – | 3 | +0.0012 | 0.0019 | -0.0021 .. +0.0044 | yes |
| qwen3-8b-fp8/cmax/o128 | 1.02049 | 1.02073 | 1.02066 | – | – | – | 3 | -0.0007 | 0.0007 | -0.0019 .. +0.0006 | yes |
| qwen3-8b-fp8/open10 | 1.03033 | 1.03257 | 1.03204 | – | – | – | 3 | +0.0101 | 0.0014 | +0.0077 .. +0.0124 | yes |
| qwen3-8b-fp8/open30 | 1.02639 | 1.02523 | 1.02551 | – | – | – | 3 | +0.0043 | 0.0009 | +0.0028 .. +0.0058 | yes |
| qwen3-8b-fp8/open70 | 1.02247 | 1.02415 | 1.02431 | – | – | – | 3 | +0.0023 | 0.0011 | +0.0004 .. +0.0041 | yes |

| Reading | Core cells | With all replicates | Inside the margin | Widest interval end | max / min of cell means | Contrast d (90% interval) | Contrast outside ±0.0723 |
|---|---|---|---|---|---|---|---|
| 16-pin + slot, reference = grid cell (primary) | 35 | 34 | 35 of 35 testable, 0 not testable | 0.0124 (qwen3-8b-fp8/open10) | 1.0170 (1.0144 .. 1.0316) | -0.0004 (-0.0016 .. +0.0008) | no |
| 16-pin + slot, reference = mean of the 4 reference measurements | 35 | 34 | 35 of 35 testable, 0 not testable | 0.0113 (qwen3-8b-fp8/open10) | 1.0170 (1.0144 .. 1.0316) | -0.0004 (-0.0016 .. +0.0008) | no |
| 16-pin only (no channel 7), reference = grid cell | 35 | 34 | 35 of 35 testable, 0 not testable | 0.0161 (qwen3-8b-fp8/open10) | 1.0216 (1.0216 .. 1.0437) | -0.0013 (-0.0025 .. -0.0001) | no |
| primary with the excluded cells put back (sensitivity only) | 35 | 35 | 35 of 35 testable, 0 not testable | 0.0124 (qwen3-8b-fp8/open10) | 1.0170 (1.0144 .. 1.0316) | -0.0004 (-0.0016 .. +0.0008) | no |

### Q1a: cells measured again in nights of their own

Rule, fixed before these nights (the report's "Open" item 1 of 2026-12-23): every window of the cell is listed with its NVML bits; the cell is tested on the windows that section 6 does not exclude if at least three exist; with fewer it is not tested and is reported as the protocol's power-cap stratum. No window is run again because of its bits.

| Cell | Night | Night holds | NVML clock-event reasons, raw | Bits beyond 0x401 | 1 Hz samples with the cap bit | Excluded | R_a | Reference of that night | R_ref | d | d against `sentinel-0` of that night | counter W | tokens/s | J/tok counter |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| llama-3.1-8b-fp8/c1/o128 | 1 | the whole grid | 1028 | software power cap | 0.5% | yes: throttle or cap: NVML clock-event bits 0x4 (software power cap), in 0.5% of the 1 Hz samples | 1.02612 | grid cell | 1.02120 | +0.0048 | +0.0031 | 230.1 | 95.0 | 2.4222 |
| llama-3.1-8b-fp8/c1/o128 | 2 | the whole grid | 1028 | software power cap | 1.6% | yes: throttle or cap: NVML clock-event bits 0x4 (software power cap), in 1.6% of the 1 Hz samples | 1.02583 | grid cell | 1.02066 | +0.0051 | +0.0027 | 228.8 | 95.0 | 2.4096 |
| llama-3.1-8b-fp8/c1/o128 | 3 | the whole grid | 1024 | none | 0.0% | no | 1.02538 | grid cell | 1.02211 | +0.0032 | +0.0024 | 232.5 | 94.9 | 2.4494 |
| llama-3.1-8b-fp8/c1/o128 | 4 | the named cells | 1028 | software power cap | 1.1% | yes: throttle or cap: NVML clock-event bits 0x4 (software power cap), in 1.1% of the 1 Hz samples | 1.02446 | reference repeat | 1.02067 | +0.0037 | +0.0037 | 233.2 | 94.9 | 2.4570 |
| llama-3.1-8b-fp8/c1/o128 | 5 | the named cells | 1024 | none | 0.0% | no | 1.02463 | reference repeat | 1.02107 | +0.0035 | +0.0035 | 233.2 | 94.9 | 2.4572 |
| llama-3.1-8b-fp8/c1/o128 | 6 | the named cells | 1024 | none | 0.0% | no | 1.02366 | reference repeat | 1.02072 | +0.0029 | +0.0029 | 231.3 | 94.9 | 2.4366 |

`llama-3.1-8b-fp8/c1/o128`: 6 of 6 planned windows measured, 3 of them clean, 3 usable (clean, with a usable reference in the same night), the cap bit in 3. Tested on the usable ones: n = 3, df = 2, t = 2.920, mean d +0.0032, sd 0.0003, 90% interval +0.0027 .. +0.0037, within ±0.0488: yes.

Sensitivity, not the rule: the clean windows each against `sentinel-0` of their own night (the same kind of reference in whole replicates and in nights of named cells): n = 3, mean d +0.0029, sd 0.0005, 90% interval +0.0021 .. +0.0038.

Every window, the excluded ones too, against `sentinel-0` of its own night (description: section 6 keeps a window with the bit out of the test): n = 6, t = 2.015, mean d +0.0030, sd 0.0005, 90% interval +0.0027 .. +0.0034. The 3 windows with the cap bit: mean d +0.0032; the 3 without: mean d +0.0029.

### The software power cap bit in the 1 Hz log (description, no rule)

`nvml_1hz.csv.gz` of nights 1, 2, 3, 4, 5, 6: 8 of 41,918 samples carry bit 0x4. A window's `event_reasons_or` is the OR of its samples, so one sample excludes the window.

| Night | Counter W at the sample | Where |
|---|---|---|
| 1 | 230.6 | inside the window of llama-3.1-8b-fp8/c1/o128, second 170 |
| 1 | 230.5 | outside every window, 30 s before the window of llama-3.1-8b-fp8/c1/o1024 |
| 2 | 223.2 | inside the window of llama-3.1-8b-fp8/c1/o128, second 5 |
| 2 | 227.7 | inside the window of llama-3.1-8b-fp8/c1/o128, second 94 |
| 2 | 229.1 | inside the window of llama-3.1-8b-fp8/c1/o128, second 153 |
| 3 | 230.8 | outside every window, 10 s before the window of llama-3.1-8b-fp8/c1/o128 |
| 4 | 231.3 | inside the window of llama-3.1-8b-fp8/c1/o128, second 65 |
| 4 | 233.1 | inside the window of llama-3.1-8b-fp8/c1/o128, second 154 |

Every window of the cells the bit was seen at or just before:

| Cell | Night | 1 Hz samples in the window | With the bit | Raw reasons of the row | R_a | counter W | tokens/s |
|---|---|---|---|---|---|---|---|
| llama-3.1-8b-fp8/c1/o1024 | 1 | 185 | 0 | 1024 | 1.02569 | 231.5 | 95.5 |
| llama-3.1-8b-fp8/c1/o1024 | 2 | 188 | 0 | 1024 | 1.02575 | 231.5 | 95.5 |
| llama-3.1-8b-fp8/c1/o1024 | 3 | 189 | 0 | 1024 | 1.02372 | 229.6 | 95.5 |
| llama-3.1-8b-fp8/c1/o128 | 1 | 185 | 1 | 1028 | 1.02612 | 230.1 | 95.0 |
| llama-3.1-8b-fp8/c1/o128 | 2 | 188 | 3 | 1028 | 1.02583 | 228.8 | 95.0 |
| llama-3.1-8b-fp8/c1/o128 | 3 | 191 | 0 | 1024 | 1.02538 | 232.5 | 94.9 |
| llama-3.1-8b-fp8/c1/o128 | 4 | 180 | 2 | 1028 | 1.02446 | 233.2 | 94.9 |
| llama-3.1-8b-fp8/c1/o128 | 5 | 180 | 0 | 1024 | 1.02463 | 233.2 | 94.9 |
| llama-3.1-8b-fp8/c1/o128 | 6 | 180 | 0 | 1024 | 1.02366 | 231.3 | 94.9 |

In these 9 windows: 6 of 1,666 samples (0.36%), 3 windows with at least one.

### Nights of named cells next to the whole replicates (description, no rule)

The first reference repeat (`sentinel-0`, the first loaded cell of every night):

| Night | Night holds | R_a | counter W | DC W | tokens/s | J/tok counter | J/tok wall | hottest, C |
|---|---|---|---|---|---|---|---|---|
| 1 | the whole grid | 1.02297 | 244.6 | 239.1 | 2378 | 0.10289 | 0.15237 | 66 |
| 2 | the whole grid | 1.02307 | 244.8 | 239.3 | 2382 | 0.10278 | 0.15198 | 66 |
| 3 | the whole grid | 1.02288 | 244.8 | 239.3 | 2384 | 0.10266 | 0.15247 | 65 |
| 4 | the named cells | 1.02067 | 247.1 | 242.1 | 2377 | 0.10393 | 0.15431 | 67 |
| 5 | the named cells | 1.02107 | 246.9 | 241.8 | 2374 | 0.10401 | 0.15447 | 68 |
| 6 | the named cells | 1.02072 | 247.8 | 242.8 | 2384 | 0.10397 | 0.15478 | 67 |

Mean of the nights of named cells against the mean of the whole replicates: R_a -0.21%, counter W +1.04%, DC W +1.25%, tokens/s -0.12%, J/token counter +1.16%, J/token wall +1.47%.

Idle and no-engine windows of the nights of named cells (300 s; in no fit):

| Night | Cell | counter W | DC W | counter − DC, W | R_a | wall W | hottest, C |
|---|---|---|---|---|---|---|---|
| 4 | noengine-0 | 16.99 | 10.96 | 6.03 | 1.550 | 69.2 | 33 |
| 4 | llama-3.1-8b-fp8/idle | 17.32 | 11.50 | 5.82 | 1.506 | 78.6 | 46 |
| 4 | noengine-1 | 17.11 | 11.03 | 6.08 | 1.552 | 69.7 | 35 |
| 5 | noengine-0 | 17.11 | 10.97 | 6.14 | 1.559 | 69.5 | 33 |
| 5 | llama-3.1-8b-fp8/idle | 17.37 | 11.61 | 5.77 | 1.497 | 79.2 | 46 |
| 5 | noengine-1 | 16.91 | 11.04 | 5.87 | 1.532 | 69.6 | 34 |
| 6 | noengine-0 | 16.88 | 10.97 | 5.91 | 1.539 | 69.5 | 33 |
| 6 | llama-3.1-8b-fp8/idle | 17.18 | 11.26 | 5.92 | 1.526 | 79.1 | 38 |
| 6 | noengine-1 | 17.18 | 11.41 | 5.77 | 1.505 | 70.5 | 41 |

Range over the 21 such windows of the whole replicates: counter 16.83 .. 17.34 W, DC 10.40 .. 11.33 W, difference 5.87 .. 6.49 W, R_a 1.519 .. 1.624.

Range over the 9 such windows of the nights of named cells: counter 16.88 .. 17.37 W, DC 10.96 .. 11.61 W, difference 5.77 .. 6.14 W, R_a 1.497 .. 1.559.

Over the 15 windows of the nights of named cells: largest clock rate difference 0.0039% (limit 0.05%), largest PMD2X gap 0.061 s, largest wire current 4250 mA (limit 9500), hottest 68 C, request errors 0, missed 1 Hz plug reads 0.

### Q1a, affine reading: counter W = a + b × DC W

| Fit | Windows | DC range, W | a, W: rep 1, rep 2, rep 3 | a mean (90% t-interval) | b: rep 1, rep 2, rep 3 | b mean (90% t-interval) | pooled a, b | pooled residual sd, W |
|---|---|---|---|---|---|---|---|---|
| all windows, DC = 16-pin + slot | 136 | 10 .. 289 | 6.17, 6.26, 6.25 | 6.23 (6.14 .. 6.31) | 0.9952, 0.9950, 0.9946 | 0.9949 (0.9944 .. 0.9954) | 6.23, 0.9949 | 0.38 |
| load windows only | 115 | 168 .. 289 | 8.56, 9.37, 9.67 | 9.20 (8.24 .. 10.16) | 0.9855, 0.9824, 0.9808 | 0.9829 (0.9789 .. 0.9870) | 9.19, 0.9830 | 0.29 |
| all windows, DC = 16-pin only | 136 | 10 .. 287 | 6.43, 6.52, 6.51 | 6.49 (6.41 .. 6.57) | 1.0023, 1.0021, 1.0018 | 1.0021 (1.0016 .. 1.0025) | 6.49, 1.0021 | 0.54 |
| idle and no-engine windows only | 21 | 10 .. 11 | 11.71, 13.34, 11.43 | 12.16 (10.42 .. 13.90) | 0.4867, 0.3406, 0.5142 | 0.4472 (0.2898 .. 0.6045) | 12.29, 0.4359 | 0.07 |

Idle and no-engine windows (300 s):

| Replicate | Cell | counter W | DC W | counter − DC, W | R_a | wall W |
|---|---|---|---|---|---|---|
| 1 | noengine-0 | 16.85 | 10.57 | 6.28 | 1.594 | 68.6 |
| 1 | qwen3-4b-bf16/idle | 17.30 | 11.30 | 6.00 | 1.530 | 78.4 |
| 1 | llama-3.1-8b-fp8/idle | 17.14 | 11.27 | 5.87 | 1.521 | 77.7 |
| 1 | qwen3-1.7b-bf16/idle | 17.14 | 11.27 | 5.88 | 1.522 | 74.3 |
| 1 | qwen3-8b-fp8/idle | 17.20 | 11.14 | 6.05 | 1.543 | 75.9 |
| 1 | qwen3-8b-awq/idle | 17.15 | 11.25 | 5.91 | 1.525 | 75.2 |
| 1 | noengine-1 | 17.11 | 11.14 | 5.97 | 1.536 | 70.0 |
| 2 | noengine-0 | 16.89 | 10.40 | 6.49 | 1.624 | 67.2 |
| 2 | qwen3-1.7b-bf16/idle | 17.21 | 11.32 | 5.89 | 1.520 | 75.5 |
| 2 | qwen3-8b-fp8/idle | 17.19 | 11.05 | 6.14 | 1.556 | 76.5 |
| 2 | llama-3.1-8b-fp8/idle | 17.26 | 11.28 | 5.98 | 1.530 | 78.7 |
| 2 | qwen3-8b-awq/idle | 17.13 | 11.25 | 5.88 | 1.523 | 76.5 |
| 2 | qwen3-4b-bf16/idle | 17.07 | 10.97 | 6.10 | 1.556 | 77.2 |
| 2 | noengine-1 | 17.02 | 11.13 | 5.89 | 1.529 | 72.2 |
| 3 | noengine-0 | 16.83 | 10.50 | 6.34 | 1.604 | 68.7 |
| 3 | qwen3-1.7b-bf16/idle | 17.26 | 11.28 | 5.99 | 1.531 | 75.7 |
| 3 | qwen3-8b-fp8/idle | 17.15 | 11.14 | 6.01 | 1.539 | 77.3 |
| 3 | qwen3-4b-bf16/idle | 17.13 | 11.05 | 6.08 | 1.550 | 77.2 |
| 3 | llama-3.1-8b-fp8/idle | 17.21 | 11.33 | 5.88 | 1.519 | 76.9 |
| 3 | qwen3-8b-awq/idle | 17.34 | 11.32 | 6.02 | 1.532 | 76.9 |
| 3 | noengine-1 | 17.08 | 11.19 | 5.89 | 1.526 | 71.4 |

### Q1b: P_wall = a + b × P_NVML, one regime held out at a time

| Reading | Regimes | Windows | Median abs error, windows | Max abs error, one window | Median of regime means | Worst regime mean | a, W | b | Rule (median < 5%, max < 10%) |
|---|---|---|---|---|---|---|---|---|---|
| primary: 1 Hz integral, plug counter where reads were missed (item 12); idle cells in training | 21 | 115 | 1.36% | 4.87% | 1.23% | 4.32% | 52.1 | 1.234 | met |
| strict: cells with missed reads dropped; idle cells in training | 21 | 80 | 1.57% | 4.67% | 1.18% | 4.23% | 53.0 | 1.235 | met |
| plug counter for every cell; idle cells in training | 21 | 114 | 1.36% | 4.58% | 1.29% | 3.88% | 51.7 | 1.227 | met |
| primary wall reading, load cells only in training | 21 | 115 | 1.24% | 4.33% | 1.24% | 3.72% | 21.7 | 1.355 | met |

Load-only line (21.7 W + 1.355 × P_NVML) carried down to the 21 idle and no-engine windows: mean error -39.8%, largest 42.7% (description, not part of the rule).
Plug counter against the 1 Hz integral on the 96 windows with no missed read: mean -0.88%, sd 0.44%, range -2.09% .. +0.01%.

Primary reading, per held-out regime:

| Regime | Windows | counter W | wall W | mean error | mean abs error | max abs error |
|---|---|---|---|---|---|---|
| llama-3.1-8b-fp8/c1 | 4 | 231.3 | 329.9 | +2.38% | 2.38% | 3.61% |
| llama-3.1-8b-fp8/c16 | 6 | 250.0 | 358.8 | +0.54% | 0.61% | 1.83% |
| llama-3.1-8b-fp8/c24 | 6 | 255.5 | 366.9 | +0.15% | 0.49% | 1.05% |
| qwen3-1.7b-bf16/c1 | 6 | 243.3 | 347.7 | +1.39% | 1.47% | 2.47% |
| qwen3-1.7b-bf16/c16 | 15 | 245.0 | 362.7 | -2.60% | 2.60% | 3.12% |
| qwen3-1.7b-bf16/c64 | 6 | 286.3 | 422.3 | -4.32% | 4.32% | 4.87% |
| qwen3-1.7b-bf16/open10 | 3 | 210.5 | 311.5 | +0.13% | 0.65% | 1.17% |
| qwen3-1.7b-bf16/open30 | 3 | 233.6 | 344.5 | -1.23% | 1.23% | 1.60% |
| qwen3-1.7b-bf16/open70 | 3 | 272.9 | 402.2 | -3.41% | 3.41% | 3.70% |
| qwen3-4b-bf16/c1 | 6 | 260.0 | 362.0 | +3.19% | 3.19% | 4.08% |
| qwen3-4b-bf16/c16 | 6 | 258.3 | 367.1 | +1.07% | 1.07% | 1.99% |
| qwen3-4b-bf16/c28 | 6 | 276.9 | 395.0 | -0.33% | 0.42% | 0.88% |
| qwen3-8b-awq/c1 | 6 | 244.9 | 347.7 | +2.03% | 2.03% | 3.57% |
| qwen3-8b-awq/c16 | 6 | 275.0 | 391.3 | +0.03% | 0.41% | 0.85% |
| qwen3-8b-awq/c36 | 6 | 286.0 | 402.9 | +0.59% | 0.72% | 1.63% |
| qwen3-8b-fp8/c1 | 6 | 221.7 | 320.6 | +1.64% | 1.66% | 2.27% |
| qwen3-8b-fp8/c16 | 6 | 242.9 | 349.9 | +0.60% | 0.66% | 1.71% |
| qwen3-8b-fp8/c18 | 6 | 248.5 | 357.5 | +0.40% | 0.42% | 1.18% |
| qwen3-8b-fp8/open10 | 3 | 178.2 | 264.3 | +3.02% | 3.02% | 3.60% |
| qwen3-8b-fp8/open30 | 3 | 221.7 | 320.0 | +1.80% | 1.80% | 2.76% |
| qwen3-8b-fp8/open70 | 3 | 235.9 | 339.3 | +1.16% | 1.16% | 1.97% |

### Drift inside a replicate: the reference cell at the start, middle and end

| Replicate | R_a start, middle, end | grid cell R_a | R_a end vs start | counter W end vs start | J/token (counter) end vs start | J/token (wall) end vs start | tokens/s end vs start | R_a range of the 4 | J/token (counter) range of the 4 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1.02297, 1.02239, 1.02186 | 1.02120 | -0.11% | +0.72% | +0.57% | -0.21% | +0.14% | 0.17% | 1.02% |
| 2 | 1.02307, 1.02243, 1.02158 | 1.02066 | -0.15% | +0.47% | +0.62% | +1.21% | -0.15% | 0.24% | 1.12% |
| 3 | 1.02288, 1.02257, 1.02134 | 1.02211 | -0.15% | +0.43% | +0.67% | +0.80% | -0.23% | 0.15% | 1.24% |

### J per output token: mean over the replicates, spread as CV (sd / mean) and range

| Cell | n | tokens/s | counter W | J/tok counter | CV | J/tok DC | CV | J/tok wall | CV | wall range |
|---|---|---|---|---|---|---|---|---|---|---|
| llama-3.1-8b-fp8/c1/o1024 | 3 | 95 | 231 | 2.4179 | 0.48% | 2.3588 | 0.37% | 3.4444 | 0.75% | 3.4168 .. 3.4679 |
| llama-3.1-8b-fp8/c1/o128 | 1 | 95 | 232 | 2.4494 | n/a | 2.3887 | n/a | 3.5082 | n/a | 3.5082 .. 3.5082 |
| llama-3.1-8b-fp8/c16/o1024 | 3 | 1254 | 248 | 0.1980 | 0.21% | 0.1939 | 0.19% | 0.2835 | 0.77% | 0.2812 .. 0.2856 |
| llama-3.1-8b-fp8/c16/o128 | 3 | 1107 | 252 | 0.2273 | 0.19% | 0.2228 | 0.03% | 0.3270 | 0.22% | 0.3262 .. 0.3275 |
| llama-3.1-8b-fp8/cmax/o1024 | 3 | 1704 | 252 | 0.1481 | 0.10% | 0.1452 | 0.11% | 0.2128 | 0.83% | 0.2110 .. 0.2145 |
| llama-3.1-8b-fp8/cmax/o128 | 3 | 1471 | 259 | 0.1759 | 0.36% | 0.1727 | 0.41% | 0.2525 | 0.59% | 0.2511 .. 0.2541 |
| qwen3-1.7b-bf16/c1/o1024 | 3 | 207 | 244 | 1.1812 | 0.05% | 1.1559 | 0.04% | 1.6910 | 1.36% | 1.6685 .. 1.7146 |
| qwen3-1.7b-bf16/c1/o128 | 3 | 206 | 242 | 1.1729 | 0.74% | 1.1475 | 0.81% | 1.6741 | 1.25% | 1.6500 .. 1.6879 |
| qwen3-1.7b-bf16/c16/o1024 | 3 | 2345 | 240 | 0.1025 | 0.07% | 0.1003 | 0.10% | 0.1509 | 0.45% | 0.1502 .. 0.1516 |
| qwen3-1.7b-bf16/c16/o128 | 3 | 2382 | 248 | 0.1039 | 0.01% | 0.1018 | 0.07% | 0.1541 | 0.16% | 0.1538 .. 0.1543 |
| qwen3-1.7b-bf16/cmax/o1024 | 3 | 5191 | 281 | 0.0541 | 0.20% | 0.0532 | 0.26% | 0.0799 | 0.64% | 0.0796 .. 0.0805 |
| qwen3-1.7b-bf16/cmax/o128 | 3 | 5460 | 292 | 0.0534 | 0.10% | 0.0527 | 0.23% | 0.0787 | 0.76% | 0.0780 .. 0.0791 |
| qwen3-1.7b-bf16/open10 | 3 | 626 | 211 | 0.3363 | 1.47% | 0.3274 | 1.50% | 0.4977 | 1.50% | 0.4914 .. 0.5059 |
| qwen3-1.7b-bf16/open30 | 3 | 1808 | 234 | 0.1293 | 3.41% | 0.1264 | 3.33% | 0.1908 | 3.70% | 0.1826 .. 0.1952 |
| qwen3-1.7b-bf16/open70 | 3 | 4304 | 273 | 0.0634 | 1.65% | 0.0624 | 1.68% | 0.0935 | 1.46% | 0.0919 .. 0.0944 |
| qwen3-4b-bf16/c1/o1024 | 3 | 99 | 260 | 2.6362 | 0.42% | 2.5870 | 0.55% | 3.6732 | 1.15% | 3.6246 .. 3.6993 |
| qwen3-4b-bf16/c1/o128 | 3 | 98 | 260 | 2.6522 | 0.11% | 2.6030 | 0.06% | 3.6912 | 0.56% | 3.6675 .. 3.7035 |
| qwen3-4b-bf16/c16/o1024 | 3 | 1241 | 252 | 0.2035 | 0.71% | 0.1995 | 0.77% | 0.2901 | 0.79% | 0.2876 .. 0.2920 |
| qwen3-4b-bf16/c16/o128 | 3 | 1154 | 264 | 0.2289 | 0.27% | 0.2245 | 0.21% | 0.3245 | 0.70% | 0.3223 .. 0.3268 |
| qwen3-4b-bf16/cmax/o1024 | 3 | 1848 | 269 | 0.1455 | 0.22% | 0.1431 | 0.29% | 0.2081 | 0.25% | 0.2077 .. 0.2087 |
| qwen3-4b-bf16/cmax/o128 | 3 | 1686 | 285 | 0.1689 | 0.20% | 0.1663 | 0.20% | 0.2404 | 0.62% | 0.2388 .. 0.2417 |
| qwen3-8b-awq/c1/o1024 | 3 | 145 | 245 | 1.6926 | 0.63% | 1.6578 | 0.72% | 2.3957 | 1.61% | 2.3518 .. 2.4244 |
| qwen3-8b-awq/c1/o128 | 3 | 141 | 245 | 1.7355 | 0.12% | 1.7002 | 0.16% | 2.4709 | 0.41% | 2.4618 .. 2.4818 |
| qwen3-8b-awq/c16/o1024 | 3 | 1649 | 275 | 0.1670 | 0.10% | 0.1646 | 0.12% | 0.2373 | 0.81% | 0.2355 .. 0.2393 |
| qwen3-8b-awq/c16/o128 | 3 | 1277 | 275 | 0.2150 | 0.21% | 0.2118 | 0.31% | 0.3065 | 0.55% | 0.3049 .. 0.3082 |
| qwen3-8b-awq/cmax/o1024 | 3 | 2202 | 288 | 0.1307 | 0.03% | 0.1288 | 0.13% | 0.1840 | 0.93% | 0.1820 .. 0.1852 |
| qwen3-8b-awq/cmax/o128 | 3 | 1585 | 284 | 0.1793 | 0.16% | 0.1766 | 0.20% | 0.2527 | 0.81% | 0.2505 .. 0.2545 |
| qwen3-8b-fp8/c1/o1024 | 3 | 91 | 221 | 2.4299 | 0.18% | 2.3699 | 0.11% | 3.5285 | 1.30% | 3.4955 .. 3.5811 |
| qwen3-8b-fp8/c1/o128 | 3 | 91 | 222 | 2.4491 | 0.08% | 2.3872 | 0.05% | 3.5289 | 0.15% | 3.5227 .. 3.5320 |
| qwen3-8b-fp8/c16/o1024 | 3 | 1180 | 240 | 0.2036 | 0.22% | 0.1992 | 0.19% | 0.2928 | 0.64% | 0.2906 .. 0.2940 |
| qwen3-8b-fp8/c16/o128 | 3 | 1042 | 246 | 0.2357 | 0.58% | 0.2308 | 0.52% | 0.3401 | 0.60% | 0.3386 .. 0.3424 |
| qwen3-8b-fp8/cmax/o1024 | 3 | 1298 | 244 | 0.1883 | 0.69% | 0.1841 | 0.82% | 0.2705 | 0.98% | 0.2675 .. 0.2723 |
| qwen3-8b-fp8/cmax/o128 | 3 | 1155 | 253 | 0.2188 | 0.81% | 0.2143 | 0.80% | 0.3150 | 0.91% | 0.3133 .. 0.3183 |
| qwen3-8b-fp8/open10 | 3 | 131 | 178 | 1.3896 | 16.10% | 1.3472 | 16.22% | 2.0605 | 16.04% | 1.7979 .. 2.4317 |
| qwen3-8b-fp8/open30 | 3 | 390 | 222 | 0.5732 | 10.87% | 0.5588 | 10.81% | 0.8279 | 11.49% | 0.7648 .. 0.9372 |
| qwen3-8b-fp8/open70 | 3 | 875 | 236 | 0.2702 | 5.26% | 0.2639 | 5.22% | 0.3887 | 5.61% | 0.3744 .. 0.4138 |
