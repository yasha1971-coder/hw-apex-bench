# Benchmark details

[Back to the showcase](SHOWCASE.md)

## HW-TRUNK-GPU-1 method

This is the accepted HW-TRUNK-GPU-1 snapshot, measured on the AMD EPYC 4344P and NVIDIA H100 80GB HBM3. ACEAPEX v2.9.2 level 12 uses the released CPU and GPU libraries. BGZF and Zstd-seekable use their stock libraries with the documented harness, including a frame dispatcher for Zstd-seekable t16. nvCOMP uses batched independent chunks. Archive sizes include mandatory indexes and container overhead. Block geometry follows the measured profiles. All numbers marked P1 come from our measurements, and each link opens the accepted numeric receipt. P3 would denote an external measurement. A/A FAIL or LOADED withholds affected timings. N/S denotes an unavailable path in this test. Full decode is in ms, read latency is p50 / p99 in µs. CPU and GPU timing scopes have distinct passports. CPU full decode times include the checked XXH3 path, while GPU full decode times use prebuilt plans and flag 0 with a separate integrity check. H2D includes the pinned-host transfer.

[Full passport, SHA-256 identities, flags, verification and all timing boundaries][trunk-results] · [Monthly CPU refresh and GPU build preflight][trunk-monthly] · [Reproduction commands][trunk-method]. The monthly refresh is separate from this accepted machine-specific snapshot. GPU measurements require an owner-authorized run.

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

[region]: https://github.com/yasha1971-coder/hw-apex-bench/blob/8fe4145b05a4d299be51269a70bffac96d7178c8/evidence/region-check/DENSITY_PARETO.md
[search]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/evidence/bench-auto-2/REVISION.md#4--exact-23-mer-search
[repro]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48253676624/artifacts/16260413308
[repro-method]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/benchmarks/compressed-access/EXTENDED_CALIBRATION.md#axis-9--byte-reproducibility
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
[repro-run]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48253676624
[trunk-results]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/RESULTS.md
[trunk-monthly]: https://github.com/yasha1971-coder/hw-apex-bench/actions/workflows/trunk-gpu-monthly.yml
[trunk-method]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/benchmarks/trunk-gpu/README.md
