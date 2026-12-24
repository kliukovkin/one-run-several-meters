# E1 measurement protocol v1 (2026-12-01, after model council)

Replaces v0. Council summary and decision table: `claude/energy-e1-council-2026-12-01.md`.

## 0. Positioning (narrowed)

Constraining prior work: arXiv 2611.18570 (SLR, 123 studies; codes tool and "external hardware used" only), 2610.39846 (TokWatt; boundary flags only), 2509.22092 (Fischer; CodeCarbon vs wall meter, LLM on Ollama, start/end readings), 2512.12801 (PIE-P; NVML vs Watts Up Pro), 2609.29707 (Luo; GPU share of IPMI system energy ~55–60%, roughly stable across request rates), 2611.22160 (Pasianotto; GPU share 31–58% across configurations), Dauner et al. HotCarbon 2026 paper-46 (consumer desktop + Shelly; NVML counter under-reads at short intervals; NAS benchmarks), 2312.02741 (Yang, Adamek, Armour; nvidia-smi vs ElmorLabs PMD; not LLM), 2504.17883 (PowerSensor3), 2611.40821 (Wattribution), 2505.15631 (energy-aware NAS benchmark guidelines). To check and add before the draft: ML.ENERGY/Zeus (2505.06371, 2601.22076); Samsi et al. 2023; Fernandez et al. 2025; Jay et al. CCGrid 2023; Burtscher et al. 2014; Schöne et al. and Raffin & Trystram (AMD RAPL); MLPerf Power (HPCA 2025); Cao et al. 2020.

Not claimed: GPU-only misses system energy; the GPU share varies across configurations; first consumer box with a smart plug; NVML is the dominant tool.

Claimed: (a) a fine-grained audit of how LLM-inference energy is measured, linked to (b) measured effect sizes of each practice on J/token on one instrumented consumer Blackwell machine, and (c) a per-layer decomposition of the wall-to-counter gap as a function of serving regime, with open time-resolved traces. Wording for the Luo comparison: "an analogous test on consumer hardware with an AC meter", not "a direct test".

Abstract must say: no meter is calibrated; all claims are relative (ratios and differences across regimes on one machine).

## 1. Questions and decision rules (pre-registered)

**Q1a — counter accuracy, same boundary (primary).** R_a = E_NVML / E_GPU-DC, where E_GPU-DC = 12V-2x6 (PMD2X, sum of wires) + slot power (measured with the slot adapter if installed; otherwise fitted as an intercept, section 3). Primary NVML reading = energy counter differenced over the window.
- "Constant": intersection-union equivalence — every core cell's 90% t-interval of log(R_cell / R_ref) lies within ±log(1.05), where R_ref is a pre-specified reference cell (Qwen3-1.7B, vLLM, c=16, out 128). No multiplicity correction needed (IUT).
- "Varies": the pre-specified contrast Qwen3-1.7B c=1 out 128 vs Qwen3-8B-FP8 c=max out 1,024 has a 90% CI for log ratio entirely outside ±log(1.075).
- Caveats written into the paper: the IUT bound implies max/min ≤ 1.1025; with 3 replicates (df = 2, t = 2.92) a cell passes only if the SD of its log-ratio difference is ≲ 3%. The rule is committed only after night 0 gives a pilot SD; if the pilot SD is too large, replicates per cell are raised and the grid cut, never the margin widened.
- Slot power is a go/no-go for the "constant" verdict: without the slot adapter, a fitted slot intercept is confounded with an NVML offset, so Q1a is reported only as an affine gain/offset result.
- Otherwise inconclusive. Before night 1, the equivalence margin is checked against the measured reference nonlinearity (night 0): if 2× the PMD2X residual nonlinearity exceeds 5%, Q1a is declared not answerable with this instrument and reported as such.

**Q1b — boundary coverage (co-primary).** Wall energy vs software streams. Not tested as a constant ratio (it varies by construction because of the fixed floor and PSU curve). Instead: fit P_wall = a + b·P_NVML + c·P_RAPL on night-0 calibration data; a regime = one model × concurrency cell; for each regime, refit on night 0 plus all other regimes and predict the held-out one. P_NVML and P_RAPL are collinear under load; report the CPU coefficient from the night-0 CPU ladder, not from inference cells. Claim "a fixed affine correction works on this machine" if the median absolute error < 5% and max < 10%; otherwise report which regimes break it.

