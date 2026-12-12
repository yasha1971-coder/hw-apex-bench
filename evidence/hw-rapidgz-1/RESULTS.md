# HW-RAPIDGZ-1 · hg38 chr1 plain gzip

On a pinned AMD EPYC 4344P core, the 256 KiB setting gave 11.27× lower median 4 KiB read latency than 4 MiB, with a 13.40× larger GZTOOL index. On the same archive in the Linux page cache, default `pread` increased p50 by 1.82% and 1.89% at the two settings. [rapidgzip issue #73](https://github.com/mxmlnkn/rapidgzip/issues/73)

| Reader | Chunk or block setting | Archive B | Index B | Index / archive | Full stored B | Read p50 µs | Read p99 µs | Fresh index import ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rapidgzip 0.16.2, BytesIO | 256 KiB | 74,778,108 | 2,603,191 | 3.4812% | 77,381,299 | 271.370 | 1,075.209 | 13.797 |
| rapidgzip 0.16.2, path with `pread` | 256 KiB | 74,778,108 | 2,603,191 | 3.4812% | 77,381,299 | 276.319 | 1,073.545 | 13.753 |
| rapidgzip 0.16.2, BytesIO | 4 MiB | 74,778,108 | 194,321 | 0.2599% | 74,972,429 | 3,057.991 | 3,537.488 | 1.173 |
| rapidgzip 0.16.2, path with `pread` | 4 MiB | 74,778,108 | 194,321 | 0.2599% | 74,972,429 | 3,115.764 | 3,602.873 | 1.133 |
| BGZF, HTSlib 1.22.1 | 16 KiB | 82,264,992 | 247,976 | 0.3014% | 82,512,968 | 35.737 | 72.065 | — |
| ACEAPEX fast 3 | 16 KiB | 215,841,440 | embedded | — | 215,841,440 | 1.378 | 3.346 | — |
| ACEAPEX interactive 2 | 16 KiB | 60,440,764 | embedded | — | 60,440,764 | 24.536 | 50.104 | — |

The same GNU gzip 1.10 member (`gzip -n -6 -c`) covers all four rapidgzip rows. The GZTOOL seek maps had 738 and 59 entries, including the terminal entry. Median uncompressed gaps were 353,019 B and 4,279,024 B. Both maps had an 8,453,886 B maximum gap over the same 24,589 B compressed span (rounded from bit offsets). The reader's chunk target is in compressed bytes and the observed seek-point gaps vary with the Deflate stream. The default compatibility serialization `INDEXED_GZIP` occupied 24,130,567 and 1,868,873 B. The latency rows use GZTOOL indexes.

All handles stayed open through each timed trace. The rapidgzip path reader ran with its archive in the Linux page cache. BytesIO and the REGION-CHECK comparison readers held their archives in RAM. Rapidgzip uses the Python `seek` and `read` methods. The BGZF and ACEAPEX rows use the REGION-CHECK C/C++ API harness and its pinned archives. Index import timing includes import on a fresh rapidgzip handle from a resident stream. Handle creation and disk access are outside that measurement.

The accepted series ran under OVH-BENCH on CPU 2 at 17:45:39–17:46:18 UTC on 2026-12-11, with load1 0.84/0.99 at the boundaries. Two earlier admissions refused timing (1.52 and 1.23). A/A p50 was 271.370/271.916 µs (0.201%, gate ≤5%). Each row has five rounds of the same 1,000 reads. p50 and p99 are the medians of the round quantiles, with nearest-rank p99. All 40,000 timed reads, including A/A, matched the original bytes. Both imported GZTOOL indexes restored all 253,935,557 bytes to the original SHA-256. The three baseline archives also passed full restoration and the shared offsets during preparation.

| Forecast | Fact | Outcome |
|---|---|---|
| Card 256 KiB p50 0.5–2 ms, independent 0.4–2 ms | 0.271 ms | MISS / MISS |
| Card 4 MiB p50 5–20 ms, independent 4–16 ms | 3.058 ms | MISS / MISS |
| Card 4 MiB index far below 1%, independent below 0.25% | 0.2599% | HIT / MISS |
| `pread` p50 within 10% of BytesIO | +1.82% and +1.89% | HIT |

Raw timings and input provenance are in [timings.json](timings.json), [manifest.json](manifest.json) and [offsets.txt](offsets.txt). The preregistration is [here](CALIBRATION.md). See the [reproduction command](README.md).
