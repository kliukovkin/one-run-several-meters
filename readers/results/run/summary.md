# E1 reader controls: summary

Made by `readers.py summary` from `runs.jsonl`. `dev` = counter energy / DC energy against the `none` runs of the same
block (of the stage when a block has none), in %: mean (min..max) over runs. DC = PMD2X 16-pin + slot feed over the
victim's window. `J/read` = energy missing from the victim's counter difference per read that others (or itself, between
its two ends) really made in the window, against the stage's `none` mean; for a polling victim against `poll-none`.

## Stage A (cells 1-3 at full load; load full)

Baseline: counter / DC = 1.00913 (n=10, 1.00754..1.01077); counter 317.5 (314.9..320.6) W, DC 314.6 (311.5..317.2) W, slot 1.93 (1.93..1.93) W, wall 424.4 (420.1..427.3) W.
Spread of the baseline runs: sd 0.107% of the ratio, 20.2 J per window. A five-run mean nearer to the baseline than about 0.117% (two standard errors) is not resolved.

| mode | victim | n | dev, % | reads in window | achieved Hz | J/read | call, us p50/p95 | DC W | wall W | SM MHz | GetPowerUsage integral dev, % | reader's own dE / victim's |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | ends | 10 | 0.00 (-0.10..0.10) | 0 (0..0) | - | - | - | 314.6 (311.5..317.2) | 424.4 (420.1..427.3) | 2768 (2760..2790) | - | - |
| a10 | ends | 5 | -11.30 (-14.26..-3.54) | 600 (600..600) | 10.00 (10.00..10.00) | 3.59 (1.15..4.55) | 292 / 352 | 315.0 (313.2..317.2) | 425.4 (422.7..428.0) | 2772 (2760..2790) | - | 1.0000 (1.0000..1.0001) |
| a100 | ends | 5 | -54.36 (-64.82..-44.62) | 6000 (6000..6000) | 100.00 (100.00..100.00) | 1.73 (1.43..2.06) | 261 / 711 | 315.9 (313.2..317.5) | 428.6 (426.0..430.7) | 2778 (2760..2790) | - | 1.0002 (1.0002..1.0002) |
| a13 | ends | 5 | -9.58 (-10.12..-8.59) | 780 (780..780) | 13.00 (13.00..13.00) | 2.34 (2.09..2.45) | 284 / 1103 | 315.3 (313.5..317.3) | 425.8 (422.5..428.8) | 2772 (2760..2790) | - | 1.0004 (0.9996..1.0013) |
| a37 | ends | 5 | -27.32 (-27.97..-26.83) | 2220 (2220..2220) | 37.00 (37.00..37.00) | 2.35 (2.31..2.40) | 280 / 1139 | 315.0 (313.4..317.1) | 425.9 (423.7..427.8) | 2772 (2760..2790) | - | 1.0002 (0.9989..1.0005) |
| a7 | ends | 5 | -5.14 (-5.50..-4.51) | 420 (420..420) | 7.00 (7.00..7.00) | 2.33 (2.08..2.46) | 297 / 1075 | 315.1 (313.4..317.2) | 425.4 (422.7..428.9) | 2772 (2760..2790) | - | 0.9995 (0.9990..1.0009) |
| j10 | ends | 5 | -7.36 (-7.63..-7.06) | 602 (593..612) | 10.03 (9.88..10.20) | 2.33 (2.23..2.41) | 286 / 1164 | 314.6 (313.3..317.1) | 425.0 (423.4..428.1) | 2766 (2760..2790) | - | 1.0002 (0.9996..1.0006) |
| j100 | ends | 5 | -53.50 (-54.67..-52.14) | 5979 (5960..6002) | 99.64 (99.33..100.03) | 1.70 (1.66..1.74) | 269 / 1076 | 314.1 (313.5..314.4) | 426.9 (425.8..427.4) | 2760 (2760..2760) | - | 1.0002 (1.0001..1.0003) |
| p10 | ends | 5 | -6.86 (-7.17..-6.57) | 584 (568..602) | 9.74 (9.47..10.03) | 2.24 (2.19..2.33) | 284 / 1196 | 314.6 (313.3..316.8) | 424.8 (422.7..427.0) | 2766 (2760..2790) | - | 0.9995 (0.9991..1.0001) |
| poll-a10 | poll20 | 5 | -6.36 (-11.42..-3.23) | 599 (599..600) | 9.99 (9.99..10.00) | 2.01 (0.99..3.64) | 296 / 346 | 314.3 (313.1..316.6) | 425.6 (423.7..428.5) | 2763 (2760..2790) | -0.03 (-0.07..0.04) | 1.0001 (0.9997..1.0013) |
| poll-a100 | poll20 | 5 | -51.28 (-66.46..-42.63) | 5998 (5998..5998) | 100.00 (100.00..100.00) | 1.63 (1.35..2.10) | 269 / 928 | 315.1 (313.5..317.2) | 428.7 (426.4..431.4) | 2775 (2760..2790) | -0.03 (-0.14..0.03) | 1.0002 (1.0002..1.0002) |
| poll-none | poll20 | 5 | -0.03 (-0.16..0.04) | 0 (0..0) | - | - | - | 314.7 (313.3..317.2) | 425.7 (423.3..428.9) | 2766 (2760..2790) | -0.01 (-0.03..0.03) | - |
| self10 | self | 5 | -5.75 (-9.51..-1.28) | 599 (599..599) | 9.99 (9.98..10.00) | 1.83 (0.40..3.07) | 418 / 611 | 315.3 (313.2..317.3) | 425.7 (421.9..429.0) | 2775 (2760..2790) | - | 1.0000 (1.0000..1.0000) |
| self100 | self | 5 | -54.61 (-62.64..-42.22) | 5999 (5999..5999) | 100.01 (100.00..100.02) | 1.74 (1.35..1.99) | 258 / 585 | 315.2 (313.4..317.3) | 427.4 (425.0..429.4) | 2772 (2760..2790) | - | 1.0001 (1.0000..1.0002) |

