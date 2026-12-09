# BENCH-AUTO-3 · axes 9 and 10

Archive letters identify equal byte counts and SHA-256 within a codec across the table. Numbers before the colon are requested threads. Single-thread writers list only 1. Both Pareto fronts compare complete stored bytes and latency within the same chromosome and runner.

## 9 · Archive reproducibility

| Writer / reader | ubuntu-24.04 | ubuntu-24.04-arm | macos-15 | Across runners at the same thread count |
| --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 1: A 29,280,237 B; 2: A 29,280,237 B; 4: A 29,280,237 B; 8: A 29,280,237 B · A/A equal | 1: A 29,280,237 B; 2: A 29,280,237 B; 4: A 29,280,237 B; 8: A 29,280,237 B · A/A equal | 1: A 29,280,237 B; 2: A 29,280,237 B; 4: A 29,280,237 B; 8: A 29,280,237 B · A/A equal | 1: equal; 2: equal; 4: equal; 8: equal |
| ACEAPEX interactive 2 | 1: A 11,288,496 B; 2: A 11,288,496 B; 4: A 11,288,496 B; 8: A 11,288,496 B · A/A equal | 1: A 11,288,496 B; 2: A 11,288,496 B; 4: A 11,288,496 B; 8: A 11,288,496 B · A/A equal | 1: A 11,288,496 B; 2: A 11,288,496 B; 4: A 11,288,496 B; 8: A 11,288,496 B · A/A equal | 1: equal; 2: equal; 4: equal; 8: equal |
| zstd 3 | 1: A 12,744,564 B; 2: A 12,744,564 B; 4: A 12,744,564 B; 8: A 12,744,564 B · A/A equal | 1: A 12,744,564 B; 2: A 12,744,564 B; 4: A 12,744,564 B; 8: A 12,744,564 B · A/A equal | 1: A 12,744,564 B; 2: A 12,744,564 B; 4: A 12,744,564 B; 8: A 12,744,564 B · A/A equal | 1: equal; 2: equal; 4: equal; 8: equal |
| zstd-seekable 3 | 1: A 13,189,356 B · A/A equal | 1: A 13,189,356 B · A/A equal | 1: A 13,189,356 B · A/A equal | 1: equal |
| xz 3 | 1: A 11,556,104 B; 2: B 11,558,728 B; 4: B 11,558,728 B; 8: B 11,558,728 B · A/A equal | 1: A 11,556,104 B; 2: B 11,558,728 B; 4: B 11,558,728 B; 8: B 11,558,728 B · A/A equal | 1: A 11,556,104 B; 2: B 11,558,728 B; 4: B 11,558,728 B; 8: B 11,558,728 B · A/A equal | 1: equal; 2: equal; 4: equal; 8: equal |
| BGZF 3 | 1: A 13,418,360 B; 2: A 13,418,360 B; 4: A 13,418,360 B; 8: A 13,418,360 B · A/A equal | 1: A 13,418,360 B; 2: A 13,418,360 B; 4: A 13,418,360 B; 8: A 13,418,360 B · A/A equal | 1: A 13,418,360 B; 2: A 13,418,360 B; 4: A 13,418,360 B; 8: A 13,418,360 B · A/A equal | 1: equal; 2: equal; 4: equal; 8: equal |
| refrel3 | 1: A 813,878 B; 2: A 813,878 B; 4: A 813,878 B; 8: A 813,878 B · A/A equal | 1: B 813,877 B; 2: B 813,877 B; 4: B 813,877 B; 8: B 813,877 B · A/A equal | 1: A 813,878 B; 2: A 813,878 B; 4: A 813,878 B; 8: A 813,878 B · A/A equal | 1: different; 2: different; 4: different; 8: different |
| SDSL FM-index | 1: A 18,812,469 B · A/A equal | 1: A 18,812,469 B · A/A equal | 1: A 18,812,469 B · A/A equal | 1: equal |
| rapidgzip | Reader only | Reader only | Reader only | — |

## 10 · hg38 chr1 · ubuntu-24.04 · 4 KiB reads

