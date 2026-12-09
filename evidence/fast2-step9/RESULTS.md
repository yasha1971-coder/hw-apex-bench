# FAST-2 step 9 · single vector stores and short pairs

**Joint target MISS.** Both prototypes pass the size and store-dispatch gates. A raises D by 2.90% from cap-only, and B by 9.38%. B remains 1.99% below same-run misa77 3. The A/A spread is 0.2093% (10,869.59 and 10,846.87 MB/s).

| Point | Archive bytes | Stored % | Median D MB/s | Cycles/token · /B | Instructions/token · /B | Stores/token · /B |
|---|---:|---:|---:|---:|---:|---:|
| Fast 8 cap-only, stock | 89,702,188 | 42.32283 | 10,876.87 | 9.2495 · 0.48456 | 40.1575 · 2.10376 | 4.2902 · 0.22475 |
| A · same archive, AVX2 loop | 89,702,188 | 42.32283 | 11,192.06 | 9.0625 · 0.47476 | 32.3358 · 1.69400 | 2.7240 · 0.14270 |
| B · paired parse, AVX2 loop | 88,149,115 | 41.59007 | 11,897.17 | 8.2649 · 0.44692 | 30.0722 · 1.62614 | 2.3144 · 0.12515 |
| misa77 3 | 90,280,397 | 42.59564 | 12,138.18 | 7.1500 · 0.43867 | 19.4354 · 1.19240 | 2.3320 · 0.14307 |

| Point | Load dispatches/token · /B | Demand L1D fills/token · /B | L2 data misses/token · /B | Branch mispredictions/token · /B |
|---|---:|---:|---:|---:|
| Fast 8 cap-only, stock | 5.5364 · 0.29004 | 0.7441 · 0.03898 | 0.015172 · 0.000795 | 0.021136 · 0.001107 |
| A | 4.0541 · 0.21238 | 0.7432 · 0.03894 | 0.015392 · 0.000806 | 0.055090 · 0.002886 |
| B | 3.4579 · 0.18699 | 0.7694 · 0.04161 | 0.015846 · 0.000857 | 0.025206 · 0.001363 |
| misa77 3 | 4.6783 · 0.28703 | 0.4459 · 0.02736 | 0.004019 · 0.000247 | 0.042935 · 0.002634 |

B dispatches fewer stores per byte than misa77 and has 1.52× as many demand L1D fills and 3.47× as many core data requests missing L2. Instructions per byte remain 1.36× higher. The whole-decoder profile does not assign the remaining D gap to one counter.

| Point | Retiring | Bad speculation | Frontend bound | Backend bound |
|---|---:|---:|---:|---:|
| Fast 8 cap-only, stock | 61.39% | 2.77% | 2.46% | 33.35% |
| A | 52.68% | 6.40% | 6.49% | 34.40% |
| B | 53.64% | 3.43% | 3.90% | 39.02% |
| misa77 3 | 42.07% | 5.93% | 11.48% | 40.49% |

## Forecast vs. evidence

A improved D by 2.90% against +3–10% and reached 0.14270 stores/B against 0.16–0.20. B improved D by 9.38% within +6–15%, with 0.12515 stores/B and 41.59007% stored, below the forecast ranges of 0.14–0.17 and 42.3–43.1%. Both rows miss the joint target on D. [Preregistration](CALIBRATION.md)

## Parse and decoder

Both prototypes use a four-token AVX2 loop, with one 16-byte literal store and one 32-byte match store per short pair. The compiled loop contains four such pairs and one shared back edge. The checked v3 path handles long and escaped lengths, invalid distances, and the block suffix. A reads the unchanged cap-only archive. B reuses the step 6 exact-cost parser over capped matches, with a cost for long literal runs and more tokens, and uses the same decoder as A.

| B candidate | Complete archive bytes | Tokens | Short literal/match pairs | Complete quartets by length |
|---|---:|---:|---:|---:|
| Weight 0 | 86,578,298 | 13,016,283 | 12,796,195 | 3,135,500 |
| Weight 2 | 86,590,639 | 13,003,849 | 12,794,286 | 3,135,482 |
| Weight 4 | 88,149,115 | 11,461,000 | 11,282,780 | 2,764,140 |
| Weight 8 | 90,365,308 | 10,243,858 | 10,078,927 | 2,463,543 |

Weight 4 had the lowest estimated work among candidates meeting the exact 90,289,643-byte limit. The estimate counts tokens and penalizes literal lengths above 16, 32, and 62. It is used to select a single B candidate before any timing. The selected archive fits in v3 and both the stock and AVX2 decoders restore the source. [Selection and exact byte counts](selected.json)

## Method and evidence

Silesia is 211,947,520 B, SHA-256 `a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`. ACEAPEX `90ebb29ca7f100802cec5ca57e5e2868d6c1aac6`, misa77 0.9.0 `8d437fe4222ea83d3cccfd14067d209139ceb679`. The cap-only and misa77 archives match the step 8 hashes. The four compared entries were measured on ace-core EPYC 4344P CPU0, one thread, with OVH-BENCH, load1 < 0.30 at both boundaries, ≥250 ms warm-up, ≥1 s decode timing, and equal full 2 MiB page backing. Every accepted timed observation checked byte equality. Boundary fixtures exercised both v3 decoders with 108 positive and four negative tests.

Five A/A pairs and five speed rounds. Three alternating observations per point for each of the three PMU sets with full counter coverage. The journal has 66 accepted observations, 44 load-rejected attempts and four preflight waits. Rates are per decoded byte or per encoded token, adjusted for each observation's iteration count. Combined load/store dispatches count in both categories. Zen 4 slot definitions and dispatch semantics are the same as in step 8. [Raw observations](measurements.jsonl) · [Buffer backing](buffer-pages.tsv) · [Archive hashes](archives.sha256) · [Build hashes](build.sha256) · [Round trips](roundtrip.tsv) · [Edge controls](edge-checks.txt)

Recompute the table with `python3 evidence/fast2-step9/summarize.py evidence/fast2-step9`.