## Stage B (cell 4, real tools at their defaults, full load; load full)

Baseline: counter / DC = 1.00865 (n=10, 1.00798..1.01042); counter 317.7 (316.7..320.8) W, DC 314.9 (314.2..317.5) W, slot 1.93 (1.93..1.93) W, wall 425.8 (424.4..429.0) W.
Spread of the baseline runs: sd 0.067% of the ratio, 12.7 J per window. A five-run mean nearer to the baseline than about 0.074% (two standard errors) is not resolved.

| mode | victim | n | dev, % | reads in window | achieved Hz | J/read | call, us p50/p95 | DC W | wall W | SM MHz | GetPowerUsage integral dev, % | reader's own dE / victim's |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | ends | 10 | 0.00 (-0.09..0.09) | 0 (0..0) | - | - | - | 314.9 (314.2..317.5) | 425.8 (424.4..429.0) | 2763 (2760..2790) | - | - |
| codecarbon | ends | 5 | -0.03 (-0.07..0.04) | - | - | - | - | 314.9 (314.0..317.3) | 426.2 (425.4..428.4) | 2766 (2760..2790) | - | - |
| dcgm |  | 0 | not measured: no dcgm-exporter or dcgmi on this PC: DCGM has no Windows build, and it is not installed in WSL. It cannot be installed by the task: `sudo -n true` says: sudo:  | | | | | | | | | |
| smi-l1 | ends | 5 | 0.05 (-0.09..0.23) | - | - | - | - | 315.0 (314.3..316.9) | 426.0 (425.1..428.6) | 2763 (2760..2790) | - | - |
| smi-once | ends | 5 | 0.02 (-0.03..0.09) | - | - | - | - | 315.4 (314.5..317.6) | 428.6 (427.1..431.0) | 2766 (2760..2790) | - | - |
| smi-q100 | ends | 5 | 0.01 (-0.02..0.06) | - | - | - | - | 315.1 (314.1..317.6) | 426.0 (424.9..428.7) | 2764 (2760..2790) | - | - |
| zeus | ends | 5 | -0.01 (-0.09..0.09) | - | - | - | - | 315.3 (314.2..317.3) | 426.5 (425.0..429.3) | 2769 (2760..2790) | - | - |

Not in the table:
- B/b1/dcgm: no dcgm-exporter or dcgmi on this PC: DCGM has no Windows build, and it is not installed in WSL. It cannot be installed by the task: `sudo -n true` says: sudo: a password is required; `apt-cache polic
- B/b2/dcgm: no dcgm-exporter or dcgmi on this PC: DCGM has no Windows build, and it is not installed in WSL. It cannot be installed by the task: `sudo -n true` says: sudo: a password is required; `apt-cache polic
- B/b3/dcgm: no dcgm-exporter or dcgmi on this PC: DCGM has no Windows build, and it is not installed in WSL. It cannot be installed by the task: `sudo -n true` says: sudo: a password is required; `apt-cache polic
- B/b4/dcgm: no dcgm-exporter or dcgmi on this PC: DCGM has no Windows build, and it is not installed in WSL. It cannot be installed by the task: `sudo -n true` says: sudo: a password is required; `apt-cache polic
- B/b5/dcgm: no dcgm-exporter or dcgmi on this PC: DCGM has no Windows build, and it is not installed in WSL. It cannot be installed by the task: `sudo -n true` says: sudo: a password is required; `apt-cache polic

## Stage C (cell 1 again at half load; load half)

Baseline: counter / DC = 1.01722 (n=10, 1.00981..1.02877); counter 193.3 (190.8..195.2) W, DC 190.0 (188.0..191.8) W, slot 1.69 (1.69..1.70) W, wall 283.6 (281.8..285.5) W.
Spread of the baseline runs: sd 0.673% of the ratio, 76.7 J per window. A five-run mean nearer to the baseline than about 0.737% (two standard errors) is not resolved.

| mode | victim | n | dev, % | reads in window | achieved Hz | J/read | call, us p50/p95 | DC W | wall W | SM MHz | GetPowerUsage integral dev, % | reader's own dE / victim's |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | ends | 10 | 0.00 (-0.93..0.93) | 0 (0..0) | - | - | - | 190.0 (188.0..191.8) | 283.6 (281.8..285.5) | 2806 (2797..2812) | - | - |
| a10 | ends | 5 | -5.01 (-11.31..-1.15) | 600 (600..600) | 10.00 (10.00..10.00) | 0.96 (0.31..2.13) | 1343 / 1683 | 187.8 (185.8..190.2) | 281.9 (279.0..286.1) | 2804 (2797..2812) | - | 1.0001 (0.9998..1.0007) |
| a100 | ends | 5 | -37.16 (-45.31..-31.86) | 6000 (6000..6001) | 100.00 (100.00..100.02) | 0.71 (0.61..0.87) | 358 / 3000 | 188.6 (186.6..190.6) | 286.8 (285.1..288.4) | 2806 (2805..2812) | - | 1.0002 (1.0000..1.0002) |

