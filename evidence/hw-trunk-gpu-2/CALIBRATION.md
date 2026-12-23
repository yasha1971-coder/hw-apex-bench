# HW-TRUNK-GPU-2 — preregistration (18 Dec 2026)

The first step reuses the audited HW-TRUNK-GPU-1 snapshot without timed runs. Its numbers are independent of any forthcoming region-oriented profile. The second step starts once the released `--ra` option is present in a pinned, reviewed ACEAPEX revision. GPU timing waits for the dedicated GPU implementation and owner authorization.

## Predictions before any new measurements

- Coordinator prediction: chr1 level 12 with `--ra` (64 KiB blocks) should have 4 KiB CPU read p50 about 49 µs and stored bytes about 0.43% above the original level 12. The reference observation used an instrumented reader with the original chr1 input; this run will use the stock library. We treat 49 µs as a point forecast and +0.43% as relative stored-byte change.
- HW: probability 80% that chr1 4 KiB CPU p50 falls below 70 µs and stored bytes increase by less than 1% relative to the accepted HW-TRUNK-GPU-1 archive, with the same input and encoder thread count. Probability 70% that chr1 4 KiB CPU p99 falls below 120 µs. Probability 75% that FASTQ stored bytes increase by more than 1%. The earlier instrumented FASTQ was a different input, so it is only a directional basis for that forecast.

## Arbiter and passport

Use the existing HW-TRUNK-GPU-1 inputs (the same SHA-256 values), pinned CPU and companion codec libraries, identical persistent-reader 1,000 offsets per length (4 KiB and 64 KiB, including endpoints), and stock v2 decoder. Pin and hash the actual `--ra` revision and binaries. Record full t1 and t16, stored bytes including indexes, p50 and p99. Require byte-exact full and region restoration, including the original SHA-256 and slice digests, and the same A/A limits (2% t1 and sections, 5% t16), admission and selective retry rules as HW-TRUNK-GPU-1. CPU measurement on ace-core holds the shared OVH-BENCH lock. Preserve all attempts. Report a failed gate without numeric performance publication.

The published predecessor is the reference for size and latency only where input, profile, configuration and timing boundary are displayed. The new source revision and profile will be explicit in its passport. The GPU path remains pending; no estimate occupies an unmeasured cell.

Reference: [HW-TRUNK-GPU-1 results and passport](../hw-trunk-gpu-1/RESULTS.md), [harness](../../benchmarks/trunk-gpu/README.md).

## Scope amendment (18 Dec 2026)

By owner direction, accepted step 2 starts after upstream --ra has been merged. Pre-merge candidate receipts are retained separately. This first-step PR presents only the previously accepted HW-TRUNK-GPU-1 snapshot. Predictions and measurement gates above remain the registered ones.

## Upstream merge receipt (18 Dec 2026)

ACEAPEX PR [#133](https://github.com/yasha1971-coder/aceapex/pull/133) merged into `dev` at 2026-12-18T10:07:48Z as commit `9bb3900f7bed45fcc9780db5c75c3cce2ad0c952`, with parents `95a4b14597f2c41938b5e1704a0dd657105fcb17` and `e39a69600edc22ea075ae68fc1d7adfcd15c40c9`. The merge commit and measured second parent have the identical Git tree `f6b421ae54c8f585c77f4962f7e9c10b32b0b596`. The recorded pre-merge CPU binaries and receipts remain the measurement passport; the merged source tree satisfies the admission gate. No timing is repeated and no binary identity is inferred for a different build. GPU performance for the RA profile remains unmeasured.
