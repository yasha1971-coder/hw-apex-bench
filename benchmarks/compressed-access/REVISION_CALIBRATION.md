# BENCH-AUTO-2 revision — preregistration

Keep the original public runner matrix and publication gate. The first accepted results are immutable. Release of daily publication requires review of this revision.

| Axis | Forecast before the revision run | Probability |
|---|---|---:|
| 1 · Region | Indexed rapidgzip has higher 4 KiB p50 than zstd-seekable on at least two runners. | 0.85 |
| 2 · Parallel | At worker budget four, the ACEAPEX probe observes four decoding threads with positive CPU time on at least two runners. The CLI end-to-end 4/1 gain stays below 1.5× there, and the four-worker RAM copy rate exceeds four-worker ACEAPEX D. | 0.85 |
| 4 · Search | At 100 separate exact queries on chr22, panvram's loaded session plus queries beats at least one decode-and-search pipeline on at least two runners. Raw ripgrep has the lowest query time there. | 0.70 |

For indexed gzip, use a persistent rapidgzip handle and a checked, materialized index. Count index bytes. Replay the same 256 offsets and 4 KiB reads as the existing paths, and verify the complete input on the indexed decoder. Report Python API overhead for this path. Keep A/A ≤5% and five batches.

On the existing parallel input, retain one archive per tool and the exact same bytes at each of 1/2/4 workers. For ACEAPEX, check the v3 block index and independently sample simultaneous decoder thread CPU times on each runner during an in-process decode probe. Report an empirical warmed sequential RAM-copy ceiling on separate 128 MiB source and destination buffers at each worker count. Report one-way useful MB/s. The codec may move more bytes per byte of output.

Use all of UCSC hg38 chr22 as the target and UCSC hg19 chr22 as the reference, pinned by SHA-256. Encode identical normalized target sequence in refrel3, zstd and XZ. Measure panvram reference/metadata load separately from requested searches. A panvram query includes its pattern-dependent reference scan. The two streaming baselines use one fresh decode-and-search pipeline per query on their prebuilt archives. Raw ripgrep is the no-decode baseline. Report the prefixes of 1, 10 and 100 separate identical queries. Include positive and absent keys, search both strands, and verify all coordinates against an independent overlapping byte search. Round-trip all compressed target representations. Use paired A/A on streaming search and five runs per row. Keep the existing 15% screen and never publish the revision table if an exactness or A/A gate fails.

Worker-audit amendment after the rejected polls. The x86-64 process-list observer reported an ambiguous count at budget four. Replace it with a separately instrumented build that clocks each actual worker function and the caller for a single invocation, then checks the restored bytes. Require positive CPU time for the requested number of workers. The throughput executable, forecasts, and A/A and publication thresholds remain as registered.
