# E1 clock lock, five interleaved pairs on batch (64 parallel, 256 in, 512 out)

Saving = 1 - J/token locked at 2475 MHz / J/token unlocked, inside each pair. Counter = NVML energy counter at the window
ends; DC = PMD2X 16-pin + slot; wall = Shelly 1 Hz integral.

| pair | order | SM MHz unlocked / locked | J/tok counter unlocked / locked | saving counter, % | saving DC, % | saving wall, % | p95 e2e locked / unlocked | tok/s change, % | flags |
|---|---|---|---|---|---|---|---|---|---|
| 1 | unlocked first | 2808 / 2460 | 0.04631 / 0.03926 | 15.22 | 15.64 | 10.47 | 1.039 | -3.6 | [] |
| 2 | locked first | 2804 / 2460 | 0.04713 / 0.03872 | 17.86 | 18.49 | 12.86 | 1.038 | -3.6 | [] |
| 3 | unlocked first | 2804 / 2460 | 0.04745 / 0.03975 | 16.24 | 16.86 | 11.57 | 1.039 | -3.6 | [] |
| 4 | unlocked first | 2803 / 2460 | 0.04754 / 0.03979 | 16.31 | 17.01 | 11.74 | 1.038 | -3.6 | [] |
| 5 | unlocked first | 2804 / 2460 | 0.04761 / 0.03987 | 16.27 | 16.85 | 11.75 | 1.039 | -3.7 | [] |

- saving by the counter, %: mean 16.376, range 15.217..17.858, n=5, 95% t-interval +-1.174
- saving by DC, %: mean 16.970, range 15.641..18.485, n=5, 95% t-interval +-1.256
- saving at the wall, %: mean 11.677, range 10.472..12.859, n=5, 95% t-interval +-1.051
- p95 end-to-end latency, locked / unlocked: mean 1.039, range 1.038..1.039, n=5, 95% t-interval +-0.000
- tokens per second, change in %: mean -3.602, range -3.735..-3.553, n=5, 95% t-interval +-0.094
- spread of the unlocked cells: 2.76% of their mean (0255: 3.6%)

Frozen rule of 0255: at least 15% less J per output token at p95 end-to-end latency of at most 1.05x.