**Q3 — practice effects (co-primary, tied to the audit).** For each audited practice, the % change in J/token versus the reference method on the same runs: sampling interval (1 s nvidia-smi, 100 ms poll, counter at 100 ms vs ≥ 60 s windows — replicating Dauner's under-read on the 5080), averaged vs instantaneous/sample-buffer power, gross vs net of idle, whole-run vs steady-state window, GPU-only vs GPU+CPU vs wall, CodeCarbon and Zeus at default settings (in separate cells), achieved vs nominal batch. Pre-registered: an effect is material if |effect| ≥ 5% and its 90% CI excludes ±2%. Q3 runs on two models only (Qwen3-1.7B, Qwen3-8B-FP8). Q3 reader variants run in their own cells; core cells run the NVML counter, RAPL, PMD2X and Shelly only. Output: one table "share of papers that do not report X (audit) | effect of X on our machine".

**Q2 — where the gap goes (descriptive).** Per regime: NVML vs GPU-DC; slot; EPS vs RAPL (VRM loss); ATX-24 board share; PSU loss (PMD-total vs Shelly, only for the DC load the PMD sees — SATA/Molex leads checked and listed, unplugged or noted).

**Q4 (clock)** demoted to one demonstration cell and a paragraph.

Pre-registration: thresholds, core grid, reference cell, exclusions and analysis code are frozen in a commit before night 1; the commit hash is timestamped publicly (OpenTimestamps or Zenodo; needs the author's "отправляй") before the first metered run.

## 2. Platform (fixed and recorded)

Native Ubuntu Server 26.04.1 (installed 02.12 on the second SSD as `homeserver`), kernel ≥ 6.12, headless (no display on the RTX 5080). Pinned and recorded per run: kernel, NVIDIA driver (open kernel module noted), CUDA, vBIOS, power limit (default), persistence mode, engine versions and container digests, model HF commit hashes, BIOS, CPU governor/boost/C-state settings, PCIe link gen and width (Gen4 if the slot adapter is used), ASPM. Logged at 1 Hz: GPU temperature, clocks, fan speed, NVML clock-event (throttle) reasons including power cap; CPU frequency; RTT of each Shelly poll. Power-capped cells are a separate stratum.

Safety (nights are unattended): engine stop if any 12V-2x6 wire > 9.5 A; watchdog stops the engine if the PMD2X stream has a gap > 5 s (the current abort must not fail open); GPU and CPU thermal aborts; NVIDIA Xid check in dmesg; disk-space guard; a trap restores the default power limit after the night-0 ladder; BIOS "restore on AC power loss" and an auto-resume of the queue after reboot.

## 3. Meters and streams

| Stream | Boundary | Reading | Notes |
|---|---|---|---|
| NVML energy counter | GPU board (vendor-defined) | window ends only | primary NVML; existence on GeForce Blackwell checked on night 0 (fallback: sample-buffer integral) |
| NVML sample buffer | GPU board | nvmlDeviceGetSamples, drained 1 s | ~20 ms native |
| NVML power poll | GPU board | 10 Hz and 1 Hz, separate cells | read-frequency effect is a Q3 variant |
| nvidia-smi | GPU board | 1 Hz, separate cells | "typical paper" |
| RAPL package | CPU package (modelled on AMD) | powercap, 10 Hz, wrap-handled | |
| PMD2X | DC: 12V-2x6 per wire, 2× EPS, ATX-24 (+ slot via adapter on a PCIe 8-pin input, if bought) | USB serial at its maximum stable rate | rate measured in task 4; timing reference for alignment |
| Shelly Plug US Gen4 | AC, whole box | apower at 1 Hz; aenergy.total at window ends | counter step and update cadence measured in task 4 |
| CodeCarbon, Zeus | as configured by default | own APIs | only in their own cells |

Observer-effect control: on 3 load levels, counter-only cell vs all-readers cell.

Slot power: preferred — ElmorLabs PMD PCIe slot measurement adapter (~$30, routes slot 12 V through a PCIe 8-pin input of the PMD2X; PCIe 4.0 rated, so the GPU runs at Gen4; physical fit in the case to be checked from a photo). Fallback — fit slot power as an explicit intercept term and report both bounds (NVML including vs excluding slot).

## 4. Night 0: characterization and calibration (no inference)

1. Zero-offset log of all PMD2X channels with the GPU cable unloaded, on night 0 only (needs hands). Idle readings before and after every night serve as a drift check.
2. GPU power ladder: 8–10 steady power levels (synthetic constant load; the power limit is used here only as a calibration tool), 2–3 min each → pairwise meter curves, PMD2X residual nonlinearity, PSU efficiency curve η(P_DC), affine model for Q1b.
3. NVML characterization after Yang et al.: square waves of several periods and duty cycles, to find the update period, averaging window and sampled fraction on the RTX 5080; pre-registered prediction of how R_a should depend on duty cycle.
4. CPU ladder (stress-ng levels) for RAPL vs EPS.
5. Shelly checks: counter step, cadence, 1 Hz integral vs counter on plateaus; plus a one-off additivity check with two or three resistive household loads (each alone vs together), done by the author at installation, ~10 minutes.
6. Alignment code: aperiodic step sequence (on-times 2, 3, 5, 7 s, plus a 10 s step) on the GPU, and a non-overlapping CPU code; lags estimated against the PMD2X as time base.
7. Saturation throughput for the open-loop models is measured here and frozen; open-loop rates are not recomputed during core nights.

## 5. Workload grid

Models (fit-tested; dropped with a log entry if KV < 2 GB):

| Model | Precision | Role |
|---|---|---|
| Qwen3-1.7B | BF16 | continuity with paper №1; reference cell |
| Qwen3-4B | BF16 | thinking on/off (ablation) |
| Qwen3-8B | FP8 and AWQ-INT4 | quantization pair |
| GLM-4-9B-0414 | AWQ-INT4 | second Chinese family (kept only if it loads cleanly in the pinned vLLM) |
| Llama-3.1-8B-Instruct | FP8 | non-Chinese reference |

Dropped: Qwen3-30B-A3B in vLLM (4-bit weights ~16–17 GB, does not fit); replaced by one llama.cpp cell with MoE experts offloaded to CPU (Q2 ablation). Dropped: DeepSeek-R1-Distill-7B (fixed output length makes it redundant with Qwen3-4B thinking). Gemma-3-12B moved to optional.

Core grid (vLLM): 6 model-precision points × concurrency {1, 16, max-feasible ≤ 64} × output {128, 1,024} × input 256 = 36 cells. Concurrency levels per model are set from a fit test; achieved running batch and KV utilization are logged and reported instead of nominal concurrency. Staggered request starts (random 0–2 s offsets) to avoid phase-locked power waves.

Open-loop cells (core, 2 models: Qwen3-1.7B, Qwen3-8B-FP8): Poisson arrivals at ~10%, 30%, 70% of the saturated throughput frozen on night 0, output 256 → 6 cells. Core total 42 cells. This is the consumer regime and the analogue of 2609.29707's request-rate axis.

Ablations (night 4): input 4,096 (where feasible); SGLang on 2 models; llama.cpp consumer-default point and the MoE-offload cell; NVFP4 on Qwen3-8B if the pinned vLLM supports it on sm_120; Qwen3-4B thinking on/off; Q3 reader variants and tool cells; observer-effect control; one clock-slew demonstration cell.

Windows: one common steady-state window of ≥ 180 s for every stream in a cell (ratios need identical windows); tokens counted by emission timestamp inside the window. Idle: 300 s per model block with the model loaded and no requests, plus 300 s with no engine — measured as cells under the same window rules. Gross is primary, net secondary.

Order: cells blocked by model, block order and within-block order randomized per night; the reference cell is repeated at block boundaries (start, middle, end of night) to measure within-night drift without mid-block reloads.

Replication: the replicate is an independent engine launch on a different night. Core grid (42 cells × ~6.5 min ≈ 4.5 h, plus 6 model loads and idle blocks ≈ 1.2 h, plus sentinels ≈ 0.3 h → ~6 h) is run once on each of nights 1, 2, 3 → 3 replicates across nights; the remaining ~3 h of each night runs Q3 cells. Seeds differ across nights.

Night plan (GPU window 22:00–08:00, ~9 h usable after start-up and shut-down): night 0 — characterization; nights 1–3 — core replicates + Q3; night 4 — ablations. Total 5 nights. Q3 and ablation cell lists are costed in the run queue before night 1; anything that does not fit is cut, not squeezed.

## 6. Analysis

Per stream and window: gross and net energy, J/output token, J/request; R_a; Q1b prediction errors; Q2 decomposition. Mixed model log R ~ regime factors + (1|night) for description (night variance reported, not over-interpreted with 3 levels); decisions use the rules in section 1 only. Instrument error budget (PMD2X, Shelly, alignment, window edges) written and frozen before night 1.

Exclusions: clock check failure (CLOCK_MONOTONIC_RAW vs NTP: offset > 5 ms or rate > 0.05%); thermal or power-cap flag outside its stratum; foreground GPU use; meter dropout > 1% in the window; any wire-current abort.

## 7. Data and code

Raw streams (Parquet), manifests, environment captures, analysis code; CC BY 4.0 data, Apache-2.0 code; DOI at release. Release and the pre-registration timestamp only after the author's "отправляй".

## 8. Audit part

Lives in `claude/energy-e1-council-2026-12-01.md` (decisions) and the corpus document: frame from 2611.18570 + TokWatt sources + current 53, codebook v1.1, human-coded sample of ~20 papers by the author, AC1 and kappa reported per field.
