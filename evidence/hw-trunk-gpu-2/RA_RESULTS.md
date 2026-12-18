# Region-access profile · ACEAPEX v2 --ra

CPU-only measurements of level 12 `--ra` with 64 KiB independent blocks at pre-merge source `e39a69600edc22ea075ae68fc1d7adfcd15c40c9` (version header 2.9.3). Upstream [PR #133](https://github.com/yasha1971-coder/aceapex/pull/133) merged into dev on 2026-12-18T10:07:48Z as `9bb3900f7bed45fcc9780db5c75c3cce2ad0c952`. The merge and the measured parent have identical Git tree `f6b421ae54c8f585c77f4962f7e9c10b32b0b596`. These timings and binary hashes belong to the recorded pre-merge build. The default-profile CPU/H100 table retains its original archives and measurements. The RA archive is a separate v2 archive. The new source also changes Zstd frame checksums and CPU XXH3; differences between these snapshots include the source change. GPU cells are marked N/S because this profile has no GPU measurement. Full decode is in ms and region p50 / p99 in µs.

| Corpus | Codec | Stored B | Stored % | CPU full t1 ms | CPU full t16 ms | H100 full VRAM ms | H100 H2D + decode ms | CPU 4 KiB µs | CPU 64 KiB µs | H100 4 KiB µs | H100 64 KiB µs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| chr1.fa | ACEAPEX v2 / 12 --ra (64 KiB) | 59,726,813 | 23.520 | 104.161 | 20.108 | N/S | N/S | 48.867 / 79.565 | 75.763 / 104.782 | N/S | N/S |
| clean.fastq | ACEAPEX v2 / 12 --ra (64 KiB) | 347,063,362 | 25.919 | 859.524 | 136.214 | N/S | N/S | 88.938 / 162.623 | 159.357 / 172.367 | N/S | N/S |

## RA passport and verification

CPU: AMD EPYC 4344P, RAM archives, pinned core(s). All full decoded SHA-256 values match the original corpus. The 1,000 offset-list and decoded-range SHA-256 values match the retained default-profile measurements. CPU A/A and foreign-process boundary gates are identical. Failed A/A and loaded cells retain their raw evidence and have no accepted latency. The archive SHA-256 values are specific to this profile.

| Corpus | RA archive SHA-256 |
| --- | --- |
| chr1.fa | `4e4658861a947a93cd32d25c7ad7acf6435f4ad68b7c5b4057655d0b720e937c` |
| clean.fastq | `5405868bbca1a2617f54c3eac9b891f606922130a9ce49c432fea83bed758f40` |

## Same-source size control

Default level 12 (1 MiB blocks) and --ra level 12 (64 KiB blocks) encoded the identical inputs with one writer at the same source revision. This control isolates the stored-size difference for the selected flags and source. No default-profile timing was recorded at this revision.

| Corpus | Same-source default B | Default SHA-256 | RA B | RA increase % |
| --- | ---: | --- | ---: | ---: |
| chr1.fa | 59,471,307 | `7e644da901750ed09ca9bbc720439a9348a0e2eec778ee63bcb9cf7f780d6c7a` | 59,726,813 | +0.430 |
| clean.fastq | 334,922,226 | `5b743b52d1b433c8373a70259b15d3605040ffb42f10fd9cec584e0b86042aaf` | 347,063,362 | +3.625 |

## Preregistered predictions

- Coordinator point forecast, chr1 4 KiB p50 about 49 µs and size about +0.43%: observed 48.867 µs, +0.526% versus the original v2.9.2 snapshot; the same-source control above isolates the size effect when available.
- HW P80: chr1 p50 <70 µs and original-snapshot stored-byte increase <1%: HIT.
- HW P70: chr1 p99 <120 µs: 79.565 µs, HIT.
- HW P75: FASTQ stored-byte increase >1% versus the original snapshot: +3.626%, HIT.

[Preregistration](CALIBRATION.md) · [cpu-ra-chr1.jsonl](cpu-ra-chr1.jsonl) · [cpu-ra-fastq.jsonl](cpu-ra-fastq.jsonl) · [Same-source size-control passport](default-size-control.json)
