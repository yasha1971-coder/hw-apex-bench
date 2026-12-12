# REGION-CHECK · archive footprint and latency

On ace-core, the chr1 g=16 KiB cells span three points on both Pareto fronts. ACEAPEX fast 3 stores 84.999% of the input, zstd-seekable stores 33.049%, and ACEAPEX interactive 2 stores 23.802%. At 4 KiB requests the matching p50 values are 1.117, 20.123 and 24.145 µs. On the synthetic fixture, zstd-seekable at g=4 KiB dominates all interactive 2 points. The two inputs have independent fronts.

The input, 256 offsets, RAM residency and one persistent reader per row are unchanged. ACEAPEX interactive is encoded using HW-REGION-1's pinned commit and settings, and read through the same current ACEAPEX library as fast 3. Both inputs and the final short block passed full byte-for-byte restoration. CPU0 was pinned under OVH-BENCH. Load1 was 0.32 at entry and 0.51 at exit. All seven cells passed A/A, with a maximum gap of 3.73%. Record UTC 2026-12-08 22:46:04 to 22:46:26 (2026-12-09 in Kyiv).

Total bytes include the embedded index and required sidecar. Stored % is total bytes divided by input bytes. The traffic columns are per-request medians. Interactive archive traffic is encoded stream bytes fetched on cache misses. Decoded bytes are reconstructed corpus bytes before clipping. Setup and intermediate streams are outside these counters. See the [original REGION-CHECK](RESULTS.md) for the legacy profile bridge.

Forecasts all passed. At g=16 KiB, chr1 interactive used 28.00% of fast 3's stored bytes and had 21.62× its p50. Both profiles have points on the chr1 size/p50 front. Zstd-seekable has a point on each fixture front. Both fronts are evaluated separately before rounding and across all block sizes for the same input and request length.

| Input | g, KiB | Read, KiB | Reader | Total stored B | Stored % | p50, µs | p99, µs | Compressed B/read | Decoded B/read | Size/p50 Pareto | Size/p99 Pareto |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| chr1 | 4 | 4 | ACEAPEX fast 3 | 234,173,422 | 92.218 | 0.260 | 0.761 | 8,266.0 | 8,192 | Yes | Yes |
| chr1 | 4 | 4 | ACEAPEX interactive 2 | 63,421,483 | 24.975 | 24.050 | 47.770 | 16,848.5 | 8,192 | Yes | Yes |
| chr1 | 4 | 4 | zstd-seekable 3 | 87,184,580 | 34.333 | 11.897 | 12.353 | 3,025.0 | 8,192 | Yes | Yes |
| chr1 | 4 | 4 | BGZF | 87,646,146 | 34.515 | 20.759 | 21.530 | 4,096.0 | 8,192 |  |  |
| chr1 | 4 | 4 | rapidgzip | 87,646,146 | 34.515 | 18.730 | 34.435 | 5,817.5 | 8,192 |  |  |
| chr1 | 16 | 4 | ACEAPEX fast 3 | 215,841,440 | 84.999 | 1.117 | 3.055 | 16,439.0 | 16,384 | Yes | Yes |
| chr1 | 16 | 4 | ACEAPEX interactive 2 | 60,440,764 | 23.802 | 24.145 | 49.293 | 16,923.5 | 16,384 | Yes | Yes |
| chr1 | 16 | 4 | zstd-seekable 3 | 83,924,167 | 33.049 | 20.123 | 40.727 | 5,929.0 | 16,384 | Yes | Yes |
| chr1 | 16 | 4 | BGZF | 82,512,968 | 32.494 | 35.196 | 70.763 | 8,192.0 | 16,384 |  |  |
| chr1 | 16 | 4 | rapidgzip | 82,512,968 | 32.494 | 20.894 | 43.131 | 5,808.0 | 16,384 | Yes | Yes |
| chr1 | 64 | 4 | ACEAPEX fast 3 | 185,043,346 | 72.870 | 6.001 | 12.714 | 48,758.0 | 65,536 | Yes |  |
| chr1 | 64 | 4 | ACEAPEX interactive 2 | 59,667,955 | 23.497 | 44.258 | 80.381 | 33,472.0 | 65,536 | Yes | Yes |
| chr1 | 64 | 4 | zstd-seekable 3 | 80,693,943 | 31.777 | 53.876 | 108.533 | 22,811.5 | 65,536 |  |  |
| chr1 | 64 | 4 | BGZF | 80,540,741 | 31.717 | 132.213 | 266.150 | 22,586.5 | 65,536 |  |  |
| chr1 | 64 | 4 | rapidgzip | 80,540,741 | 31.717 | 60.503 | 122.329 | 22,626.5 | 65,536 |  |  |
| chr1 | 16 | 16 | ACEAPEX fast 3 | 215,841,440 | 84.999 | 1.938 | 3.547 | 30,386.5 | 32,768 | Yes | Yes |
| chr1 | 16 | 16 | ACEAPEX interactive 2 | 60,440,764 | 23.802 | 36.489 | 51.868 | 17,213.0 | 32,768 | Yes | Yes |
| chr1 | 16 | 16 | zstd-seekable 3 | 83,924,167 | 33.049 | 40.180 | 43.091 | 11,775.5 | 32,768 |  | Yes |
| chr1 | 16 | 16 | BGZF | 82,512,968 | 32.494 | 70.031 | 73.007 | 11,519.0 | 32,768 |  |  |
| chr1 | 16 | 16 | rapidgzip | 82,512,968 | 32.494 | 40.927 | 47.820 | 11,545.5 | 32,768 |  | Yes |
| fixture | 4 | 4 | ACEAPEX fast 3 | 15,191,135 | 60.364 | 0.942 | 1.072 | 3,084.5 | 8,192 | Yes | Yes |
| fixture | 4 | 4 | ACEAPEX interactive 2 | 12,522,229 | 49.759 | 19.887 | 60.805 | 67,627.5 | 8,192 |  |  |
| fixture | 4 | 4 | zstd-seekable 3 | 11,593,863 | 46.070 | 5.891 | 6.192 | 1,313.5 | 8,192 | Yes | Yes |
| fixture | 4 | 4 | BGZF | 12,311,543 | 48.922 | 13.400 | 18.414 | 4,096.0 | 8,192 |  |  |
| fixture | 4 | 4 | rapidgzip | 12,311,543 | 48.922 | 13.515 | 27.652 | 3,256.0 | 12,288 |  |  |
| fixture | 16 | 4 | ACEAPEX fast 3 | 14,313,872 | 56.878 | 1.553 | 3.146 | 9,996.0 | 16,384 | Yes | Yes |
| fixture | 16 | 4 | ACEAPEX interactive 2 | 12,143,451 | 48.254 | 39.900 | 86.422 | 70,661.0 | 16,384 |  |  |
| fixture | 16 | 4 | zstd-seekable 3 | 11,646,596 | 46.279 | 9.007 | 18.555 | 8,662.0 | 16,384 |  |  |
| fixture | 16 | 4 | BGZF | 12,291,946 | 48.844 | 24.110 | 57.248 | 9,129.5 | 16,384 |  |  |
| fixture | 16 | 4 | rapidgzip | 12,291,946 | 48.844 | 14.031 | 39.304 | 9,130.5 | 16,384 |  |  |
| fixture | 64 | 4 | ACEAPEX fast 3 | 13,819,328 | 54.913 | 3.737 | 7.895 | 35,976.0 | 65,536 | Yes |  |
| fixture | 64 | 4 | ACEAPEX interactive 2 | 12,019,727 | 47.762 | 75.772 | 109.426 | 76,881.5 | 65,536 |  |  |
| fixture | 64 | 4 | zstd-seekable 3 | 11,939,615 | 47.444 | 31.630 | 62.998 | 31,078.5 | 65,536 |  |  |
| fixture | 64 | 4 | BGZF | 12,675,894 | 50.369 | 95.454 | 191.259 | 32,994.0 | 65,536 |  |  |
| fixture | 64 | 4 | rapidgzip | 12,675,894 | 50.369 | 50.244 | 101.130 | 32,994.0 | 65,536 |  |  |