| Reader | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Compressed B/read | Decoded B/read | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 234173422 | 92.218 | 0.512 | 1.236 | 8266.0 | 8192.0 | Yes | Yes |
| ACEAPEX interactive 2 | 4 | 63421483 | 24.975 | 40.440 | 82.228 | 16848.5 | 8192.0 | Yes | Yes |
| zstd-seekable 3 | 4 | 87184580 | 34.333 | 15.145 | 23.401 | 3025.0 | 8192.0 | Yes | Yes |
| BGZF | 4 | 87646146 | 34.515 | 30.520 | 38.612 | 4096.0 | 8192.0 |  |  |
| rapidgzip | 4 | 87646146 | 34.515 | 37.386 | 66.800 | 5817.5 | 8192.0 |  |  |
| ACEAPEX fast 3 | 16 | 215841440 | 84.999 | 1.627 | 4.008 | 16439.0 | 16384.0 | Yes | Yes |
| ACEAPEX interactive 2 | 16 | 60440764 | 23.802 | 43.220 | 86.945 | 16923.5 | 16384.0 | Yes | Yes |
| zstd-seekable 3 | 16 | 83924167 | 33.049 | 24.291 | 53.665 | 5929.0 | 16384.0 | Yes | Yes |
| BGZF | 16 | 82512968 | 32.494 | 49.587 | 105.728 | 8192.0 | 16384.0 |  |  |
| rapidgzip | 16 | 82512968 | 32.494 | 32.529 | 79.877 | 5808.0 | 16384.0 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 185043346 | 72.870 | 6.905 | 15.024 | 48758.0 | 65536.0 | Yes | Yes |
| ACEAPEX interactive 2 | 64 | 59667955 | 23.497 | 76.816 | 130.294 | 33472.0 | 65536.0 | Yes | Yes |
| zstd-seekable 3 | 64 | 80693943 | 31.777 | 63.697 | 132.666 | 22811.5 | 65536.0 |  |  |
| BGZF | 64 | 80540741 | 31.717 | 183.951 | 376.740 | 22586.5 | 65536.0 |  |  |
| rapidgzip | 64 | 80540741 | 31.717 | 88.893 | 193.300 | 22626.5 | 65536.0 |  |  |

## 10 · T2T chr1 · ubuntu-24.04 · 4 KiB reads

| Reader | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Compressed B/read | Decoded B/read | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 237820680 | 94.564 | 0.567 | 1.446 | 8237.0 | 8192.0 | Yes | Yes |
| ACEAPEX interactive 2 | 4 | 67478700 | 26.831 | 47.064 | 95.812 | 17653.0 | 8192.0 | Yes | Yes |
| zstd-seekable 3 | 4 | 90386912 | 35.940 | 15.178 | 23.149 | 3050.0 | 8192.0 | Yes | Yes |
| BGZF | 4 | 90875106 | 36.134 | 30.814 | 38.769 | 4096.0 | 8192.0 |  |  |
| rapidgzip | 4 | 90875106 | 36.134 | 38.846 | 64.236 | 3103.0 | 8192.0 |  |  |
| ACEAPEX fast 3 | 16 | 214127447 | 85.143 | 1.941 | 5.623 | 15412.0 | 16384.0 | Yes | Yes |
| ACEAPEX interactive 2 | 16 | 64578760 | 25.678 | 49.313 | 103.714 | 17704.0 | 16384.0 | Yes | Yes |
| zstd-seekable 3 | 16 | 85936192 | 34.171 | 24.364 | 55.063 | 5963.5 | 16384.0 | Yes | Yes |
| BGZF | 16 | 84661783 | 33.664 | 49.996 | 106.550 | 8192.0 | 16384.0 |  |  |
| rapidgzip | 16 | 84661783 | 33.664 | 32.411 | 76.521 | 5823.5 | 16384.0 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 180109491 | 71.616 | 7.035 | 14.818 | 47480.0 | 65536.0 | Yes | Yes |
| ACEAPEX interactive 2 | 64 | 63766035 | 25.355 | 90.738 | 146.226 | 35068.0 | 65536.0 | Yes | Yes |
| zstd-seekable 3 | 64 | 81564942 | 32.432 | 62.191 | 130.250 | 22795.5 | 65536.0 |  |  |
| BGZF | 64 | 82419141 | 32.772 | 185.928 | 379.812 | 22757.0 | 65536.0 |  |  |
| rapidgzip | 64 | 82419141 | 32.772 | 89.315 | 192.964 | 22761.5 | 65536.0 |  |  |

## 10 · hg38 chr1 · ubuntu-24.04-arm · 4 KiB reads

