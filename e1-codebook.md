# E1 coding codebook v1 (2026-12-01)

Code ONLY from the source itself. If the source does not say it, code `not_stated`. Never infer from other papers, the venue, or common practice. For each field also give a short evidence quote (<= 20 words) or section name.

Output one JSON object per item with exactly these keys:

- `id` — item id as given.
- `opened` — `yes` | `no` (could not open; then all other fields `na` and say why in `notes`).
- `kind` — primary character of the energy figure(s):
  `measured` (own power/energy measurement on real hardware) | `modeled` (analytical/simulated/ML estimate, no own measurement) | `mixed` (both, as separate headline figures) | `disclosure` (number given without method) | `token_based` (per-token factors applied to token counts) | `validation_nonllm` (counter-vs-reference study not about LLM inference).
- `boundary` — widest boundary of the HEADLINE measured/modeled figure:
  `gpu_only` | `gpu_cpu_sw` (GPU + CPU and/or DRAM from software counters) | `node_bmc` (whole node via IPMI/BMC/PSU telemetry) | `wall_ac` (external AC meter at the plug/PDU) | `facility` (includes PUE) | `soc_package` (Apple/SoC package counters) | `device_battery` (phone/laptop fuel gauge) | `board_rails` (on-board or in-line DC rail sensors, e.g. INA, shunt) | `modeled` | `not_stated`.
- `if_nvml` — uses NVML family (NVML, pynvml, nvidia-smi, DCGM, Zeus-on-NVIDIA, CodeCarbon-GPU, CarbonTracker) : `yes` | `no`.
- `if_rapl` — uses RAPL (directly or via Zeus/CodeCarbon/Scaphandre/perf/turbostat): `yes` | `no`.
- `if_bmc` — uses IPMI/BMC/Redfish/PDU/PSU telemetry: `yes` | `no`.
- `if_ext_meter` — uses an external physical meter (plug meter, power analyzer, shunt/clamp logger such as ElmorLabs PMD, PowerSensor, PicoScope): `yes` | `no`.
- `if_other_sw` — uses other software sources (powermetrics, battery API, vendor SMI for AMD, in-house monitor): `yes` | `no`.
- `sampling` — sampling/reading interval of the primary interface as stated: `stated` | `counter_diff` (cumulative counter read at window ends, interval irrelevant and stated so) | `not_stated` | `na` (modeled/disclosure).
- `sampling_value_ms` — number in ms if stated, else `null`.
- `ext_validation` — compares a software/internal counter against a physical meter: `yes_meter` | `internal_only` (two software/internal sources compared, or model vs counter) | `no` | `na`.
- `engine` — `vllm` | `sglang` | `trtllm` | `transformers` | `ollama_llamacpp` | `multiple` | `other` | `not_stated` | `na`.
- `engine_version` — `stated` | `not_stated` | `na`.
- `driver_version` — GPU driver/CUDA version stated: `stated` | `not_stated` | `na`.
- `idle` — treatment of idle/baseline in the headline: `subtracted` | `included_deliberately` (idle counted as a stated cost) | `measured_not_subtracted` | `excluded_by_window` (window trimmed to active period, stated) | `not_stated` | `na`.
- `regime` — load regime behind the headline: `saturated_batch` | `fixed_batch` | `single_request` | `arrival_process` (Poisson/trace/closed-loop concurrency sweep) | `production` | `assumed` (modeled) | `multiple` | `not_stated`.
- `metric` — headline unit: `j_per_token` | `wh_per_query` | `j_per_request` | `energy_total` | `power_w` | `tokens_per_joule` | `other`.
- `time_source` — paper states the clock used for timing/integration or checks it: `yes` | `no`.
- `repeats` — number of repetitions per configuration stated: `yes` | `no` | `na`.
- `notes` — anything ambiguous.
