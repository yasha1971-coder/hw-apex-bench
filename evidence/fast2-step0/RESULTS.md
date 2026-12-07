# FAST-2 step 0

ACEAPEX fast `90ebb29ca7f100802cec5ca57e5e2868d6c1aac6` and misa77 0.9.0
`8d437fe4222ea83d3cccfd14067d209139ceb679`. [Preregistration](CALIBRATION.md)
was committed as `c5efd83` before implementation and timing.

**Outcome.** FAST-2 step 0 does not establish a point at ≤42.60% and at or
above same-run misa77 3 decode speed. Interleaving missed the speed gate.
The compact-token calculation meets the size axis at fast 4/7/8, levels that
already meet it with the current parse and format. Fast 3 misses the size
axis and the measured speed axis. Fast 4/7/8 have byte counts in this step.

## A. Independent blocks in one thread

| Silesia configuration | Complete archive (bytes) | Stock D (MB/s) | K=1 D (vs stock) | K=2 D (vs stock) | K=4 D (vs stock) |
| --- | ---: | ---: | ---: | ---: | ---: |
| ACEAPEX fast 1 | 130,490,328 | 12,453.39 | 11,671.17 (−6.28%) | 10,455.18 (−16.05%) | 8,996.83 (−27.76%) |
| ACEAPEX fast 3 | 95,266,170 | 9,188.30 | 8,257.12 (−10.13%) | 7,800.11 (−15.11%) | 7,306.98 (−20.48%) |
| misa77 3 | 90,280,397 | 10,390.87 | | | |

A/A relative median differences were 0.03332% at fast 1 and 0.20216% at
fast 3, under the 2% limit. The 20 A/A and 45 speed observations passed the
byte checks. The maximum accepted boundary load1 was 0.29. Seven A/A and 29
speed attempts were rejected on load. Fast 1 K=4 ranged from 8,269 to 9,751
MB/s across its five admitted repetitions.

**MISS, stop this prototype route.** The best interleaved point lost 15.11%
versus its stock path, against the +10% gate and the +20–60% forecast.
The preregistered ChatGPT range of 0–20% also missed. Both K=2 and K=4 lost
relative to K=1 at either level. Stock fast 3 needs +13.09% to reach the
same-run misa77 3. Fast 1 already clears D and stores 61.57% of the input.

## B. Compact commands on the existing parse

Stored bytes and percent of the original, including headers, indexes, and
padding. The misa77 entries are actual compressed bytes.

| Level | Silesia stock | Silesia compact | DEV-2 stock | DEV-2 compact |
| --- | ---: | ---: | ---: | ---: |
| ACEAPEX fast 3 | 95,266,170 (44.948%) | 94,773,767 (44.716%) | 22,710,494 (54.146%) | 22,735,819 (54.206%) |
| ACEAPEX fast 4 | 86,234,053 (40.687%) | 80,769,358 (38.108%) | 20,856,139 (49.725%) | 19,720,154 (47.017%) |
| ACEAPEX fast 7 | 88,580,614 (41.794%) | 89,205,586 (42.089%) | 21,433,313 (51.101%) | 21,661,020 (51.644%) |
| ACEAPEX fast 8 | 83,113,789 (39.214%) | 81,777,664 (38.584%) | 20,274,006 (48.337%) | 20,167,378 (48.083%) |
| misa77 3 | 90,280,397 (42.596%) | | 21,403,375 (51.030%) | |
| misa77 5 | 80,028,646 (37.759%) | | 18,964,888 (45.216%) | |
| misa77 6 | 68,541,226 (32.339%) | | 17,314,224 (41.280%) | |

Fast 3 saves 492,403 bytes on silesia and still exceeds misa77 3 by
4,493,370 bytes. It adds 25,325 bytes on DEV-2. The optimistic fast 3 bound
with zero length-extension bytes is 88,753,839 bytes on silesia (41.875%)
and 21,539,062 bytes on DEV-2 (51.353%). Even this bound exceeds DEV-2
misa77 3 by 135,687 bytes for the fixed parse, distances and metadata.

Fast 4 gives the smallest compact result on both inputs. It beats misa77 3
by 9,511,039 bytes on silesia and 1,683,221 bytes on DEV-2. It remains
740,712 bytes above misa77 5 on silesia and 755,266 bytes above it on DEV-2.
The preregistered ≤42.60% condition holds for three calculated points. The
fast 3 forecast misses, and no level crosses the silesia threshold as a
result of the compact representation.