| Reader | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Compressed B/read | Decoded B/read | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 234173422 | 92.218 | 0.620 | 1.552 | 8266.0 | 8192.0 | Yes | Yes |
| ACEAPEX interactive 2 | 4 | 63421483 | 24.975 | 39.210 | 79.875 | 16848.5 | 8192.0 |  | Yes |
| zstd-seekable 3 | 4 | 87184580 | 34.333 | 19.171 | 26.606 | 3025.0 | 8192.0 | Yes | Yes |
| BGZF | 4 | 87646146 | 34.515 | 25.038 | 33.366 | 4096.0 | 8192.0 |  |  |
| rapidgzip | 4 | 87646146 | 34.515 | 56.285 | 103.570 | 5817.5 | 8192.0 |  |  |
| ACEAPEX fast 3 | 16 | 215841440 | 84.999 | 1.808 | 4.560 | 16439.0 | 16384.0 | Yes | Yes |
| ACEAPEX interactive 2 | 16 | 60440764 | 23.802 | 39.182 | 99.035 | 16923.5 | 16384.0 | Yes | Yes |
| zstd-seekable 3 | 16 | 83924167 | 33.049 | 32.694 | 69.052 | 5929.0 | 16384.0 | Yes | Yes |
| BGZF | 16 | 82512968 | 32.494 | 41.102 | 84.643 | 8192.0 | 16384.0 |  |  |
| rapidgzip | 16 | 82512968 | 32.494 | 54.025 | 134.576 | 5808.0 | 16384.0 |  |  |
| ACEAPEX fast 3 | 64 | 185043346 | 72.870 | 8.831 | 18.783 | 48758.0 | 65536.0 | Yes | Yes |
| ACEAPEX interactive 2 | 64 | 59667955 | 23.497 | 69.960 | 117.321 | 33472.0 | 65536.0 | Yes | Yes |
| zstd-seekable 3 | 64 | 80693943 | 31.777 | 90.647 | 183.789 | 22811.5 | 65536.0 |  |  |
| BGZF | 64 | 80540741 | 31.717 | 151.863 | 307.142 | 22586.5 | 65536.0 |  |  |
| rapidgzip | 64 | 80540741 | 31.717 | 171.206 | 360.067 | 22626.5 | 65536.0 |  |  |

## 10 · T2T chr1 · ubuntu-24.04-arm · 4 KiB reads

| Reader | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Compressed B/read | Decoded B/read | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 237820680 | 94.564 | 0.664 | 1.720 | 8237.0 | 8192.0 | Yes | Yes |
| ACEAPEX interactive 2 | 4 | 67478700 | 26.831 | 44.245 | 94.067 | 17653.0 | 8192.0 |  | Yes |
| zstd-seekable 3 | 4 | 90386912 | 35.940 | 18.855 | 27.695 | 3050.0 | 8192.0 | Yes | Yes |
| BGZF | 4 | 90875106 | 36.134 | 24.851 | 32.790 | 4096.0 | 8192.0 |  |  |
| rapidgzip | 4 | 90875106 | 36.134 | 49.645 | 99.738 | 3103.0 | 8192.0 |  |  |
| ACEAPEX fast 3 | 16 | 214127447 | 85.143 | 2.128 | 4.560 | 15412.0 | 16384.0 | Yes | Yes |
| ACEAPEX interactive 2 | 16 | 64578760 | 25.678 | 43.154 | 98.586 | 17704.0 | 16384.0 | Yes | Yes |
| zstd-seekable 3 | 16 | 85936192 | 34.171 | 32.254 | 68.836 | 5963.5 | 16384.0 | Yes | Yes |
| BGZF | 16 | 84661783 | 33.664 | 41.517 | 84.524 | 8192.0 | 16384.0 | Yes | Yes |
| rapidgzip | 16 | 84661783 | 33.664 | 53.585 | 132.872 | 5823.5 | 16384.0 |  |  |
| ACEAPEX fast 3 | 64 | 180109491 | 71.616 | 9.131 | 18.991 | 47480.0 | 65536.0 | Yes | Yes |
| ACEAPEX interactive 2 | 64 | 63766035 | 25.355 | 82.035 | 133.368 | 35068.0 | 65536.0 | Yes | Yes |
| zstd-seekable 3 | 64 | 81564942 | 32.432 | 89.043 | 181.670 | 22795.5 | 65536.0 |  |  |
| BGZF | 64 | 82419141 | 32.772 | 153.803 | 310.902 | 22757.0 | 65536.0 |  |  |
| rapidgzip | 64 | 82419141 | 32.772 | 173.014 | 370.066 | 22761.5 | 65536.0 |  |  |

## 10 · hg38 chr1 · macos-15 · 4 KiB reads

