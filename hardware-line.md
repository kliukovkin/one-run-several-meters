# E1 hardware line for the checklist (for the E1 paper thread, from the server thread)

Collected 2026-12-24 from run files in this repository. Rows marked OPEN need the machine and are asked of the
gaming-PC thread; this file is updated when they come back.

| item | value | source |
|---|---|---|
| GPU | NVIDIA GeForce RTX 5080 | every `plan.json` `smi` line (readers/results/*/plan.json, work/venture/checks/powercap/results*/plan.json) |
| Card vendor and model (board partner) | MSI GeForce RTX 5080 (PCI subsystem 1462:5310, chip 2C02-400-A1), the card of an MSI Aegis ZS2 desktop (board PRO B840-VC WIFI, MS-7E57); the driver reports no board part number | task 1019 on the PC, 2026-12-24 10:18 PT |
| VBIOS | 98.03.6c.00.24 in all 14 Windows/WSL2 runs that record it (driver 621.24). One native-Linux run (driver 620.73.04) records the field truncated as `98.03.6`, consistent with the same image; confirm on the PC | plan.json `smi` lines |
| Driver | 621.24 (Windows / WSL2), 620.73.04 (native Ubuntu runs) | plan.json |
| Power limit | 360 W, default, never changed (min 250, max 360) | plan.json; e1-clocklock-2026-12-18.md |
| PCIe | Gen 4 x16 under load (link idles to Gen 1 in P8), through the BENCHLAB PMD2X slot adapter | plan.json; pmd2x-mount.md |
| Power supply | 850 W, 80 PLUS Gold: the stock PSU of every MSI Aegis ZS2 configuration with an RTX 5080 ([MSI specification](https://us.msi.com/Desktop/Aegis-ZS2/Specification)); MSI does not name the PSU model. Read from the vendor's specification of this desktop, not from the unit's label. Each PMD2X output needs its own PSU cable (2026-12-21) | MSI spec page |
| Plug meter | Shelly Plug US Gen4 (S4PL-00116US). Shelly's documentation states power metering but publishes **no accuracy figure** (only 1800 W resistive max, 15 A, 120 V): [Shelly docs](https://us.shelly.com/blogs/documentation/shelly-plug-us-gen4). Suggest the text say "accuracy not specified by the vendor" and lean on the DC comparison | work/v1/ENERGY.md; vendor page |

## GPU temperatures by series (min-max of the logged values)

| series (report) | GPU °C | note |
|---|---|---|
| Night 0 lite, 02.12 (e1-night0lite-2026-12-02.md) | ≤ 71 | clocks 2.7-2.8 GHz |
| Windows observer runs, 04.12 (e1-ab-windows-2026-12-04.md) | 49-70 | full ~315 W, half ~191 W |
| Inference series, 06.12 (e1-inference-2026-12-06.md) | first cell 50 (cold card, ~9 W lower) | others not summarised in the report |
| Readers run (readers/results/run/runs.jsonl, 135 runs) | 54-72 | per-run `temp_c` start/end |
| Clock-lock, 18.12 (readers/results/clocklock5/cells.jsonl) | max per cell 58-69; anchors 56-68 vs 55-59 at 2,475 MHz | power-cap bit never set |

Which table each series feeds: the draft's own source line (draft-v0.6.tex line 3) names readers/REPORT.md,
core/REPORT.md and recompute-2026-12-22.md; the paper thread maps these rows to tab:observer, tab:monitor,
tab:controls, tab:clock and tab:link. No series reached a thermal or power-cap throttle flag in the reports above.
