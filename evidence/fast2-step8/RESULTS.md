# FAST-2 step 8 · decoder profile on Silesia

misa77 3 decodes at 12,157.17 MB/s and fast 8 cap-only at 10,834.42 MB/s on the same core. Reaching parity would require another 12.21% D from fast 8 cap-only. Its archive is 42.32283% of the input, within the 42.60% ceiling. The misa77 3 archive is 42.59564%.

## Where misa77 does less work

| Metric | Fast 8 cap-only / token | misa77 3 / token | Fast 8 cap-only / B | misa77 3 / B | misa77 change / B |
|---|---:|---:|---:|---:|---:|
| Cycles | 9.2464 | 7.1074 | 0.48440 | 0.43606 | −10.0% |
| Retired instructions | 40.1575 | 19.4354 | 2.10376 | 1.19240 | −43.3% |
| Load dispatches | 5.5386 | 4.6750 | 0.29015 | 0.28682 | −1.1% |
| Store dispatches | 4.2910 | 2.3302 | 0.22480 | 0.14296 | −36.4% |
| Demand L1D fills | 0.74374 | 0.44600 | 0.03896 | 0.02736 | −29.8% |
| Data requests missing L2 | 0.015193 | 0.004001 | 0.00079593 | 0.00024545 | −69.2% |
| Retired branches | 6.1760 | 2.5096 | 0.32355 | 0.15397 | −52.4% |
| Retired branch mispredictions | 0.021268 | 0.042628 | 0.001114 | 0.002615 | +134.7% |

Fast 8 cap-only has 11,103,457 tokens (53.65/KiB) and misa77 3 has 13,003,383 (62.82/KiB). Per-byte normalization uses the same 211,947,520-byte output. Combined load-store dispatches are included in both load and store totals. The PMU counts dispatches and fills. They do not measure bytes over the memory controller or distinct demand lookups. L2 counts are core requests to L2 and exclude L2 prefetch requests. [Zen 4 cache event definitions](https://raw.githubusercontent.com/torvalds/linux/v6.6/tools/perf/pmu-events/arch/x86/amdzen4/cache.json)

| Zen 4 top-down, % of dispatch slots | Fast 8 cap-only | misa77 3 |
|---|---:|---:|
| Retiring | 61.42 | 42.14 |
| Bad speculation | 2.79 | 5.89 |
| Frontend bound | 2.47 | 11.31 |
| Backend bound | 33.28 | 40.59 |

Top-down uses `6 × r76` as available slots, `rc1` for retired ops, and `r7aa − rc1` for dispatched ops that did not retire. Percentages are medians of three grouped samples per decoder. The backend share is higher for misa77, and its backend slots per decoded byte are 1.066 versus 0.967. The larger change is in retired work and stores. Its larger branch-miss count per decoded byte rules out fewer branch mispredictions as the explanation for this pair. [Linux perf Zen 4 pipeline metrics](https://raw.githubusercontent.com/torvalds/linux/v6.6/tools/perf/pmu-events/arch/x86/amdzen4/pipeline.json)

| Hot function | Cycles | Instructions | Load dispatches | Store dispatches | L1D fills | L2 data misses |
|---|---:|---:|---:|---:|---:|---:|
| Fast 8 AVX2 `axf_dec_block` | 100.00% | 99.93% | 99.93% | 99.87% | 99.93% | 99.56% |
| `misa77_light_safe_kernel_avx2` | 97.41% | 97.98% | 96.54% | 97.16% | 96.13% | 97.13% |

Sampling shares are event-weighted, with a separate capture for each event group. In the sampled misa77 loop the normal record uses one control byte and two distance bytes. Commands advance from the front and literals are consumed from the back. The common copy uses one 16-byte vector load/store for literals and one 32-byte vector load/store for the match, with logical pointer advances by the encoded lengths. Four copies of the common path share the loop back edge. Escape and boundary paths protect the fixed-width operations. The sampled fast 8 path uses two 16-byte vector loads and stores for a full 32-byte copy and checks the copy length within each token. The profile measures both whole decoders and cannot isolate how much of the gap each individual difference causes. [Fast 8 core](fast8-cap-hot-core.txt) · [Fast 8 memory](fast8-cap-hot-traffic.txt) · [misa77 core](misa-hot-core.txt) · [misa77 memory](misa-hot-traffic.txt)

## One hypothesis

A parse that packs short literal/match pairs for a single 16-byte literal store and a single 32-byte match store could close the gap, if the format makes those copies safe throughout the common path and isolates the exceptions. Forecast on the same stand: 40% probability of simultaneously reaching at most 0.17 store dispatches/B, at least misa77 3 D, and at most 42.60% archive size. A token census and exact byte count should precede a timed experiment. There is no codec change in this step.

## Arbiter and raw evidence

EPYC 4344P, ace-core, CPU0, one decoder thread, OVH-BENCH lock, load1 below 0.30 at both boundaries, at least 250 ms warm-up and at least 1 s timed per speed or count observation. Both archives and the output buffer use the same full 2 MiB huge-page backing policy. Five alternating speed pairs and five A/A pairs. The latter give 10,825.80 versus 10,803.83 MB/s, 0.2031% difference. Three alternating pairs per grouped counter set at 100% event coverage and four sample captures with zero lost samples. All 42 accepted observations restored the reference byte for byte. The 24 loaded attempts are preserved and excluded.

Reused the binaries and byte-identical step 7 archives. The step 7 bench SHA-256 is `0f48e102aa3651b9acfd5f34185e4c171a36f27ce98ad55e00d365d3854bb304`, the source SHA-256 is `a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`. Each stat observation is divided by its own timed iteration count times the output length or token count, then three observations are summarized by the median. [Archive SHA-256](../fast2-step7/archives.sha256) · [Build SHA-256](../fast2-step7/build.sha256) · [Observations](observations.jsonl) · [Buffer backing](buffer-pages.tsv)
