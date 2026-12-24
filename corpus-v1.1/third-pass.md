# Third pass against the final codes (20 items: A14, A2, A4, A8, B10, B13, B5, C10, C2, C5, C6, D11, D112, D15, D5, D6, D77, D80, D89, D9)

All fields: 450/480 = 0.938 (Wilson 95% interval 0.912-0.956; cells of one paper are not independent,
so the interval is optimistic).

| Field | agree | n | share | 95% interval |
|---|---|---|---|---|
| in_scope | 20 | 20 | 1.00 | 0.84-1.00 |
| read_depth | 15 | 20 | 0.75 | 0.53-0.89 |
| kind | 16 | 20 | 0.80 | 0.58-0.92 |
| boundary | 17 | 20 | 0.85 | 0.64-0.95 |
| if_nvml | 20 | 20 | 1.00 | 0.84-1.00 |
| if_rapl | 20 | 20 | 1.00 | 0.84-1.00 |
| if_bmc | 19 | 20 | 0.95 | 0.76-0.99 |
| if_ext_meter | 20 | 20 | 1.00 | 0.84-1.00 |
| if_other_sw | 19 | 20 | 0.95 | 0.76-0.99 |
| sampling | 19 | 20 | 0.95 | 0.76-0.99 |
| sampling_value_ms | 20 | 20 | 1.00 | 0.84-1.00 |
| ext_validation | 19 | 20 | 0.95 | 0.76-0.99 |
| energy_method | 19 | 20 | 0.95 | 0.76-0.99 |
| window_stated | 20 | 20 | 1.00 | 0.84-1.00 |
| engine | 20 | 20 | 1.00 | 0.84-1.00 |
| engine_version | 20 | 20 | 1.00 | 0.84-1.00 |
| gpu_driver | 18 | 20 | 0.90 | 0.70-0.97 |
| cuda | 19 | 20 | 0.95 | 0.76-0.99 |
| idle | 15 | 20 | 0.75 | 0.53-0.89 |
| regime | 17 | 20 | 0.85 | 0.64-0.95 |
| metric | 20 | 20 | 1.00 | 0.84-1.00 |
| time_source | 20 | 20 | 1.00 | 0.84-1.00 |
| repeats | 19 | 20 | 0.95 | 0.76-0.99 |
| gpu_class | 19 | 20 | 0.95 | 0.76-0.99 |

Cells where the third pass differs (item, field, final code, third-pass code):
- A14 read_depth: full | partial
- B13 read_depth: full | partial
- D5 read_depth: full | partial
- D6 read_depth: full | partial
- D77 read_depth: full | partial
- B10 kind: measured | mixed
- B13 kind: measured | mixed
- C10 kind: measured | mixed
- D11 kind: measured | token_based
- D11 boundary: not_stated | modeled
- D77 boundary: gpu_only | modeled
- D89 boundary: board_rails | gpu_only
- A8 if_bmc: yes | no
- D89 if_other_sw: yes | no
- D11 sampling: not_stated | na
- D11 ext_validation: no | na
- D11 energy_method: tool_default | na
- C5 gpu_driver: na | not_stated
- C6 gpu_driver: na | not_stated
- C5 cuda: na | not_stated
- B13 idle: measured_not_subtracted | included_deliberately
- C2 idle: not_stated | excluded_by_window
- D11 idle: not_stated | excluded_by_window
- D15 idle: not_stated | excluded_by_window
- D89 idle: not_stated | excluded_by_window
- A8 regime: multiple | not_stated
- C2 regime: single_request | not_stated
- D11 regime: single_request | not_stated
- B13 repeats: no | yes
- A8 gpu_class: mixed | not_stated

Quotations of the third pass checked: 326; not found: 0

## Coder and provenance
Coder, as each passC file records it (field `coder`): "OpenAI Codex (GPT-6)" (15 of 20); "GPT-6 (Codex)" (2 of 20); "OpenAI GPT-6 (Codex)" (2 of 20); "Codex (GPT-6)" (1 of 20). The passC files give no version beyond the model name GPT-6.
Texts: fetched by queue task 0884 (curl from arxiv.org + pdftotext -layout), coded by tasks 0940-0959 (one paper each) in a read-only codex sandbox without network, working folder /tmp/e1-third-pass/ with only the brief and the texts (separation by instruction and working folder, not by isolation: a read-only sandbox can still read the disk), copied by extract_passC.py unchanged (task 0967).
(D89 was coded by task 0966, the requeue of 0957 for that paper.)

## Coder's notes

## Notes D11

I reached the last line of D11.txt, line 969, matching the `wc -l` count.

