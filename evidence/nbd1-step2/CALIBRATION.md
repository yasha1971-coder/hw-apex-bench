# NBD-1 step 2 — prediction and controls, 2026-12-07

Use the Step 1 SQLite image and client trace unchanged on ace-core, CPU0. The comparison tells Yakov whether the reader meets both original gates: 55 µs p50 and at most 228,564,864 B, the xz 64 KiB reference. Include zstd-seekable 64 KiB at levels 3 and 19 as the same-run comparator.

- P1 (60%): median fast native block decoding at level 5 is 5–10 µs, excluding verification and copying. The fast decode is less than half of client p50.
- P2 (75%): at least one of fast 5–8 reaches p50 ≤55 µs; the prepared reader for the exact Step 1 level 12 archive reduces p50 by at least 15% versus the same-run Step 1 reader. Step 1 had 70.878 µs p50 at level 12 and raw NBD was 17.242 µs in Step 0.
- P3 (90%): none of the six ACEAPEX points fits 228,564,864 B; Step 1 level 12 was 345,961,227 B. Score latency and size jointly using unrounded values.

Use 64 KiB independent blocks, from the pinned ACEAPEX dev 862714f, for public fast levels 5–8 and main levels 11–12. Reuse the identical level 12 archive for the old and prepared readers. Open and validate archive tables once, keep per-worker scratch, and verify every decoded block. No decoded-block cache. Use standard seekable frames with checksums and record full archive sizes.

Same five Step 0 rounds, 1,000 cold 4 KiB reads each, pinned single-threaded nbdkit and the same socket, client, and page-cache conditions as Step 1. Alternate order. A/A p50 ≤5%, p99 ≤10%, sequential ≤5%. Check exact image and trace SHA-256, full exported SHA-256, PRAGMA integrity_check through NBD and crossing/last-block reads. Check that the upgraded readers reject a checksum mismatch. Keep OVH-BENCH lock for timed observations. Use Step 1 load admission and retain rejected records. Report instrumented timings separately from the uninstrumented comparison. Record one-time open/table/scratch initialization and measure per-read lookup, allocation, decode, checksum and copy. Compute client minus server on matched requests, which includes socket, client, nbdkit and measured observer overhead.
