# One Run, Several Meters: data and code (E1)

Release for the paper "One Run, Several Meters: How LLM-Inference Energy Is Measured and What That Does to Joules
per Token". Built by a release script from the working folder; text that identifies the machine's owner (home
paths, user names, LAN addresses, e-mail) is replaced by `~`, `USER`, `LAN-ADDR`, `EMAIL`. `SHA256SUMS` covers every
file; `MANIFEST.tsv` lists sizes.

| folder / file | what it is | paper |
|---|---|---|
| `e1-codebook-v1.1.md`, `e1-codebook.md` | the codebook (current and first version) | Section 3 |
| `corpus-v1.1/` | coder brief, sources, both coding passes with their quotations (`passA`, `passB`, `passC`), adjudication with reasons, `build_final.py` that rebuilds every count of the audit table | Table audit |
| `e1-corpus-codes-2026-12-01.csv`, `e1-corpus-v1-codes.csv` | the earlier codes of 2 December, for comparison | Section 3 |
| `readers/` | the readers experiment: scripts (`readers.py`, `victim.py`, `aggressor.py`, `tool_reader.py`, `clocklock5.py`), plan, per-run results and traces | Tables observer, monitor, controls, clock |
| `core/` | the core inference series: scripts, grid, per-night results, calibration, dropped runs with reasons | Tables streams, ladder, link |
| `clocklock-pmd/` | clock-lock series measured at the slot (PMD2X), raw files and the slot split | Table clock |
| `recompute-2026-12-22.md` | every number of the text, recomputed from the raw files, with the file it came from | all |
| `e1-protocol-v1.md`, `pmd2x-mount.md`, `hardware-line.md` | protocol, meter mounting, hardware line of the checklist | Section 4, checklist |
| `pc-raw/`, `PC-RAW.md` | per-sample files of the Windows A/B, controls and vLLM runs, one archive per folder, and what is in them | Sections 5.2, 5.4 |

Licence: code (scripts: `.py`, `.sh`, `.ps1`) under the MIT License (`LICENSE`); data and text under CC BY 4.0 (`LICENSE-DATA`).
