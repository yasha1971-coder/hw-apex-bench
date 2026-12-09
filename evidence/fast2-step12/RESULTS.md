# FAST-2 step 12 — grouped v3 decoder checks

**Stop: the four-token variant decoded 4.15% slower than A.** The two-token
variant was 10.14% slower. Both prototypes used the original 90,023,179-byte
penalty-4 archive and lost all 15 pairwise comparisons to misa77 3.

| Decoder | Archive B | Stored % | Median D, MB/s | D range, MB/s | D vs A | D vs misa77 3 | Wins vs misa77 3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| misa77 3 | 90,280,397 | 42.59564 | 12,120.18 | 11,987.09–12,168.20 | −0.07% | — | — |
| A | 90,023,179 | 42.47428 | 12,128.32 | 12,080.19–12,161.97 | — | +0.07% | 12/15 |
| Group 2 | 90,023,179 | 42.47428 | 10,898.86 | 10,821.68–10,931.23 | −10.14% | −10.08% | 0/15 |
| Group 4 | 90,023,179 | 42.47428 | 11,625.45 | 11,600.13–11,651.91 | −4.15% | −4.08% | 0/15 |

Pairwise gaps to misa77 3 ranged from −10.62% to −9.23% for group 2 and
from −4.48% to −3.17% for group 4. A's +0.067% median margin lies below
the opening A/A median gap. The stop threshold for group 4 required a gain
of at least +1.5% over A.

## Work removed from A

A already has four direct tokens per back edge and computes archive and
output extent limits in batches. The normal quartet executes 36 eligibility
instructions and six command cursor or loop instructions out of 114 static
instructions, before including fallback work. The non-precise instruction
sampling run had PMU skid and throttling. Its site counts cannot estimate
the fraction of retired instructions by source category. [Baseline](BASELINE.md)

The prototypes keep the same 16-byte literal and 32-byte match copies. They
test the group's length codes and match distances together, using a
conservative match-source limit based on bytes produced before the group.
Groups that fail the check and short block ends use A's individual paths.

| Decoder | Cycles/token | Instructions/token | Branches/token | Branch misses/token |
|---|---:|---:|---:|---:|
| misa77 3 | 7.119 | 19.435 | 2.510 | 0.0430 |
| A | 8.602 | 30.491 | 3.597 | 0.0308 |
| Group 2 | 9.562 | 32.773 | 1.559 | 0.0365 |
| Group 4 | 8.981 | 26.776 | 1.121 | 0.0392 |

The PMU table uses medians of three accepted observations per point, each
with 100% event coverage. All three ACEAPEX variants process 10,777,416 tokens
per Silesia decode. misa77 3 processes 13,003,383. Group 4 retires 68.84% fewer
branches and 12.18% fewer instructions than A, while cycles
per token rise 4.41%. The measured cost is sufficient to rule out this
grouped check at the registered threshold. The counters quantify the change
in retired work and cycles without isolating the microarchitectural cause.

## Forecast against outcome

- Group 4 at ≤25 instructions/token (HW probability 45%): 26.776, MISS.
- Card expects +3% to +6% D vs A, HW central range −2% to +3%:
  −4.15%, outside both ranges.
- Group 4 at ≤42.60% and ≥+3% D vs misa77 3 (card 40%, HW 25%):
  42.47428% and −4.08%, MISS. Group 2 is −10.08% at the same size.

## Controls

| A/A (misa77 3) | Pairs | Medians A / B, MB/s | Median gap | Pairwise gap range |
|---|---:|---:|---:|---:|
| Before | 15 | 12,111.75 / 12,097.43 | 0.1183% | −1.282% to +0.576% |
| After | 15 | 12,109.35 / 12,105.31 | 0.0334% | −0.468% to +0.936% |

EPYC 4344P, ace-core CPU0, one thread. Every accepted observation held
OVH-BENCH, reached load1 below 0.30 at both boundaries, used 2 MiB pages
for the complete archive and output buffers, and performed ≥250 ms warm-up
and ≥1 s timed decode. Each speed round contains all four decoders. Group 4
and misa77 run consecutively in alternating order. A and group 2 share the
same round reference. An interrupted coordinator was resumed from the raw
journal without repeating accepted observations. The journal covers
18:01–19:04 UTC on 2026-12-09, with 132 CLEAN, 81 LOADED and four WAIT records.
[Raw observations](measurements.jsonl) · [Summary calculation](summarize.py)

All four decoders restored the full 211,947,520-byte Silesia input, SHA-256
`a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`.
All 288 valid end-of-block fixtures passed for both group widths, with guard
pages at the end of each buffer and an output prefix canary. The three ACEAPEX
configurations read a single archive with SHA-256
`73c6199681448ff4332880e7a904531a1448776bcc14589eb400732d78895df2`.
[Build manifest](build.sha256) · [Archive manifest](archives.sha256) ·
[Round trips](roundtrip.tsv) · [Edge controls](edge-checks.txt) · [Preregistration](CALIBRATION.md)
