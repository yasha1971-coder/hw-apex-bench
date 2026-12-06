# NBD-1 step 1 — preregistration, 2026-12-06

Decision. Test whether a read-only nbdkit plugin using stock aceapex region decoding qualifies on the Step 0 SQLite workload. Success requires at least one of the two archive block sizes to deliver cold 4 KiB NBD p50 ≤ 55 µs and a complete stored archive ≤ 228,564,864 B, the Step 0 XZ 64 KiB length. Apply both limits to the same row.

Use the same 1,126,711,296 B SQLite image, SHA-256 `1cab652605d1b9538c54b1a2bac05965d7cbc18570ad2c7034adbbc1c7aa8e7c`, and the exact five Step 0 cold traces, SHA-256 `9404093c33a92f8af40b3fb238c9e011dfe69a45b3c6eaced70f55d76b79ab70`. Use ace-core EPYC 4344P, CPU0, Ubuntu nbdkit 1.24.1-2ubuntu4, libnbd 1.10.5-1, fresh servers on a Unix socket and warmed files in the OS page cache. Keep one NBD client and one reader thread. [Step 0](../nbd1-step0/RESULTS.md)

Use aceapex dev `862714fcb6a2b8ad4ff7a9d8c239771c914bc8d7`, unmodified CMake Release build, public level 12 (the balanced entropy profile) and one encoding thread. Encode separate 64 KiB and 1 MiB blocks into native aceapex payloads. The plugin maps each request to the covering payloads and calls `aceapex_decompress_region` for exactly the requested portions. Charge the complete file including its container header, block index and padding used to align payloads. No decoded-block cache is used in the plugin. [nbdkit API v2](https://manpages.ubuntu.com/manpages/jammy/man3/nbdkit-plugin.3.html)

## Forecasts recorded before code

- P1 (45%) predicts that 64 KiB p50 meets 55 µs. Expect 38–105 µs. Step 0 raw p50 was 17.24 µs, leaving 37.76 µs for indexing and decoding. The stock region path unpacks covering token chunks and reconstructs the covering native block.
- P2 (10%) predicts the 64 KiB archive meets 228,564,864 B. Expect 24–35% of raw because the quota is 20.29% and the 64 KiB archive window limits matches relative to the 1 MiB candidate.
- P3 (85%) predicts that 1 MiB misses 55 µs. Expect 150–900 µs. Expect a smaller archive than 64 KiB with probability 80%, given fewer independent dictionaries and headers.
- Probability of both gates passing for either block size is 7%. Report size and latency separately even if the joint gate fails.

## Method and admission

Use the same libnbd cold-read client, 1,000 reads per trace and five medians as Step 0. Check the same bytes from raw for each read. Measure sequential throughput by one logical read with the same stock nbdcopy options. Run A/A on two identical ACEAPEX 64 KiB exports. Use Step 0's 5% p50 and sequential thresholds and 10% p99 threshold, all on medians over five repeats. Require a full-image SHA-256 and `PRAGMA integrity_check` through each live read-only export before timing. Include a byte comparison on reads that cross an archive-block boundary and reach the short final block.

Take the OVH-BENCH lock for timed observations. Apply the agreed CROWN-1 long-observation rule and retain all attempts. Short observations require load1 ≤1.0 at both boundaries. Over five minutes require start load1 <0.3 and no foreign process above 10% CPU in the two boundary top samples. Report the full archive size, random p50/p99, sequential MB/s and gate verdicts. Keep the work local.
