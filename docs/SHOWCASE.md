# Compressed Access Benchmark

hw-apex-bench measures regional reads, exact search and reproducibility on compressed data. Read each table within its stated input, runner and configuration. If you maintain a codec, [add your codec](#add-your-codec) or tell us which workload would be useful to you.

## Genomic storage, CPU and NVIDIA H100 · HW-TRUNK-GPU-1

**Same ACEAPEX v2 archive on CPU and H100, byte-exact on both.** Among the measured codecs ACEAPEX level 12 stores the fewest bytes on both chr1 and FASTQ. It leads full CPU decode at one thread on both and at sixteen threads on chr1. Zstd-seekable leads the measured CPU region latencies and full CPU decode at sixteen threads on FASTQ. ACEAPEX is slower than all three nvCOMP paths for full GPU decode in both timing modes. GPU region timings are recorded for ACEAPEX only.

This is the accepted HW-TRUNK-GPU-1 snapshot, measured on the AMD EPYC 4344P and NVIDIA H100 80GB HBM3. ACEAPEX v2.9.2 level 12 uses the released CPU and GPU libraries. BGZF and Zstd-seekable use their stock libraries with the documented harness, including a frame dispatcher for Zstd-seekable t16. nvCOMP uses batched independent chunks. Archive sizes include mandatory indexes and container overhead. Block geometry follows the measured profiles. All numbers marked P1 come from our measurements, and each link opens the accepted numeric receipt. P3 would denote an external measurement. A/A FAIL or LOADED withholds affected timings. N/S denotes an unavailable path in this test. Full decode is in ms, read latency is p50 / p99 in µs. CPU and GPU timing scopes have distinct passports. CPU full decode times include the checked XXH3 path, while GPU full decode times use prebuilt plans and flag 0 with a separate integrity check. H2D includes the pinned-host transfer.

| Corpus | Codec | Stored B | Stored % | CPU full t1 ms | CPU full t16 ms | H100 full VRAM ms | H100 H2D + decode ms | CPU 4 KiB µs | CPU 64 KiB µs | H100 4 KiB µs | H100 64 KiB µs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| chr1.fa | ACEAPEX v2 / 12 | [59,414,445 · P1][trunk-chr1] | [23.397 · P1][trunk-chr1] | [100.635 · P1][trunk-chr1-retry] | [24.798 · P1][trunk-chr1] | [12.813 · P1][trunk-h100] | [14.356 · P1][trunk-h100] | [431.212 / 642.432 · P1][trunk-chr1] | [439.460 / 879.871 · P1][trunk-chr1] | [7306.855 / 8985.102 · P1][trunk-h100] | [7312.502 / 9017.418 · P1][trunk-h100] |
| chr1.fa | BGZF / 3 | [80,538,274 · P1][trunk-chr1] | [31.716 · P1][trunk-chr1] | [503.329 · P1][trunk-chr1] | [51.469 · P1][trunk-chr1] | N/S | N/S | [132.203 / 265.804 · P1][trunk-chr1] | [264.514 / 274.089 · P1][trunk-chr1] | N/S | N/S |
| chr1.fa | Zstd-seekable / 3 | [80,693,943 · P1][trunk-chr1] | [31.777 · P1][trunk-chr1] | [201.049 · P1][trunk-chr1-retry] | [27.683 · P1][trunk-chr1] | N/S | N/S | [50.590 / 101.636 · P1][trunk-chr1] | [102.873 / 110.216 · P1][trunk-chr1] | N/S | N/S |
| chr1.fa | nvCOMP Zstd | [80,119,664 · P1][trunk-h100] | [31.551 · P1][trunk-h100] | N/S | N/S | [7.450 · P1][trunk-h100] | [9.569 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| chr1.fa | nvCOMP LZ4 | [165,324,800 · P1][trunk-h100] | [65.105 · P1][trunk-h100] | N/S | N/S | [4.950 · P1][trunk-h100] | [9.304 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| chr1.fa | nvCOMP ANS | [91,112,704 · P1][trunk-h100] | [35.880 · P1][trunk-h100] | N/S | N/S | [0.277 · P1][trunk-h100] | [2.686 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| clean.fastq | ACEAPEX v2 / 12 | [334,919,494 · P1][trunk-fastq] | [25.012 · P1][trunk-fastq] | [771.279 · P1][trunk-fastq] | [189.853 · P1][trunk-fastq-retry] | [56.677 · P1][trunk-h100] | [65.478 · P1][trunk-h100] | [1716.956 / 2639.564 · P1][trunk-fastq] | [1732.309 / 2829.059 · P1][trunk-fastq] | [52351.181 / 54626.950 · P1][trunk-h100] | [52402.351 / 54632.925 · P1][trunk-h100] |
| clean.fastq | BGZF / 3 | [367,468,147 · P1][trunk-fastq] | [27.443 · P1][trunk-fastq] | [2548.798 · P1][trunk-fastq] | [254.525 · P1][trunk-fastq] | N/S | N/S | [120.561 / 246.122 · P1][trunk-fastq] | [242.976 / 267.141 · P1][trunk-fastq] | N/S | N/S |
| clean.fastq | Zstd-seekable / 3 | [347,914,306 · P1][trunk-fastq] | [25.982 · P1][trunk-fastq] | [792.675 · P1][trunk-fastq] | [96.421 · P1][trunk-fastq] | N/S | N/S | [33.651 / 68.493 · P1][trunk-fastq-retry] | [69.561 / 77.831 · P1][trunk-fastq] | N/S | N/S |
| clean.fastq | nvCOMP Zstd | [360,021,984 · P1][trunk-h100] | [26.887 · P1][trunk-h100] | N/S | N/S | [14.831 · P1][trunk-h100] | [24.327 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| clean.fastq | nvCOMP LZ4 | [614,099,552 · P1][trunk-h100] | [45.861 · P1][trunk-h100] | N/S | N/S | [12.174 · P1][trunk-h100] | [28.383 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| clean.fastq | nvCOMP ANS | [742,753,520 · P1][trunk-h100] | [55.469 · P1][trunk-h100] | N/S | N/S | [1.493 · P1][trunk-h100] | [21.084 · P1][trunk-h100] | N/S | N/S | N/S | N/S |

[Full passport, SHA-256 identities, flags, verification and all timing boundaries][trunk-results] · [Monthly CPU refresh and GPU build preflight][trunk-monthly] · [Reproduction commands][trunk-method]. The monthly refresh is separate from this accepted machine-specific snapshot. GPU measurements require an owner-authorized run.

## Capability map

✓ = published check or measurement for the linked profile; ✗ = tested, did not meet the named condition; — = no result for this profile in the cited reports. A blank claim is not a statement about what a format can do. The sources in each row cover different workloads.

| Codec or method | Region read | Search without full target decode | Parallel decode, one archive | GPU decode | Identical archive across tested threads and runners | One archive on CPU and GPU |
|---|---|---|---|---|---|---|
| ACEAPEX v2 / 12 | ✓ [P1][trunk-results] | — | ✓ [P1][trunk-results] | ✓ [P1][trunk-results] | — | ✓ [P1][trunk-results] |
| ACEAPEX fast 3 | ✓ [region][region] | — | — | — | ✓ [archive][repro] | — |
| ACEAPEX interactive 2 | ✓ [region][region] | — | — | — | ✓ [archive][repro] | — |
| ACEAPEX (parallel pilot) | — | — | ✓ [pilot][pilot] | — | — | — |
| zstd-seekable 3 | ✓ [region][region] | — | — | — | ✓ [across runners; one writer thread tested][repro] | — |
| BGZF | ✓ [region][region] | — | ✓ [pilot][pilot] | — | ✓ [archive][repro] | — |
| rapidgzip | ✓ [region][region] | — | ✓ [pilot][pilot] | — | — | — |
| xz | ✓ [XZ adapter results][xz] | — | ✓ [pilot][pilot] | — | ✗ [one-thread archive differs][repro] | — |
| panvram parse (refrel3) | — | ✓ [search][search] | — | — | ✗ [refrel3 archive differs on Ubuntu ARM64][repro] | — |
| Your codec (community) | — | — | — | — | — | — |

The parallel pilot reports its own pinned ACEAPEX configuration. For a separate open profile and external GPU runs, see [imported Colab evidence][gpu]. The accepted v2 CPU/H100 table above uses its own pinned configuration.

## Region read

hg38 chr1 FASTA, 16 KiB independent blocks, 4 KiB requests, one persistent reader, resident archives, AMD EPYC 4344P on ace-core. Stored size includes the embedded index and required sidecars. p50 is the median request latency; p99 marks the slow tail. See [REGION-CHECK footprint table and raw samples][region].

| Reader | Stored bytes incl. indexes | Stored / original | p50 (µs) | p99 (µs) |
|---|---:|---:|---:|---:|
| ACEAPEX fast 3 | 215,841,440 | 84.999% | 1.117 | 3.055 |
| zstd-seekable 3 | 83,924,167 | 33.049% | 20.123 | 40.727 |
| ACEAPEX interactive 2 | 60,440,764 | 23.802% | 24.145 | 49.293 |
| BGZF | 82,512,968 | 32.494% | 35.196 | 70.763 |
| rapidgzip | 82,512,968 | 32.494% | 20.894 | 43.131 |

BGZF and rapidgzip read the same stored stream. The table describes resident access, not cold storage I/O.

[Plain gzip / rapidgzip, 256 KiB and 4 MiB](https://github.com/yasha1971-coder/hw-apex-bench/blob/f794319ccde5d67961f09a5889c87511ec08e297/evidence/hw-rapidgz-1/RESULTS.md): a separate test following the rapidgzip maintainer’s suggestion.

## Search chr22

UCSC hg38 chr22, warm files, Ubuntu x86-64. The published protocol uses the same 100 exact 23-mer queries for each method; all 6,239 matches were checked against the byte-search oracle. Load and cumulative query time are separate. The streaming pipelines decompress on each query; the panvram row includes its reference in stored bytes. [BENCH-AUTO-2 revision, exact-search table][search].

| Method | Load / index (ms) | 100 queries (ms) | Setup + 100 (ms) | Stored bytes |
|---|---:|---:|---:|---:|
| rg (raw) | 0.000 | 5,844.243 | 5,844.243 | 50,818,469 |
| panvram parse | 236.082 | 11,720.555 | 11,956.637 | 53,144,543 |
| zstdcat → rg | 0.000 | 19,120.439 | 19,120.439 | 10,634,490 |
| xzcat → rg | 0.000 | 28,306.337 | 28,306.337 | 10,018,992 |

## Reproducibility

The archive check compares stored size and SHA-256, separately from checking the restored bytes. “Across runners” means Ubuntu x86-64, Ubuntu ARM64 and macOS ARM64 at the same requested writer thread count. [BENCH-AUTO-3, published report, `TABLE.md`][repro] · [run #15][repro-run] · [method][repro-method].

| Writer / reader | Within each runner, requested threads | Across runners, same requested thread count |
|---|---|---|
| ACEAPEX fast 3 | Equal at 1 / 2 / 4 / 8 | Equal |
| ACEAPEX interactive 2 | Equal at 1 / 2 / 4 / 8 | Equal |
| zstd 3 | Equal at 1 / 2 / 4 / 8 | Equal |
| zstd-seekable 3 | One writer thread tested | Equal at 1 |
| xz 3 | 1 differs from 2 / 4 / 8; the latter three match | Equal |
| BGZF 3 | Equal at 1 / 2 / 4 / 8 | Equal |
| refrel3 | Equal at 1 / 2 / 4 / 8 | Ubuntu ARM64 archive differs by one byte in size |
| SDSL FM-index | One writer thread tested | Equal at 1 |
| rapidgzip | Reader only | — |

## Planned

The accepted v2 table above covers G1–G3 and the compressed-transfer path from G4 on its two genomic inputs. The following scopes describe further comparisons. The parallel single-archive pilot remains available separately.

- **G1 · One archive on CPU and GPU:** verify that both decoders return identical bytes.
- **G2 · Decode in VRAM:** measure decode with compressed input and output resident on the GPU.
- **G3 · Region from VRAM:** read requested regions without full decode; report window latency and throughput.
- **G4 · Over PCIe:** compare compressed transfer plus GPU decode with raw transfer.
- **G5 · VRAM capacity:** report the working set that fits with compressed resident data.
- **P · Parallel single-archive decode:** record worker scaling with the same archived input and documented timing boundaries.

## Nightly runs

[Live scheduled runs][nightly]. Snapshot checked on 2026-12-11 UTC; manual previews do not count as nightly runs.

| Scheduled run | GitHub Actions status | Published output |
|---|---|---|
| [#24 · 2026-12-11][night24] | Failed: core macOS A/A exceeded 5% on all three attempts | Core publisher skipped; extended publisher succeeded |
| [#17 · 2026-12-10][night17] | Failed: macOS axes 9/10 | Core table published; extended table skipped |
| [#16 · 2026-12-09][night16] | Failed: macOS axes 9/10 | Core table published; extended table skipped |

[PR #108][dns] restored the chr1 download path. [PR #112][aa112] kept the
5% A/A gate and byte checks. In the extended macOS job, if the A/A retries
are exhausted, that region cell reports status without timings, and the
incomplete grid has no Pareto labels. The core job is separate.

**Manual checks (not nightly):** [#22][check22] passed axes 9/10 on all three
runners; publication was skipped. [#23][check23] passed both publication jobs.

## Add your codec

1. Use the [working XZ adapter][adapter-example] and the [adapter contract][adapters] to prepare `codecs/NAME.sh`. Pin the upstream version and declare supported axes, dependent files and required indexes.
2. On Linux, run `./run.sh --check codecs/NAME.sh`. See [the first-run guide][quick] for prerequisites. This checks byte-exact restoration and supported reads without timing.
3. [Open a PR in hw-apex-bench][prs] with the qualification receipt, what your adapter supports and the workload you want us to compare. If you want to discuss the scope first, use the [workload issue template][workload].
4. We can agree on a shared input, settings and runner before measurement. A passing adapter check does not automatically add the codec to the nightly matrix; published rows link the specific accepted run.

## Help us get it right

If a setting, number, source link or explanation needs correcting, please use the [result or documentation issue template][correction]. If a real workload is missing, [tell us what decision you need to make][workload]. A run link or a short example helps, but you do not need to run the benchmark to report a problem. Thank you for helping make the comparisons useful.

## Rules and disclosure

Compare like-for-like rows in the same run and runner. Include mandatory indexes and sidecars in stored size. The nightly publisher withholds a table that misses A/A or byte-exact gates; an independently accepted table may still publish. See [measurement method][method] and [provenance][provenance] for scope and pinned versions. **ACEAPEX is developed by the author of this benchmark.**

Code: [Apache-2.0][license]. Measurements: [CC BY 4.0][data-license]. Cite the [project record][citation] and the measured run.

[region]: https://github.com/yasha1971-coder/hw-apex-bench/blob/8fe4145b05a4d299be51269a70bffac96d7178c8/evidence/region-check/DENSITY_PARETO.md
[pilot]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/evidence/bench-auto-2/REVISION.md#2--parallel-single-archive-decompression
[search]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/evidence/bench-auto-2/REVISION.md#4--exact-23-mer-search
[repro]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48253676624/artifacts/16260413308
[repro-method]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/benchmarks/compressed-access/EXTENDED_CALIBRATION.md#axis-9--byte-reproducibility
[xz]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/README.md#example-pick-frontier--chrx
[gpu]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/docs/RESULTS/GPU_OPEN_20260929.md
[nightly]: https://github.com/yasha1971-coder/hw-apex-bench/actions/workflows/compressed-access.yml?query=event%3Aschedule
[night17]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48618042912
[night16]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48356227435
[dns]: https://github.com/yasha1971-coder/hw-apex-bench/pull/108
[night24]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48862797324/job/150257961746
[aa112]: https://github.com/yasha1971-coder/hw-apex-bench/pull/112
[check22]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48699060926
[check23]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48741984588
[adapter-example]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/codecs/xz.sh
[adapters]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/ADAPTERS.md
[quick]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/GETTING_STARTED.md
[prs]: https://github.com/yasha1971-coder/hw-apex-bench/pulls
[workload]: https://github.com/yasha1971-coder/hw-apex-bench/issues/new?template=workload.md
[correction]: https://github.com/yasha1971-coder/hw-apex-bench/issues/new?template=result-question.md
[method]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/METHOD.md
[provenance]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/PROVENANCE.md
[license]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/LICENSE
[data-license]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/LICENSE
[citation]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/CITATION.cff
[repro-run]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48253676624

[trunk-results]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/RESULTS.md
[trunk-chr1]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl
[trunk-chr1-retry]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1-retry1.jsonl
[trunk-fastq]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl
[trunk-fastq-retry]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq-retry1.jsonl
[trunk-h100]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json
[trunk-monthly]: https://github.com/yasha1971-coder/hw-apex-bench/actions/workflows/trunk-gpu-monthly.yml
[trunk-method]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/benchmarks/trunk-gpu/README.md
