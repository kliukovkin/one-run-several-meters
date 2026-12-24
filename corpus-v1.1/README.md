# E1 audit corpus: re-coding with per-cell quotations (2026-12-22)

Why: `e1-corpus-v1.md` promises a supporting quotation for every code and a `final_codes.json`; neither file
survived on any machine (NEXT item 5). This folder rebuilds both for the first group ("old 40").

- `coder-brief.md`: the exact instructions both coders got (codebook v1 + v1.1 + v1.2, output format).
- `sources.json`: arXiv id and version of each text (PDFs from the public `arxiv-dataset` bucket, `pdftotext -layout`);
  for the three items not on arXiv (A7, A16, B12) the URL in the same field, `ver` empty.
  The texts are not stored here (copyright); `build_final.py --check-quotes <dir>` re-checks quotations against them.
- `passA/` (Claude Sonnet) and `passB/` (Claude Opus): one JSON per paper, 24 fields, `{code, quote}`.
- `adjudication.json`: the 34 disagreeing cells, the chosen code and the reason (33 adjudicated by the thread's model,
  Claude Fable 5.2, against the paper text; the A16 cell by Claude Opus 5.5 in task 0578).
- `build_final.py`: builds `final_codes.json` (all 156 items: 40 old, 116 new) and `table.md` (the practice table of
  the draft). `--check-quotes <dir>` checks the items whose `<id>.txt` is in `<dir>` and says which are missing.

State:
- All 40 first-group measured items re-coded: agreement 926/960 cells (0.965), 34 cells adjudicated.
  - 37 arXiv items (cloud session, 2026-12-22): 855/888 cells, all 1,142 non-empty quotations found verbatim.
  - A7 (AI Energy Score project page with its FAQ and Documentation/Methodology section), A16 (MIT Technology Review
    article plus its linked methodology note, concatenated) and B12 (HotCarbon 2025 PDF): fetched and coded on the
    Mac mini in task 0578 (pass A Claude Sonnet subagent, pass B Claude Opus 5.5); 71/72 cells agree, 67 quotations
    all found verbatim. The web pages were converted from HTML to text by a small stdlib parser (one line per
    paragraph, table cells as `| ` lines); quotations are checked against that text. Against the codebook-v1 codes
    of 2026-12-01 only two cells changed, both in A16: boundary gpu_only -> modeled (the headline total is the
    measured GPU energy doubled) and if_nvml no -> yes (CodeCarbon is named for the video figures; codebook rule).
    A7 and B12 keep every v1 code.
- The 116 second-group items come from `e1-corpus-v1-codes.csv` unchanged; their quotations were lost. The table has
  45 of them (the note of 2026-12-02 says 46: one item differs between the CSV and that count; not traced).
- The table therefore has n = 85 (40 + 45), and the counts of `e1-corpus-v1.md` (86) are superseded by `table.md`.
  `draft-v0.1.tex` still says n = 82: its audit numbers must be taken again from `table.md`.

Caveats to keep in the paper: coders are models; for the 37 arXiv items both passes ran at the same time in one
sandbox from the same brief, told not to read each other's output (independence by instruction, not by isolation;
267 of 546 cells where both gave a quotation have the identical quotation, which line-bound quoting makes likely but
does not prove independent). In task 0578 pass A ran in a subagent that saw only the brief and the three texts, but
its hand-back named three of its codes (A16 boundary and if_rapl, B12 idle) before pass B was written; pass B had
settled those cells from the text before; 12 of 32 cells with two quotations have the identical quotation. A
quotation cannot prove an absence; the first group was coded three weeks after the second and shows "window
described" and "energy method stated" far more often.

## Second group: 25 arXiv items re-coded with quotations (2026-12-22, evening)

- Items: D5, D6, D7, D9, D10, D11, D12, D15, D19, D27, D35, D39, D40, D41, D69, D70, D77, D80, D85, D89, D101, D102,
  D105, D112, D119: the second-group table items whose text is on arXiv (versions in `sources.json`). Same brief,
  same two passes (A Claude Sonnet, B Claude Opus), separate output directories per pass, adjudication by Claude
  Fable 5.2 (21 cells, reasons in `adjudication.json`).
- Result: 579/600 cells agree; 601 non-empty quotations, all found verbatim. Whole quoted set now: 65 items,
  1,505/1,560 cells agree (0.965), 55 adjudicated, 1,810 quotations.
- `build_final.py` now keeps the re-coding for these items and stores their codes of 2 December under
  `codes_2026_12_02`. The new codes differ from those in 25 of 575 cells (4.3 %): window_stated 5, regime 4,
  boundary 3, engine_version 3, if_nvml 2, energy_method 2, time_source 2, four single cells. So the earlier
  unquoted coding of these papers was close to what a coding with evidence gives; the large differences between the
  old "40" and "45" columns were mostly differences between the papers, not between the coding rounds.