- **Scope and metric.** Section 3.2 describes an energy estimate for the authors’ own LLM generations, and Table 1 reports the resulting carbon emissions in kgCO₂e.
- **Kind, boundary, and energy method.** Section 3.2 explicitly derives emissions from output token counts through energy consumption and conversion factors. Section 4.1 names CodeCarbon but does not explain how its readings enter that calculation.
- **NVML and RAPL.** Naming CodeCarbon on the NVIDIA system meets the brief’s NVML rule. The hardware description identifies an Intel CPU without reporting CPU energy measurement.
- **Idle.** The first-to-final-token window excludes idle periods outside decoding. The paper gives no idle-power baseline for the decoding interval itself.
- **Regime.** Per-generation scoring establishes the unit of analysis, but the paper gives no batch size or concurrency level.
- **Repeats.** The 50 paired instances are distinct queries, each issued once per format.

## Notes C5

`wc -l` reported 1,189, and I reached the final form-feed after page 15.

- `kind` is measured because the headline gains come from running the configurations selected by the predictor on hardware.
- `boundary` is `board_rails` because the phones and laptop use component shunts, while the development board uses a meter on its USB power input.
- `if_other_sw` is `no` because the in-house power monitor is described as an ADC measuring resistor voltage drops.
- `ext_validation` is `no` because the authors check their predictor against physical measurements without comparing a software or internal counter to a meter.
- `energy_method` is `not_stated` because the paper describes measuring power and reporting energy efficiency but gives no procedure for integrating power samples or reading accumulated joules.
- `idle` subtraction is explicit only for the development board.
- `regime` describes the unbatched decoding evaluation in Figure 13, while Figure 14 uses back-to-back requests for its thermal stress test.

### Notes D77

The chunk reads reached the last line, 1,950 of 1,950. I marked `read_depth` partial because I reviewed filtered output from those chunks.

I coded `kind` as mixed because the headline efficiency ratio compares simulated MCBP results with a measured A100 baseline. The modeled boundary covers MCBP logic, its memory interface and external HBM. The idle subtraction, execution window and repetition count describe the GPU comparison. The paper names cudaEvent for execution timing but does not specify a clock or sampling method for energy integration.

## Notes C6

I reached the last line of C6.txt, including the final references and page break. `wc -l` counted 1,133 newlines.

- **Kind and validation.** The power heuristic guides core selection, and the ablation evaluates selection optimality. The headline savings come from device measurements.
- **Boundary and metric.** Android supplies battery measurements for absolute mJ/token figures, while the iOS Xcode gauge supplies relative power for normalized comparisons.
- **Sampling and energy method.** Android polls current and voltage every 50 ms, the OS refreshes the readings every 250 ms, and the authors calculate energy from power and elapsed time without specifying a numerical integration rule.
- **Window and idle.** The fixed-length tests bound inference by prompt and generation lengths, but the paper gives no idle-baseline procedure.
- **Repeats.** The reported averages span datasets, models, or devices. The paper gives no repetition count per configuration.

## Notes A8

I reached the last line. `wc -l` counted 951 newline characters, followed by a final unterminated form-feed on line 952.

- **if_bmc** — The paper assigns IPMI and Redfish to training and HPC, while the datacenter inference procedure uses an external analyzer.
- **sampling and repeats** — The 60-second minimum governs collection duration, and the number of workload iterations needed to reach it varies.
- **energy_method** — The inference calculation divides throughput by average sampled power, yielding the same efficiency as samples divided by integrated energy over the window.
- **regime** — The paper identifies offline submissions in its BERT analysis but gives no explicit batching or arrival pattern for the Figure 7 Llama2 result.
- **metric** — Figure 7 reports joules per inference sample and uses an estimated median output length to convert Llama2 throughput from tokens to samples.
- **gpu_class** — Figure 7 identifies the datacenter setting without naming the GPU used for the Llama2 measurement.

### Notes B13

I reached the last line, 4,314 of 4,314, including the appendices. The full-text display truncated the middle, and I inspected selected passages from those chunks, so `read_depth` is `partial`.

- `kind` reflects both the measured serving results and the separately evaluated scaling-law predictions.
- `energy_method` follows Table 9, which identifies the cumulative hardware counter as the inference energy source but leaves the differencing procedure implicit.
- `sampling_value_ms` describes the main inference collection. Figure 2b uses 20 ms for a separate illustrative trace.
- `engine` follows the main vLLM inference sweeps. The authors identify the SGLang runs as a separate calibration collection.
- `metric` selects joules per generated token. The inference comparisons also report joules per request.
- `repeats` applies to the overlapping closed-loop baseline configurations, including three observed runs for Qwen3-8B on H200. The sweep design did not prescribe repetitions for every cell.

