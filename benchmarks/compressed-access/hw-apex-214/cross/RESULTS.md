# HW-APEX-214 follow-up: crossed interactive archives and decoders

**Result: archive frames are the dominant source of the regression; the predicted 2.9.3→2.10.0 boundary is confirmed at 16/64 KiB, 4 KiB no verdict.** The 2.6.5→2.14.0 matrix is valid at all three granularities. All 24 encoder/decoder combinations returned exact full and region bytes. Active pins/showcase unchanged; no merge.

Pre-registration: local commit `20d7e80cc8efba87b97c0101c146eb4464ae18d2` before timing; [CALIBRATION](CALIBRATION.md) first remote add `93fd5af45653595212027ac1a08cc54e338ecc68`. Same AMD EPYC 9V45 model and libzstd 1.5.7 as previous; new VM instance because previous temporary files were unavailable. All comparisons are within this one run, not against previous absolute times. Pinned logical CPU 2, same GCC options, exact fixture and trace hashes as previous. Both historical and new 2.6.5/2.14.0 archive SHA-256 and sizes match earlier run across g=4/16/64 KiB. 2.9.3 and 2.10.0 tag pins verified in calibration. Both use header-v2 level 12, 2.6.5 level 2. 256 identical 4 KiB offsets, one persistent C99 reader, 250 ms warmup, old timing boundaries, store size including embedded index and no sidecar.

## Matrix (archive writer → decoder reader)

p50/p99 in µs; each A/A compares two repeated processes. N/V means no accepted full matrix attempt; raw observations retained but not promoted. All stored bytes are archive bytes with required index.

| pair | g KiB | encoder → decoder | stored B | p50 µs | p99 µs | A/A % | exact |
|---|---:|---|---:|---:|---:|---:|---|
| 2.6.5 / 2.14.0 | 4 | 2.6.5 → 2.6.5 | 12,522,229 | 23.433 | 75.754 | 4.21 | PASS |
| 2.6.5 / 2.14.0 | 4 | 2.14.0 → 2.6.5 | 12,525,433 | 27.306 | 89.002 | 0.11 | PASS |
| 2.6.5 / 2.14.0 | 4 | 2.14.0 → 2.14.0 | 12,525,433 | 26.965 | 81.516 | 4.31 | PASS |
| 2.6.5 / 2.14.0 | 4 | 2.6.5 → 2.14.0 | 12,522,229 | 23.194 | 76.064 | 3.89 | PASS |
| 2.6.5 / 2.14.0 | 16 | 2.6.5 → 2.6.5 | 12,143,451 | 44.822 | 97.060 | 0.27 | PASS |
| 2.6.5 / 2.14.0 | 16 | 2.14.0 → 2.6.5 | 12,146,935 | 51.352 | 103.434 | 0.35 | PASS |
| 2.6.5 / 2.14.0 | 16 | 2.14.0 → 2.14.0 | 12,146,935 | 51.499 | 112.233 | 2.05 | PASS |
| 2.6.5 / 2.14.0 | 16 | 2.6.5 → 2.14.0 | 12,143,451 | 46.747 | 98.382 | 1.12 | PASS |
| 2.6.5 / 2.14.0 | 64 | 2.6.5 → 2.6.5 | 12,019,727 | 83.392 | 119.348 | 0.55 | PASS |
| 2.6.5 / 2.14.0 | 64 | 2.14.0 → 2.6.5 | 12,023,403 | 87.297 | 134.961 | 0.05 | PASS |
| 2.6.5 / 2.14.0 | 64 | 2.14.0 → 2.14.0 | 12,023,403 | 88.136 | 127.465 | 2.23 | PASS |
| 2.6.5 / 2.14.0 | 64 | 2.6.5 → 2.14.0 | 12,019,727 | 83.450 | 123.740 | 0.37 | PASS |
| 2.9.3 / 2.10.0 | 4 | 2.9.3 → 2.9.3 | 12,522,229 | N/V | N/V | 5.37 last attempt | PASS |
| 2.9.3 / 2.10.0 | 4 | 2.10.0 → 2.9.3 | 12,525,433 | N/V | N/V | 2.94 last attempt | PASS |
| 2.9.3 / 2.10.0 | 4 | 2.10.0 → 2.10.0 | 12,525,433 | N/V | N/V | 7.40 last attempt | PASS |
| 2.9.3 / 2.10.0 | 4 | 2.9.3 → 2.10.0 | 12,522,229 | N/V | N/V | 0.51 last attempt | PASS |
| 2.9.3 / 2.10.0 | 16 | 2.9.3 → 2.9.3 | 12,143,451 | 45.120 | 97.755 | 0.50 | PASS |
| 2.9.3 / 2.10.0 | 16 | 2.10.0 → 2.9.3 | 12,146,935 | 50.956 | 103.665 | 1.32 | PASS |
| 2.9.3 / 2.10.0 | 16 | 2.10.0 → 2.10.0 | 12,146,935 | 51.284 | 103.094 | 3.68 | PASS |
| 2.9.3 / 2.10.0 | 16 | 2.9.3 → 2.10.0 | 12,143,451 | 46.252 | 97.421 | 0.62 | PASS |
| 2.9.3 / 2.10.0 | 64 | 2.9.3 → 2.9.3 | 12,019,727 | 82.903 | 120.409 | 0.11 | PASS |
| 2.9.3 / 2.10.0 | 64 | 2.10.0 → 2.9.3 | 12,023,403 | 86.699 | 129.122 | 0.18 | PASS |
| 2.9.3 / 2.10.0 | 64 | 2.10.0 → 2.10.0 | 12,023,403 | 86.579 | 128.907 | 0.47 | PASS |
| 2.9.3 / 2.10.0 | 64 | 2.9.3 → 2.10.0 | 12,019,727 | 82.748 | 118.242 | 0.39 | PASS |