- `table.md` columns are now "with quotations" (65) and "without" (20), n = 85 as before.
- Then without quotations: 20 items not on arXiv; 19 of them done in task 0598 (next section), D113 still open.
- Incident, disclosed: during pass A one coder (D102, D7, D105) ran another coder's helper script by mistake; it
  rewrote that coder's own three files (D6, D40, D112) from its own data. No codes were exchanged as far as the
  hand-backs show; all quotations of these files were re-checked afterwards. Independence remains by instruction.
- Coders' flags worth a human look: D112 reports energies of 0.04-0.85 J and about 5-25 W implied power on
  datacenter GPUs (implausibly low, unexplained); D15's headline percentages do not follow from its own numbers;
  D40 states both 10 ms and 100 ms sampling; D35 divides by different token counts in two places; D11 says its
  carbon is both token-derived and measured. These do not change codes (the codebook records what is stated).

## Second group: 19 items outside arXiv re-coded with quotations (task 0598, Mac mini, 2026-12-22)

- Done: D2, D3, D4, D8, D13, D14, D16, D18, D30, D36, D76, D82, D90, D91, D92, D99, D107, D108, D118.
  Source of each text in `sources.json`:
  - open version of record: D3, D16, D18 (ACL Anthology), D8 (Nature), D76 (MDPI), D108 (IEEE Access, gold OA),
    D92 (Universidad de Cádiz repository copy of the FGCS article);
  - author's accepted version: D90 (modha.org, "To appear in HPEC 2024");
  - arXiv preprint of the same paper: D2, D4, D13, D14, D30, D36, D82, D91, D99, D107, D118 (the ACM open
    versions of D2, D30, D118 and the AAAI PDF of D36 answered a bot check to a plain download, so the arXiv copy
    was used). D14: arXiv 2408.05235v1 is titled "SLO-aware GPU Frequency Scaling for Energy Efficient LLM
    Inference Serving" and describes throttLL'eM (OpenAlex links it to the HPCA paper). D36: arXiv v2 adds
    "Efficient" to the title. arXiv text may differ from the published version.
- Not done: **D113** (TechRxiv 10.36227/techrxiv.175744079.98289886). TechRxiv answers with a Cloudflare check and
  the HAL copy (hal-05213288) with a proof-of-work bot check; this session had no browser tools, and getting past a
  bot check by script is not allowed. It keeps its codes of 2 December (table column "without", n = 1). Next: a
  session with Chrome on the Mac mini opens the TechRxiv or HAL PDF, then the same two passes.
- Procedure: texts by `pdftotext -layout`, kept outside the repository. Pass A: five Claude Sonnet subagents, pass B:
  five Claude Opus subagents, each given only `coder-brief.md` and its batch of 3-4 texts, each writing to its own
  scratch directory (pass B outside the repository first), copied here afterwards. No hand-back named a code.
  Independence is by instruction and separate directories, not by sandbox. Adjudication of the 26 differing cells
  by Claude Opus 5.5 (the thread's model) against the paper text, reasons in `adjudication.json`.
- Result: 430/456 cells agree (0.943); 380 non-empty quotations, all found verbatim (`build_final.py
  --check-quotes`). 63 of 177 cells with two quotations have the identical quotation. Whole quoted set now: 84
  items, 1,935/2,016 cells agree (0.960), 81 adjudicated.
- Against `codes_2026_12_02`: 19 of 437 cells changed (4.3 %, the same rate as the 25 arXiv items): regime 5
  (D18, D91, D99, D107, D108), boundary 2 (D14 not_stated->gpu_only, D91 not_stated->modeled), gpu_class 2 (D82
  none->edge, D107 not_stated->none), gpu_driver 2 (D99, D107), and one each: D18 kind measured->mixed, D76
  engine_version, D91 engine, D107 cuda, D108 if_other_sw no->yes, D108 metric energy_total->j_per_token, D118
  energy_method tool_default->power_integration, D118 window_stated no->yes. No item left the table.
- Table effect (`table.md`, n = 85 unchanged): boundary gpu_only 43->44, window stated 72->73, engine version
  stated 26->27; every other row the same.
- Caveats: whether each coder read every text to the end is self-reported (the quotations cluster in the
  methods sections, as expected; they do not prove it). Adjudication calls closest to the line: D107 kind
  (energy "tracked by monitoring power consumption" with no interface named: measured, not disclosure), D118
  boundary (Eq. 2 multiplies by PUE: facility), D76 engine_version (Vivado 2024.2 counted as the custom engine's
  version), D4 energy_method (not_stated: "energy is measured every 100ms" via NVML without saying power or counter).
