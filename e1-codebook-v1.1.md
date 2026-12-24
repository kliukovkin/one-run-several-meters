# E1 coding codebook v1.1 (2026-12-02)

Extends codebook v1 (codebook.md): every v1 field and value set is kept; the rules below override v1 where they differ, and new fields are added.

## Rules (override v1)
- Code ONLY from the source. Not stated -> not_stated. No inference from venue, other papers or common practice.
- ext_validation = na for kind modeled / token_based / disclosure.
- idle: measured_not_subtracted only if an idle measurement is reported; an explicit "gross, no subtraction" without an idle measurement -> not_stated.
- time_source = yes only if the paper names the clock or describes checking clock rate/sync for timing or energy integration. A timestamp column, "synchronized timestamps" without method, or a meter's own sampling rate is not enough.
- boundary for modeled items = modeled, unless the headline explicitly multiplies by PUE (then facility).
- engine = multiple only if more than one LLM serving stack produces headline LLM numbers.
- repeats = yes only if a count of repetitions / seeds / runs per configuration is stated.
- CodeCarbon-only papers: if_nvml yes; if_rapl yes only if the paper itself mentions CPU energy measurement.
- Simulated accelerator energy (architecture simulators, analytical hardware models) -> kind modeled, boundary modeled.

## Fields replaced
- driver_version is split into: `gpu_driver` (stated | not_stated | na) and `cuda` (stated | not_stated | na).

## New fields
- `in_scope` — yes | no. yes = reports its own measured or modeled LLM-inference energy figure (not training-only, not non-LLM, not power-only with no energy/energy-efficiency figure). If no, give reason in notes and fill the rest with na.
- `read_depth` — full | partial | abstract_only (could not access full text; then code only what the abstract/landing page states, everything else not_stated, and say so in notes).
- `energy_method` — how energy is obtained from a software/hardware interface: counter_diff (cumulative energy counter differenced) | power_integration (power samples integrated) | tool_default (a tool such as CodeCarbon/Zeus/CarbonTracker computes it, method not described) | meter_reading (energy read from an external meter) | not_stated | na (modeled/disclosure).
- `window_stated` — the measurement window (what time span energy is attributed to: steady state, whole run, per request) is described: yes | no | na.
- `gpu_class` — consumer (GeForce/RTX desktop or laptop) | datacenter (A100/H100/L40S/MI300...) | edge (Jetson, phone, SoC, NPU) | mixed | none (CPU-only or accelerator simulation) | not_stated.

## v1.2 adjudication rules (2026-12-02)
- kind gains the value `unclear`: abstract_only items whose abstract does not say whether energy is measured or modeled. (Replaces coder-invented `not_stated`.)
- gpu_class: consumer = GeForce cards only (desktop or laptop). Workstation/professional cards (RTX A-series, RTX PRO, Quadro) = datacenter. Mixed GeForce + other = mixed.
- FPGA power from Vivado/vendor power reports or post-synthesis estimates = modeled (not measured), unless the paper states an on-board or external measurement.
- Energy from per-token or per-call factors (EcoLogits, published Wh/1k-token factors) = token_based, even if the paper says "measured".
- Rated TDP × time = modeled.
- repeats = yes requires a stated count > 1.
- time_source = yes only if a clock is used for energy integration or checked; Python `time` used only for latency = no.
- Interface flags on abstract_only items: `no` means "not visible"; keep `no`, set read_depth abstract_only; statistics are reported separately for full-text items.
