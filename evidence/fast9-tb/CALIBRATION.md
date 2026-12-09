# HW-FAST9-1 — preregistration

Card at yasha-context 4c07803, 2026-12-09. Freeze this forecast before
benchmark harness code or timing.

| Endpoint | Card forecast | HW forecast |
|---|---|---|
| fast 9 produces the 90,023,179 B penalty-4 archive | 42.47%, smaller than misa77 3 | 98% exact byte and hash match |
| TurboBench fast 9 D vs misa77 3 | within ±1.0% | 40% within ±1.0%, central estimate −1% |
| Paired runner fast 9 D vs misa77 3 | median within ±0.3% | 40% within ±0.3%, central estimate 0% |

The product decoder measured 0.9986× the prototype in the producing
session, while the previous prototype median margin against misa77 3 was
+0.06%. The robot uses a newer misa77 gitlink, and the two harnesses can
exercise different memory paths. If fast 9 is below 0.97× misa77 3 in either
harness, examine compiler/link flags, page backing and buffer alignment.

## Method

Use TurboBench 70106b90bc7c6ad4932af3979f04edf6b3ab5075, the head of the
completed powturbo release run 48258271276. Replace the ACEAPEX gitlink
with fast-p4 67135781487416877458ef5bf73f7eb0e5d4205f. Start with the x86_64
release workflow's `make STATIC=1 PHAZ=0` and benchmark options
`-U -i1,3`; that revision's x86_64 FAST invocation has no `-j` or `-V0`.
Use an explicit codec list and one pinned CPU. Record toolchain and any
deviation required by the host. Restore and compare the exact input bytes.

Silesia is 211,947,520 B, SHA-256
`a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`.
fast 9 must exactly reproduce the penalty-4 archive
`73c6199681448ff4332880e7a904531a1448776bcc14589eb400732d78895df2`.
TurboBench points: fast 9 and 8, misa77 3 and 5, zstd 3 and lz4 1.
Record archive bytes, C and D. Apply the long-run load gate if the
TurboBench invocation exceeds five minutes.

The local runner compares product fast 9 and the same pinned misa77 3,
using 15 alternating pairs and 15 A/A pairs before and after the comparison.
Both A/A median-ratio gaps must be at most 0.5%. Same EPYC 4344P core, one
thread, identical 2 MiB page backing, load1 <0.30 at both boundaries,
≥250 ms warm-up and ≥1 s per timed observation. Use OVH-BENCH for all timing
and heavy setup. Keep exact validation separate from timed decode loops.