## Notes B10

I reached the last line and the trailing form-feed at EOF. `wc -l` counted 494 newline-terminated lines.

- `kind` is `mixed` because the paper reports both frozen model predictions and independently measured H100 energy savings.
- `ext_validation` is `internal_only` because the reference for prediction error is the H100’s DCGM counter.
- `sampling` and `sampling_value_ms` describe the counter reads at the request-window boundaries. The separate 100-ms interval applies to telemetry.
- `idle` follows the active request window used for measured energy. The measured idle bound serves a separate role in the projector.
- `regime` reflects the unbounded-offered-rate concurrency sweep, with concurrency fixed at 32 for the configuration comparison.
- `metric` treats joules per 1,000 output tokens as a scaled per-token measure.

### Notes C10

I reached the last line and the trailing form-feed at EOF. `wc -l` reported 770.

- **kind** — Figure 4 reports separate energy figures from the external meter, the static TDP model, and CodeCarbon.
- **sampling** — The ground-truth meter displays cumulative energy at both experiment endpoints, while the paper gives no polling interval for CodeCarbon.
- **if_other_sw** — The OCR software transcribes the external meter display, so it supplies no independent energy reading.
- **idle** — The paper specifies a 15-minute language-model run but leaves baseline subtraction and idle-period trimming unspecified.
- **regime** — The paper reports energy per query but gives no LLM request concurrency or arrival pattern, and its batch sizes apply to images.
- **metric** — Figure 4 expresses language-model energy in watt-seconds per query, equivalent to joules per request.

## Notes C2

I reached the last line of C2.txt. `wc -l` reported 706. I am an OpenAI coder and could not verify whether my vendor differs from those of the first two passes.

- **Boundary and sampling.** Apple SoC power is the widest reported boundary, while the 100 ms interval applies only to Nvidia’s PyNVML readings.
- **Energy method.** The authors call the Nvidia readings “energy counters” but explicitly describe integrating power over time to obtain total energy.
- **Idle.** The integration window covers the inference task, excluding idle time outside that window.
- **Regime.** Batch size 1 appears in the discussion of MoE routing, but the authors give no batch size or concurrency for the headline Qwen2.5-1.5B efficiency comparison.
- **Time source.** The authors mention wall-clock latency for TTFT without identifying the clock used for energy integration.

## Notes D80

I reached the last line. `wc -l` reports 470 newline-terminated lines, followed by a final form-feed character.

- **boundary** — The authors identify the ZCU102 board controller as the power source but do not specify which rails its reading covers.
- **energy_method** — Table VI reports throughput divided by monitored power, with no description of how power readings were aggregated.
- **window_stated** — The authors identify the 256-step generation run but do not say when power monitoring began or ended.
- **regime** — The authors explicitly use a batch size of one, which I coded as `single_request`.
- **repeats** — The authors mention averaging runtime but give no repetition count per configuration.

## Notes B5

I reached the last text line, line 406 by `wc -l`, and checked the trailing form feed through EOF.

- `idle` is `excluded_by_window` because the reported prefill energy integrates power from prefill start through first-token completion.
- `time_source` is `no` because the paper describes alignment to engine events without identifying or checking the integration clock.
- `if_other_sw` is `no` because the telemetry manager obtains its power readings from NVML, the only power source identified.
- `repeats` is `no` because each context length has one measured run per configuration, and the secondary run changes the output length.

## Notes A2

I reached the last line of A2.txt, including Appendix B and Table 7. `wc -l` counted 947 newline characters, followed by a final form-feed character.

The NVML and RAPL flags follow the brief’s CodeCarbon rules because the paper identifies NVIDIA GPUs and reports CPU energy in its component breakdown.

The idle code reflects the authors’ explicit inclusion of power drawn by the seven unused GPUs during inference.

The metric is `wh_per_query` because one kWh per 1,000 inferences equals one Wh per inference.

## Notes D5

I reached the last line, 1084, including Appendix B. The combined chunk display was truncated, so I coded `read_depth` as `partial`. I coded `window_stated` as `yes` because the authors attribute energy to each query, although they specify timing exclusions only for latency. I coded `metric` as `energy_total` because the evaluation reports cumulative Wh and also uses normalized energy per token for comparison.

## Notes D15

I reached the last line, including the trailing form feed after printed page 15. `wc -l` reported 617 newline characters.

