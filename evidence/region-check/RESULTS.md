# REGION-CHECK · 2026-12-08 UTC

The [archive footprint and Pareto update](DENSITY_PARETO.md) compares both ACEAPEX profiles and includes all stored index bytes.

On the original chr1 request trace at g = read = 16 KiB, using the same current in-memory reader, ACEAPEX interactive took 33.623 / 54.072 µs (p50/p99) and ACEAPEX fast 3 took 2.595 / 4.579 µs. The p50 fell 12.96× with the profile change. The retained zstd-seekable archive took 40.421 / 42.951 and 40.386 / 44.323 µs in its two A/A arms (0.09%). HW-REGION-1 reported 32.711 / 54.592 and 41.668 / 47.389 µs for interactive and zstd on this trace. Interactive and fast use different compressed representations. The ratio between ACEAPEX and zstd therefore varies with profile, input and request shape.

In the original BENCH-AUTO-2 setup, ACEAPEX and zstd already both used g = 64 KiB. The rerun on ace-core gave 3.747 / 31.840 µs p50 (8.50×), compared with 4.38 / 47.73 µs (10.90×) on the GitHub x86 runner. Its BGZF writer used 65,280-byte members. Its rapidgzip path used a single gzip stream with a 64 KiB reader chunk setting, which did not set independent archive members. The corrected runner generates and validates equal-sized independent members, shares the same offsets and uses RAM for every reader.

The measurement ran on ace-core (AMD EPYC 4344P, CPU 0), one thread, under OVH-BENCH. All eight A/A controls passed (seven grid cells and the trace bridge). The largest grid A/A gap was 3.56%. The legacy fixture recheck passed at 0.02%. Load1 start/end was 0.39/0.53 for the grid, 0.04/0.12 for the bridge and 0.59/0.62 for the legacy check. All grid archives restored bit-for-bit, including the final partial block. Index and handle setup preceded the request loop. The p50 and p99 are medians across five batches of 256 shared requests.

The two byte columns are per-request medians. Archive bytes count RAM reads at the reader boundary (including read-ahead) or touched FAST payload spans for direct ACEAPEX pointers (including block-local overhead). They exclude opening the archive and indexes, and do not measure DRAM traffic. Decoded bytes count native output before clipping to the requested region, including extra decoded blocks where the reader prefetches. A separate counter build records zstd native block output, including output held in its internal buffer, zlib inflate output for BGZF and completed chunks for rapidgzip. The FAST reader decodes and caches whole blocks. `matched.json` contains the individual values. BGZF and rapidgzip read the same BGZF member stream with its byte-offset index.

The registered <5× forecast at chr1 g=16 KiB / read=4 KiB missed (18.01×). The fixture g=64 KiB gap was smaller than on chr1 at g=64 KiB (8.45× vs 8.94×), so that forecast also missed. ACEAPEX decoded-byte amplification was 2× / 4× / 16× for 4 KiB reads, as forecast. Both same-trace bridge predictions passed.

| Input | g, KiB | Read, KiB | Reader | p50, µs | p99, µs | Compressed B/request | Decoded B/request | Decoded/read |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| chr1 | 4 | 4 | ACEAPEX fast 3 | 0.251 | 0.751 | 8,266.0 | 8,192 | 2.00× |
| chr1 | 4 | 4 | zstd-seekable 3 | 11.842 | 12.173 | 3,025.0 | 8,192 | 2.00× |
| chr1 | 4 | 4 | BGZF (htslib 1.22.1) | 20.719 | 21.530 | 4,096.0 | 8,192 | 2.00× |
| chr1 | 4 | 4 | rapidgzip 0.16.2 | 18.029 | 33.904 | 5,817.5 | 8,192 | 2.00× |
| chr1 | 16 | 4 | ACEAPEX fast 3 | 1.117 | 2.995 | 16,439.0 | 16,384 | 4.00× |
| chr1 | 16 | 4 | zstd-seekable 3 | 20.117 | 40.926 | 5,929.0 | 16,384 | 4.00× |
| chr1 | 16 | 4 | BGZF (htslib 1.22.1) | 35.241 | 70.933 | 8,192.0 | 16,384 | 4.00× |
| chr1 | 16 | 4 | rapidgzip 0.16.2 | 20.829 | 43.030 | 5,808.0 | 16,384 | 4.00× |
| chr1 | 16 | 16 | ACEAPEX fast 3 | 1.984 | 3.506 | 30,386.5 | 32,768 | 2.00× |
| chr1 | 16 | 16 | zstd-seekable 3 | 40.110 | 44.022 | 11,775.5 | 32,768 | 2.00× |
| chr1 | 16 | 16 | BGZF (htslib 1.22.1) | 69.941 | 72.997 | 11,519.0 | 32,768 | 2.00× |
| chr1 | 16 | 16 | rapidgzip 0.16.2 | 40.867 | 46.868 | 11,545.5 | 32,768 | 2.00× |
| chr1 | 64 | 4 | ACEAPEX fast 3 | 6.021 | 12.844 | 48,758.0 | 65,536 | 16.00× |
| chr1 | 64 | 4 | zstd-seekable 3 | 53.831 | 108.464 | 22,811.5 | 65,536 | 16.00× |
| chr1 | 64 | 4 | BGZF (htslib 1.22.1) | 131.561 | 265.298 | 22,586.5 | 65,536 | 16.00× |
| chr1 | 64 | 4 | rapidgzip 0.16.2 | 60.614 | 122.550 | 22,626.5 | 65,536 | 16.00× |
| fixture | 4 | 4 | ACEAPEX fast 3 | 0.952 | 1.572 | 3,084.5 | 8,192 | 2.00× |
| fixture | 4 | 4 | zstd-seekable 3 | 5.921 | 6.231 | 1,313.5 | 8,192 | 2.00× |
| fixture | 4 | 4 | BGZF (htslib 1.22.1) | 13.395 | 18.444 | 4,096.0 | 8,192 | 2.00× |
| fixture | 4 | 4 | rapidgzip 0.16.2 | 13.470 | 26.439 | 3,256.0 | 12,288 | 3.00× |
| fixture | 16 | 4 | ACEAPEX fast 3 | 1.563 | 3.116 | 9,996.0 | 16,384 | 4.00× |
| fixture | 16 | 4 | zstd-seekable 3 | 8.937 | 18.375 | 8,662.0 | 16,384 | 4.00× |
| fixture | 16 | 4 | BGZF (htslib 1.22.1) | 24.101 | 57.227 | 9,129.5 | 16,384 | 4.00× |
| fixture | 16 | 4 | rapidgzip 0.16.2 | 13.996 | 39.785 | 9,130.5 | 16,384 | 4.00× |
| fixture | 64 | 4 | ACEAPEX fast 3 | 3.747 | 7.855 | 35,976.0 | 65,536 | 16.00× |
| fixture | 64 | 4 | zstd-seekable 3 | 31.649 | 63.049 | 31,078.5 | 65,536 | 16.00× |
| fixture | 64 | 4 | BGZF (htslib 1.22.1) | 95.559 | 191.369 | 32,994.0 | 65,536 | 16.00× |
| fixture | 64 | 4 | rapidgzip 0.16.2 | 50.230 | 101.591 | 32,994.0 | 65,536 | 16.00× |

[Forecast and protocol](../../benchmarks/compressed-access/REGION_CHECK_CALIBRATION.md). [HW-REGION-1 results](../hw-region-1/RESULTS.md). [BENCH-AUTO-2 accepted pilot](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48115658268/attempts/2).