Exact checks in this follow-up: 24 whole decodes, 70,656 untimed region comparisons, 92,160 timed exact comparisons, plus warmup checks (not counted). Each process verifies 1,280 timed returns; each full matrix attempt has 10,240. No cross-version incompatibility.

## Contrasts (p50 change, noise-aware)

S = slower beyond 3% + max A/A of compared cells; W = within gate; N/V = no verdict. A positive delta is slower.

| pair | g KiB | decoder on old archive | decoder on new archive | archive on old decoder | archive on new decoder | diagonal | attempts |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2.6.5 / 2.14.0 | 4 | -1.02% W | -1.25% W | +16.53% S | +16.26% S | +15.08% S | 2 |
| 2.6.5 / 2.14.0 | 16 | +4.30% S | +0.29% W | +14.57% S | +10.17% S | +14.90% S | 1 |
| 2.6.5 / 2.14.0 | 64 | +0.07% W | +0.96% W | +4.68% S | +5.62% S | +5.69% S | 1 |
| 2.9.3 / 2.10.0 | 4 | N/V | N/V | N/V | N/V | N/V | 3 |
| 2.9.3 / 2.10.0 | 16 | +2.51% W | +0.64% W | +12.93% S | +10.88% S | +13.66% S | 1 |
| 2.9.3 / 2.10.0 | 64 | -0.19% W | -0.14% W | +4.58% S | +4.63% S | +4.43% S | 1 |

A/A exclusions (all attempts retained; no verdict after three):
- v265-v2140-4096, attempt 1: v265/v265 A/A 7.88%
- v293-v2100-4096, attempt 1: v293/v293 A/A 23.69%
- v293-v2100-4096, attempt 2: v293/v293 A/A 7.80%, v293/v2100 A/A 5.06%
- v293-v2100-4096, attempt 3: v293/v293 A/A 5.37%, v2100/v2100 A/A 7.40%

## Mechanistic archive audit (not an additional timed run)

For each g the archives written by 2.6.5 and 2.9.3 are byte-identical; those written by 2.10.0 and 2.14.0 are byte-identical. The compiled C99 decoder objects at 2.9.3 and 2.10.0 are identical SHA256 `09c49e34abfa9ca17ce5b51d3f17302c418a4aa2df473a6514153eb47ff86f60`; standalone probes are identical `f3564fda08cfdf8f33ca10ae16ad25f7e788c21197cba280f8372cb124340a20`. Thus accepted same-decoder archive contrasts at this boundary cannot be a change of compiled decoder code.

The version 2.10.0 source explicitly adds the frame content checksum: [aceapex_main.cpp:55–72](https://github.com/yasha1971-coder/aceapex/blob/9681b80ba45bba50b370f42bfeece233b734c23a/src/aceapex_main.cpp#L55-L72); its [C99 zdec:48–50](https://github.com/yasha1971-coder/aceapex/blob/9681b80ba45bba50b370f42bfeece233b734c23a/c/aceapex_decode.c#L48-L50) calls `ZSTD_decompressDCtx`/`ZSTD_decompress`. The [frame_delta.py](frame_delta.py) audit traverses the actual four stream chunk tables, verifies exactly sized zstd frames using `ZSTD_findFrameCompressedSize`, clears only the checksum flag and removes only 4 trailing checksum bytes per affected frame, correcting the associated length fields in RAM. The **entire normalized new archive equals the old bytes** at all three granularities:

| g KiB | zstd frames with new checksum | bytes added | normalization |
|---|---:|---:|---|
| 4 | 801 | 3,204 | byte-exact old archive |
| 16 | 871 | 3,484 | byte-exact old archive |
| 64 | 919 | 3,676 | byte-exact old archive |

All old frames had checksum flag clear; all new ones have it set. [Per-stream structural receipt](raw/frame_delta.json). No normalized archive was written or timed, and no correctness checksum was disabled in the measured runs. This isolates the archive difference to zstd content checksum flag/trailer plus length bookkeeping, and strongly implicates checksum-bearing frame processing in the measured boundary jump. The experiment does not separately time checksum verification versus downstream memory/layout effects. The 2.6.5→2.14.0 old-archive decoder effect at 16 KiB just exceeds its threshold (+4.30%, noise 1.12%), not repeated on new archive; do not claim absolutely no decoder-path contribution.

## Repeat

Use exact git refs and build commands in [host passport](raw/meta.json); `probe.cpp` from the first report is unchanged. With all four source checkout dirs (`v265`, `v293`, `v2100`, `v2140`) built as in passport, use a fresh output directory and one available isolated CPU:

```sh
flock -x /tmp/hw214-timing.lock taskset -c 2 python3 benchmarks/compressed-access/hw-apex-214/cross/run_matrix.py /tmp/hw214-cross-deps /tmp/hw214-cross-repeat
python3 benchmarks/compressed-access/hw-apex-214/cross/frame_delta.py /tmp/hw214-cross-repeat
```

Raw per-matrix files and every process sample are linked via `raw_file` in [raw/](raw/). No active pin or historical table modifications. NEED: select separately whether to investigate checksum-preserving performance; do not disable verification or switch revisions on this evidence.
