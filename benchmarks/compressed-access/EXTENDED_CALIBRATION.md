# BENCH-AUTO-3 · axes 9 and 10, preregistration

## Axis 9 · byte reproducibility

Use the existing pinned hg38 chr22 FASTA and hg19 chr22 reference. For each archive/index writer in the active build, request 1, 2, 4 and 8 threads where the writer has that option. Keep the codec, level, input, container options and all other settings fixed. On each of Ubuntu x86-64, Ubuntu ARM64 and macOS ARM64, hash the complete stored output, count its bytes and independently restore the input. Repeat the one-thread archive as a control for nondeterminism. Compare exact lengths and SHA-256 values, recording both within-runner agreement and across-runner agreement at the same requested thread count. A single-thread writer has only its 1-thread observation. A reader-only tool has no generated archive. Do not substitute four copies of a one-thread result.

Forecasts before the first run: ACEAPEX fast 3 will write identical bytes at all four thread counts on all three runners (85%). The xz `-T1` archive will differ from `-T2` on every runner (95%). Count cases only at settings that ran successfully and restored the identical input.

## Axis 10 · daily chr1 and T2T region reads

Use the complete hg38 chr1 FASTA and the complete T2T-CHM13v2.0 chr1 FASTA record CP068277.2 already pinned in `corpora.json`. Reuse REGION-CHECK's five codec configurations, 4/16/64 KiB independent blocks, 256 shared 4 KiB requests, steady-state persistent handles, separate archive-work counters, native warmup, A/A and full restoration. Record complete stored bytes with required indexes and separate fronts for size/p50 and size/p99 within each input and runner. Do not rank points across chromosomes or hosts.

Forecast before the first run: both ACEAPEX profiles will have a size/p50 Pareto point on both chromosomes on at least two runners (75%). Interactive at g=16 KiB will use less than half the stored bytes of fast 3 at the same g on both chromosomes (90%).

The first three-runner check provides an encrypted evidence bundle per runner. Review the first table before enabling publication for these two axes. Fix A/A or restore failures before accepting the relevant region grid. Keep the existing schedule independent of the first-publication decision for axes 9 and 10.