- `if_other_sw` is `no` because the custom telemetry module uses NVML for GPU power and Python for elapsed time.
- `idle` is `excluded_by_window` because the energy calculation covers each query’s inference duration, excluding time between requests.
- `regime` is `single_request` because the quantitative evaluation describes individual query executions and gives no explicit concurrency count.
- `metric` is `energy_total` because the headline comparison aggregates per-query measurements across 150 queries. The reported totals of 84.2 and 22.0 kJ imply a 73.9% reduction, although the paper reports 67.5%.
- `cuda` is `stated` because the paper identifies CUDA 11.8 as supported, while leaving the installed runtime version unconfirmed.

## Notes D112

I reached the last line, including the trailing form feed after Appendix C. `wc -l` reported 973.

- `kind` is measured because the authors report hardware measurements for energy and use surrogate predictions to guide the configuration search.
- `ext_validation` is internal_only because the authors assess the surrogate against held-out hardware measurements for all objectives, including energy.
- `energy_method` is not_stated because Appendix A.2 gives the NVML sampling interval without identifying the sampled quantity or the calculation used to obtain joules.
- `window_stated` and `metric` follow Definition 2’s per-inference attribution and Table 2’s joule unit.
- `regime` is not_stated because Appendix A.2 fixes sequence lengths but gives neither batch size nor request concurrency.

## Notes D9

I reached the last line, including the trailing form-feed after the 1,537 newline-terminated lines counted by `wc -l`.

- **Regime.** Appendix E specifies batch size one for the headline comparison, while Table 2 varies batch size in a separate experiment.
- **Window.** Section 5 gives a 1,000-second run per method, and Appendix E gives a one-hour maximum per baseline.
- **Engine.** Appendix F cites a public implementation for its sampling settings without identifying the serving stack used for the measurements.
- **External validation.** Appendix D cites another study’s guidance on measurement error and reports no comparison against a physical meter.
- **Time source.** Appendix D gives the polling interval without naming or checking the clock.
- **Repeats.** The ten outputs per input belong to a separate perplexity experiment, and the paper gives no repetition count for the energy configurations.

## Notes A14

The chunk reads reached the last line, 1214 by `wc -l`. I coded `read_depth` as `partial` because I reviewed filtered passages from those chunks.

The 100 ms interval comes from MELODI’s stated default of 10 Hz. I coded idle as `excluded_by_window` because the authors remove the pre-inference baseline from the integration window and retain 0.2 seconds after inference to capture delayed power readings. I used `j_per_token` for the energy-per-token metric, which the paper expresses in kWh/token, and the paper also reports energy per response. The repetition count applies to the variability experiment.

## Notes D89

I reached the last line of D89.txt, line 660 (`wc -l` reported 660).

- **Boundary.** The authors define the energy figure as GPU energy but give no rail name to verify its physical coverage.
- **Other software.** The implementation identifies I2C as the interface and gives no software monitor name or description.
- **Energy method.** Equation 4 multiplies power by batch duration, but the authors do not describe how they combined the experimental 100 ms power samples.
- **Idle.** The energy definition covers batch processing, which excludes the preceding queue wait while retaining any static power during processing.
- **Regime.** Requests arrive at controlled intervals and accumulate until the selected batch size is reached.
- **Metric.** The abstract highlights improvement in energy-delay product, while the underlying energy figure is mean joules per request.
- **Repeats.** The 49 rounds cover a configuration search, with no stated count of repeated runs per configuration.

## Notes A4

I reached the last line, including Appendix A. `wc -l` reported 654, followed by a trailing form-feed at EOF.

- `sampling` and `sampling_value_ms` record an unspecified PSU reading interval because the paper gives hourly averages without stating how often the underlying readings were taken.
- `if_bmc` covers the PSU readings, `if_other_sw` covers Google’s internal fleet telemetry, and `if_ext_meter` is `no` because the external units identified in the method are power supplies.
- `engine` is `other` because the authors describe their serving software stack through its XLA, Pallas, and Pathways components.
- `gpu_class` is `datacenter` for Google’s production TPUs, which makes the GPU driver and CUDA fields inapplicable.
- `ext_validation` is `no` because the two approaches change the measurement boundary and fleet sample while using the same telemetry.

## Notes D6

- I reached the last line. `wc -l` reported 2,241. I retrieved the file in chunks, but reviewed filtered passages from the later chunks, so `read_depth` is `partial`.
- `boundary` reflects the Joulescope’s position between the power supply and the Raspberry Pi, where it measures the entire board.
- `sampling_value_ms` uses the meter’s 2 MHz power sampling rate. The authors separately logged accumulated energy at 2 Hz, once every 500 ms.
- `regime` reflects reporting per inference operation. The authors describe batching long responses to manage storage and give no explicit inference batch size.
- `time_source` reflects the authors’ explicit synchronization of the two machines’ clocks to align power measurements with inference.
- `repeats` records the absence of a numerical count per configuration. The authors report multiple runs.
