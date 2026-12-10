# HW-KANZI8-1 — Silesia against Kanzi 8 and 9

On the 26-piece judge input, ACEAPEX 21 stored 43,222,824 B, 1.14%
fewer than Kanzi 8. It decoded at 0.889× Kanzi 8 and would need
1.350× its measured throughput to meet the 1.2× gate. ACEAPEX 22
cleared the throughput gate at 19.931× but stored 13.83% more bytes.
Neither ACEAPEX level met both criteria in the judge run.

## TurboBench on 26 independent pieces

| Codec | Archive B | Stored % | D, MB/s | D / Kanzi 8 | D / Kanzi 9 |
|---|---:|---:|---:|---:|---:|
| Kanzi 8 | 43,720,090 | 20.6278 | 4.811 | 1.000 | 1.528 |
| Kanzi 9 | 42,261,245 | 19.9395 | 3.147 | 0.654 | 1.000 |
| ACEAPEX 21 (CM v2) | 43,222,824 | 20.3932 | 4.276 | 0.889 | 1.358 |
| ACEAPEX 22 (BWT) | 49,766,835 | 23.4807 | 95.877 | 19.931 | 30.462 |
| bsc 0e0 | 49,514,684 | 23.3618 | 92.844 | 19.300 | 29.498 |

## TurboBench on the whole tar

| Codec | Archive B | Stored % | D, MB/s | D / Kanzi 8 | D / Kanzi 9 |
|---|---:|---:|---:|---:|---:|
| Kanzi 8 | 43,250,394 | 20.4062 | 4.829 | 1.000 | 1.424 |
| Kanzi 9 | 41,809,261 | 19.7262 | 3.392 | 0.702 | 1.000 |
| ACEAPEX 21 (CM v2) | 43,220,924 | 20.3923 | 4.293 | 0.889 | 1.266 |
| ACEAPEX 22 (BWT) | 49,764,935 | 23.4798 | 95.174 | 19.711 | 28.058 |
| bsc 0e0 | 50,266,774 | 23.7166 | 74.192 | 15.365 | 21.872 |

On the whole tar ACEAPEX 21 also passed the size criterion by 29,470 B
and would need 1.350× its measured D to reach the speed gate. ACEAPEX
22 passed the speed criterion and stored 15.06% more than Kanzi 8.
The whole-file ACEAPEX 21 and 22 archives have the sizes recorded in
the 2.8.0 release draft. [Unrounded values](turbobench.json)

## Method and controls

Silesia reference tar, 211,947,520 B, verified by SHA-256. The judge
run used 25 independent 8 MiB pieces and the final 2,232,320 B piece
with TurboBench `-b8m`. All codecs used the same boundaries. The
whole-file mode used the same executable and original tar. Its
Kanzi and ACEAPEX codecs retain their own internal block policies.
Archive sizes exclude TurboBench framing in both modes.

One thread on CPU0 of the AMD EPYC 4344P on ace-core, under
OVH-BENCH. TurboBench used `-i1,3 -C3`, with a full comparison of
the decoded data. The Kanzi 8 A/A difference was 0.0530% on the
pieces and 0.1581% on the whole input, below the 1% gate. The
whole-file bsc 0e0 produced 50,266,774 B, exactly the TB-LVL-0 size.
Two earlier standalone attempts were excluded for end load1. The
recorded amendment applies the duration rule to an A/A pair inside
one uninterrupted lock, with a logged midpoint. [Preregistration](CALIBRATION.md)

The static TurboBench recipe follows HW-FAST9-1. The local build
enables the product's ACEAPEX BWT profile and registers level 22.
The ACEAPEX and TurboRC copies of libsais retain separate link
symbols. Kanzi 2.6.0 is pinned to its release commit and its codec
sources match the earlier HW-AXIS8-1 vendored tree. [Toolchain](toolchain.txt) ·
[Build changes](turbobench-build.patch) · [Reproduction](REPRODUCE.md)

## Separate CLI check on 26 pieces

| Codec | Archive B | Stored % | D, MB/s | D / Kanzi 8 | D / Kanzi 9 |
|---|---:|---:|---:|---:|---:|
| Kanzi 8 | 43,720,194 | 20.6278 | 4.830 | 1.000 | 1.501 |
| Kanzi 9 | 42,261,349 | 19.9395 | 3.217 | 0.666 | 1.000 |
| xqbpb v3 r66 | 42,082,095 | 19.8550 | 3.692 | 0.764 | 1.147 |

r66 used the unchanged xqbpb source. Time includes CLI startup and
tmpfs I/O for all three rows. The accepted Kanzi 8 CLI A/A gap was
0.2092%. A first CLI run silently used the same Kanzi level for both
arguments and was excluded. The repeat used explicit level and
thread flags and checked the entropy coder in each archive. The
three byte-exact r66 observations from the first locked series were
retained as a separate series. [CLI data](r66.json)

r66 stored 3.75% fewer bytes than Kanzi 8. It reached 0.764×
Kanzi 8 D and 1.147× Kanzi 9 D. Meeting the Kanzi 8 speed gate
requires 1.570× its measured throughput. The size forecast
matched. The 1.2× speed forecast and HW's 1.05–1.19× speed range
missed. The forecast that level 22 would store fewer bytes than
Kanzi 8 missed in both TurboBench modes.

[Raw receipts](receipts.tar.gz), SHA-256
`c4f05714c00f88618b5afc705cda98b1b9620d837499cb5f1ea2005a8a8d7121`.
