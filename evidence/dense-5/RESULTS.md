# HW-DENSE-5 on Silesia

On the identical Heavy archive, the independent checked decoder reached **6,307.24 MB/s** versus **10,122.46 MB/s** for misa77 6. All five pairs favored misa77. The median paired ratio was **0.62288×**. The registered outcome is inconclusive (5,000–7,999.99 MB/s), so the experiment ends at the decoder comparison.

| Decoder | Archive bytes | Stored | D median, MB/s | Range, MB/s |
|---|---:|---:|---:|---:|
| misa77 6 public API | 68,541,226 | 32.33877% | 10,122.46 | 9,705.88–10,134.61 |
| Independent Heavy | 68,541,226 | 32.33877% | 6,307.24 | 6,277.76–6,312.63 |

Both rows decoded the same file to the same 211,947,520 bytes. The standalone full-corpus check confirmed byte equality and intact output guard bytes. Both release and ASan/UBSan passed the synthetic fixtures for both codebooks, maximum distance, cross-block repeats, tails and bad inputs. The pinned public wire description and attributed MIT table tuples supplied the format. The independent decoder was written without consulting the misa77 decoder implementation. [Full corpus](verify.tsv) · [Release](edges-release.txt) · [ASan/UBSan](edges-asan.txt) · [Reproduce](REPRODUCE.md)

A/A was 0.41386% before and 0.24291% after, with a 0.5% gate. On the EPYC 4344P (CPU2), the archive and output were in RAM with identical full 2 MiB backing. Five alternating pairs ran under OVH-BENCH, with ≥250 ms warm-up, ≥1 s timed and load1 <0.30 at both boundaries. The public journal preserves the counters, load1 and all 34 CLEAN and 28 LOADED rows. Detailed boundary metadata stays in local evidence. The 9,705.88 MB/s reference observation passed the original gates and remains in the calculation. [Observations](heavy-observations.jsonl) · [Verified summary](summary.json) · [Build hashes](build.sha256) · [Toolchain](toolchain.txt)

## Per decoded byte

| Counter | misa77 6 | Independent Heavy |
|---|---:|---:|
| Cycles | 0.51416 | 0.82449 |
| Instructions | 1.37940 | 2.04581 |
| Branches | 0.11404 | 0.21546 |
| Branch misses | 0.00153 | 0.01077 |
| Load dispatches | 0.37198 | 0.62117 |
| Store dispatches | 0.14185 | 0.27992 |
| L1D demand fills (`r5f43`) | 0.05253 | 0.05200 |
| L2 data-request misses | 0.00627 | 0.00625 |

Each event group had one accepted, decode-only interval per point, with 100% coverage. IPC was 2.68 and 2.48, respectively. For the 13,216,791 commands in the shared archive, the instruction counts amount to 22.12 and 32.81 per command. Our decoder dispatched 1.67× the loads and 1.97× the stores and recorded 7.0× the branch misses. The two measured cache-fill and miss rates were close. These counters identify extra work in our implementation. Dispatches and fills do not give DRAM traffic or allocate the time difference among causes. The independent hot loop still resolves command metadata, selects distance and updates stream positions before executing the next command. The census records 96.79% of commands with an eligible short shape; stream boundaries and history can still select the checked path. [Wire census](census.json) · [Independent hot loop](groupsILb0.asm) · [Zen 4 event definitions](https://raw.githubusercontent.com/torvalds/linux/master/tools/perf/pmu-events/arch/x86/amdzen4/cache.json)

The experiment holds archive, parse and output fixed. The 38% throughput gap therefore exists between implementations even with the wire controlled. How much of the gap from our earlier Dense formats is due to their representation or parse remains open. The registered 8,000 MB/s gate for a new encoder missed by 1,692.76 MB/s. The 5,000 MB/s trigger for the low-speed branch did not fire.

## Forecast against observation

| Registered forecast | Observation | Verdict |
|---|---:|---|
| HW 5,500–8,200 MB/s | 6,307.24 MB/s | HIT |
| HW ≥8,000 MB/s (25%) | 6,307.24 MB/s | Event did not occur |
| HW <5,000 MB/s (15%) | 6,307.24 MB/s | Event did not occur |
| HW 2.0–3.4 instructions/B | 2.04581 instructions/B | HIT |
| Coordinator 7,000–10,500 MB/s, ≥8,000 MB/s at 65% | 6,307.24 MB/s | MISS |

[Preregistration](CALIBRATION.md)