## C. Hardware counters

| Silesia configuration | IPC | Instructions/KiB | Cycles with an L2 fill pending | Cycles with a load-queue dispatch stall | Generic backend-stall cycles | Demand DRAM/MMIO fills/KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast 1 stock | 1.92 | 844.37 | 97.48% | 3.05% | 0.96% | 0.911 |
| Fast 1 K=2 | 1.96 | 1,026.03 | 97.50% | 2.71% | 0.64% | 0.904 |
| Fast 3 stock | 2.71 | 1,617.81 | 97.99% | 1.99% | 0.74% | 0.671 |
| Fast 3 K=2 | 3.01 | 2,067.49 | 98.92% | 1.78% | 1.04% | 0.664 |

The CPU can retire instructions while an L2 fill is pending. The dispatch
events quantify particular stall conditions. A disjoint allocation of
decode time to memory wait and dependency chains is undetermined by these
counters. K=2 raised IPC and issued 21.5% and 27.8% more instructions per
KiB on fast 1 and 3, with nearly unchanged demand fills per KiB. This
prototype spends more instructions for the same output and loses wall-clock
throughput even relative to the K=1 control.

All 12 profiles used 100% counter coverage. Twenty profile attempts exceeded
the load threshold and one failed the perf ACK exchange. Raw events and
admission outcomes are in `measurements.jsonl`.

## Method

- One thread on CPU0 of ace-core (EPYC 4344P). Silesia is the 211,947,520-byte
  reference tar. All timed decoders write the complete output in RAM through a
  shared driver. Throughput uses decimal MB/s. The archives and reconstructed
  bytes are identical across stock and K=1/2/4 at each fast level.
- K=2/4 execute one token from each live block in the common loop. Cursors
  cover independent destination ranges. The remaining tokens of each block
  are finished individually. K=1 uses the same factored token routine.
- Each speed observation warms up for at least 250 ms and measures at least
  1 s. The output buffer is touched beforehand and checked byte-for-byte
  before and after the timed loop. Five observations per row are taken in
  rotated order. Each observation uses the OVH-BENCH lock and has load1 below
  0.30 at both boundaries. The raw log retains rejected attempts.
- The size calculation uses the current parse on silesia and all seven DEV-2
  pieces in their locked order. Existing fixed headers, indexes, padding,
  and literal/tail bytes are included. One command per token, ULEB128 escape
  lengths and repeat/1/2/3-byte distances are counted separately in
  `counts.jsonl`. The lower bound removes only the two length extension costs
  for that same parse and layout. Actual misa77 archives include their own
  overhead and were decoded back to the source.
- Each counter group was enabled after warm-up and disabled before the final
  byte check. Counts use user-space events and each group has its own cycles
  counter. The memory events are cycles with an L2 fill pending and the
  number of demand data-cache fills from local/remote DRAM or MMIO. The timed
  workload accesses ordinary memory buffers. Counters can overlap.
  [Linux Zen 4 PMU event definitions](https://raw.githubusercontent.com/torvalds/linux/v6.6/tools/perf/pmu-events/arch/x86/amdzen4/cache.json)
- The first profile attempt failed in the ACK FIFO reader. The profiling
  build strips the perf 5.15 NUL terminator from acknowledgements. The speed
  measurements use the first build. The change is confined to FIFO handling
  outside the timed decode, and both executable hashes are recorded.
  Early observations used a three-second window. After repeated load-average
  rejections, the outstanding observations use the one-second minimum from
  the protocol. The first accepted samples are retained, and the same 0.30
  boundary applies throughout. Rates are normalized by each group's own
  cycles or output bytes.

## Reproduction

`reproduce.sh` accepts `build`, `speed-inputs`, `aa`, `speed`, `perf`, and
`size-inputs` followed by a scratch directory, the two pinned source checkouts,
silesia, the concatenated DEV-2 file, and its `DEV2_LOCK.json` manifest. Run the
phases in that order on the target host. The byte-only phase runs outside the
benchmark lock. Full measurements, workload identities, compressed archive
hashes, and toolchain are stored beside this report.