[Individual samples and counters](density.json). [Preregistered method](../../benchmarks/compressed-access/REGION_CHECK_CALIBRATION.md).

## 2026-12-12 · chr1, 4 KiB reads with indexed_gzip and Blosc2

Same-run comparison on one pinned ace-core CPU, with archives resident in RAM. Native rows use 16 KiB archive blocks. This series uses the 1,000-offset HW-RAPIDGZ-1 trace for each of five rounds. Both Pareto fronts are scoped to this table. [Full method and controls](../hw-adapt-meas-1/RESULTS.md).

| Reader | Block / spacing | Archive B | Sidecar B | Total B | Stored % | p50 µs | p99 µs | Open/import µs | Size/p50 Pareto | Size/p99 Pareto |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| ACEAPEX interactive 2 | 16 KiB | 60,440,764 | 0 | 60,440,764 | 23.802 | 24.531 | 50.164 | — | Yes | Yes |
| rapidgzip 4 MiB | 4 MiB target | 74,778,108 | 194,321 | 74,972,429 | 29.524 | 3043.972 | 3512.111 | 1218.958 |  |  |
| indexed_gzip 4 MiB | 4 MiB target | 74,778,108 | 1,901,641 | 76,679,749 | 30.197 | 27175.172 | 31609.484 | 218.410 |  |  |
| Blosc2 Zstd, 64 KiB | 64 KiB in 64 KiB chunks | 78,452,270 | 0 | 78,452,270 | 30.895 | 56.135 | 112.131 | 41.909 |  |  |
| Blosc2 Zstd, 16 KiB | 16 KiB in 64 KiB chunks | 78,498,641 | 0 | 78,498,641 | 30.913 | 17.844 | 36.208 | 50.014 | Yes | Yes |
| BGZF (htslib) | 16 KiB | 82,264,992 | 247,976 | 82,512,968 | 32.494 | 35.627 | 71.754 | — |  |  |
| zstd-seekable 3 | 16 KiB | 83,924,167 | 0 | 83,924,167 | 33.049 | 20.589 | 41.779 | — |  |  |
| indexed_gzip 256 KiB | 256 KiB target | 74,778,108 | 21,540,455 | 96,318,563 | 37.930 | 1957.678 | 2295.889 | 2496.564 |  |  |
| Blosc2 LZ4, 64 KiB | 64 KiB in 64 KiB chunks | 160,617,523 | 0 | 160,617,523 | 63.251 | 29.535 | 58.680 | 64.821 |  |  |
| Blosc2 LZ4, 16 KiB | 16 KiB in 64 KiB chunks | 166,137,718 | 0 | 166,137,718 | 65.425 | 8.466 | 16.381 | 115.998 | Yes | Yes |
| ACEAPEX fast 3 | 16 KiB | 215,841,440 | 0 | 215,841,440 | 84.999 | 1.362 | 3.317 | — | Yes | Yes |
