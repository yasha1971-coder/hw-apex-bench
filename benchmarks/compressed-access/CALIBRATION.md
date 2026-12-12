# BENCH-AUTO-2 — pre-run calibration

The pilot uses deterministic synthetic input on the three GitHub-hosted runners. Results are host-specific. Keep the corpus, compressor settings and archive fixed within a thread sweep.

| Axis | Forecast before measurements | Probability |
|---|---|---:|
| 1 – region reads | The fastest and slowest persistent 4 KiB readers differ by at least 15% in p50 on at least one runner. | 0.85 |
| 2 – one archive | At least one codec's four-worker throughput is at least 15% above its one-worker throughput on a Linux runner. | 0.75 |
| 4 – exact search | The fastest and slowest exact-search paths differ by at least 15% on at least one runner. | 0.90 |

Each timing series uses five batches and a minimum warm-up of 250 ms. Run independent interleaved A/A batches for a representative path on each axis, allowing three attempts at a relative median gap of at most 5%. A difference passes the pilot screen only when it is at least 15% and larger than the A/A gap. Keep an axis on a runner only when its own screen passes. A byte mismatch, a search-coordinate mismatch or a failed A/A blocks publication for the run. A screen miss is recorded and the corresponding timing rows are omitted.

Region readers share offsets, including boundary and final reads, and return exact bytes. Parallel decompression produces the exact same original bytes at each worker count. Search uses an exact 23-mer on both strands with positive and absent controls and verifies normalized hit coordinates. Regional timing is for warm inputs. Parallel decompression and search are local end-to-end process timings with warm input files. The search timing includes command startup and reference preparation where required.

Rank within each runner and worker count. Pareto objectives are archive bytes and p50/p99 for region reads, archive bytes and throughput for parallel decoding, and footprint and elapsed time for search. The panvram footprint includes its reference. Report each forecast against the first accepted run.