| Reader | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Compressed B/read | Decoded B/read | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 234173422 | 92.218 | 0.750 | 4.708 | 0.0 | 8192.0 | Yes | Yes |
| ACEAPEX interactive 2 | 4 | 63421483 | 24.975 | 43.416 | 91.250 | 16848.5 | 8192.0 | Yes | Yes |
| zstd-seekable 3 | 4 | 87184580 | 34.333 | 20.083 | 35.417 | 3025.0 | 8192.0 | Yes | Yes |
| BGZF | 4 | 87646146 | 34.515 | 16.333 | 22.917 | 4096.0 | 8192.0 | Yes | Yes |
| rapidgzip | 4 | 87646146 | 34.515 | 34.125 | 60.625 | 5817.5 | 8192.0 |  |  |
| ACEAPEX fast 3 | 16 | 215841440 | 84.999 | 1.584 | 4.833 | 0.0 | 16384.0 | Yes | Yes |
| ACEAPEX interactive 2 | 16 | 60440764 | 23.802 | 43.709 | 103.417 | 16923.5 | 16384.0 | Yes | Yes |
| zstd-seekable 3 | 16 | 83924167 | 33.049 | 34.188 | 135.916 | 5929.0 | 16384.0 |  |  |
| BGZF | 16 | 82512968 | 32.494 | 23.438 | 86.917 | 8192.0 | 16384.0 | Yes | Yes |
| rapidgzip | 16 | 82512968 | 32.494 | 33.417 | 105.875 | 5808.0 | 16384.0 |  |  |
| ACEAPEX fast 3 | 64 | 185043346 | 72.870 | 7.250 | 15.333 | 0.0 | 65536.0 | Yes | Yes |
| ACEAPEX interactive 2 | 64 | 59667955 | 23.497 | 90.667 | 296.167 | 33472.0 | 65536.0 | Yes | Yes |
| zstd-seekable 3 | 64 | 80693943 | 31.777 | 90.938 | 314.125 | 22811.5 | 65536.0 |  |  |
| BGZF | 64 | 80540741 | 31.717 | 74.583 | 303.792 | 22586.5 | 65536.0 |  |  |
| rapidgzip | 64 | 80540741 | 31.717 | 97.500 | 759.083 | 22626.5 | 65536.0 |  |  |

## 10 · T2T chr1 · macos-15 · 4 KiB reads

| Reader | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Compressed B/read | Decoded B/read | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 237820680 | 94.564 | 0.750 | 1.542 | 0.0 | 8192.0 | Yes | Yes |
| ACEAPEX interactive 2 | 4 | 67478700 | 26.831 | 73.354 | 201.625 | 17653.0 | 8192.0 |  |  |
| zstd-seekable 3 | 4 | 90386912 | 35.940 | 20.292 | 72.917 | 3050.0 | 8192.0 | Yes |  |
| BGZF | 4 | 90875106 | 36.134 | 15.833 | 19.417 | 4096.0 | 8192.0 | Yes | Yes |
| rapidgzip | 4 | 90875106 | 36.134 | 37.750 | 136.125 | 3103.0 | 8192.0 |  |  |
| ACEAPEX fast 3 | 16 | 214127447 | 85.143 | 1.895 | 4.375 | 0.0 | 16384.0 | Yes | Yes |
| ACEAPEX interactive 2 | 16 | 64578760 | 25.678 | 49.980 | 112.583 | 17704.0 | 16384.0 | Yes | Yes |
| zstd-seekable 3 | 16 | 85936192 | 34.171 | 35.062 | 119.583 | 5963.5 | 16384.0 |  |  |
| BGZF | 16 | 84661783 | 33.664 | 21.834 | 43.416 | 8192.0 | 16384.0 | Yes | Yes |
| rapidgzip | 16 | 84661783 | 33.664 | 32.355 | 83.917 | 5823.5 | 16384.0 |  |  |
| ACEAPEX fast 3 | 64 | 180109491 | 71.616 | 7.667 | 28.792 | 0.0 | 65536.0 | Yes |  |
| ACEAPEX interactive 2 | 64 | 63766035 | 25.355 | 91.959 | 160.125 | 35068.0 | 65536.0 | Yes | Yes |
| zstd-seekable 3 | 64 | 81564942 | 32.432 | 86.917 | 174.541 | 22795.5 | 65536.0 |  |  |
| BGZF | 64 | 82419141 | 32.772 | 73.959 | 150.667 | 22757.0 | 65536.0 |  |  |
| rapidgzip | 64 | 82419141 | 32.772 | 96.000 | 203.083 | 22761.5 | 65536.0 |  |  |

## Forecast vs. evidence

| Forecast | Probability | Verdict |
| --- | --- | --- |
| ACEAPEX fast 3 identical at all thread counts and all runners | 85% | HIT |
| xz 1 vs 2 differs on every runner | 95% | HIT |
| Both ACEAPEX profiles on both chr1 size/p50 fronts on at least two runners | 75% | HIT (3/3) |
| Interactive 16 KiB less than half the fast bytes on both genomes | 90% | HIT (6/6) |
