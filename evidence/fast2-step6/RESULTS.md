# FAST-2 step 6 — capped matches and optimal fast 8 parse

**Joint target: MISS.** The same cap and merge rules on fast 8 produce 45.70850% and 11,508.38 MB/s. The fastest archive that fits 42.60% is fast 8 cap-only at 42.32283% and 10,824.15 MB/s, 10.59% below misa77 3. The optimum in the new candidate graph reaches 40.68030% and 10,035.88 MB/s.

| Point | Stored bytes | Ratio | Tokens | Median D, MB/s | D vs misa77 3 | D range, MB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast 8 stock | 83,113,789 | 39.21432% | 9,381,469 | 9,542.49 | −21.17% | 9,536.51–9,591.63 |
| Fast 7 cap + merge | 96,861,396 | 45.70065% | 8,592,072 | 11,953.10 | −1.26% | 11,923.43–11,988.43 |
| Fast 8 cap + merge | 96,878,042 | 45.70850% | 9,962,100 | 11,508.38 | −4.94% | 11,487.63–11,553.29 |
| misa77 3 | 90,280,397 | 42.59564% | 13,003,383 | 12,105.86 | — | 12,079.07–12,149.49 |
| Fast 8 cap only | 89,702,188 | 42.32283% | 11,103,457 | 10,824.15 | −10.59% | 10,743.71–10,850.86 |
| Fast 8 byte optimum | 86,220,889 | 40.68030% | 12,932,145 | 10,035.88 | −17.10% | 10,032.75–10,056.14 |
| Fast 8 branch-priced optimum | 86,221,216 | 40.68046% | 12,931,498 | 10,094.47 | −16.62% | 10,060.44–10,113.11 |

The fast 8 cap adds 6,588,399 bytes to stock. The unchanged step 5 merge rule spends a further 7,175,854 bytes of the allowance calculated from stock. This removes 1,141,357 tokens from the capped parse and explains the size overrun. Cap alone leaves 587,455 bytes below the ceiling and the byte optimum leaves 4,068,754 bytes. The branch-priced objective saves 1,426 modeled branch units at a cost of 327 bytes.

| Point | Instructions/token | Instructions/B | Cycles/B | Branch misses/token |
| --- | ---: | ---: | ---: | ---: |
| Fast 8 stock | 44.52 | 1.971 | 0.551 | 0.1303 |
| Fast 7 cap + merge | 41.11 | 1.667 | 0.440 | 0.0436 |
| Fast 8 cap + merge | 40.18 | 1.889 | 0.458 | 0.0230 |
| misa77 3 | 19.44 | 1.192 | 0.437 | 0.0427 |
| Fast 8 cap only | 40.16 | 2.104 | 0.484 | 0.0212 |
| Fast 8 byte optimum | 39.65 | 2.419 | 0.518 | 0.0088 |
| Fast 8 branch-priced optimum | 39.65 | 2.419 | 0.518 | 0.0087 |

The optimal parses sustain about one fifth of the branch misses per token of misa77 3 and issue about twice as many instructions per byte. The decoder's instruction cost per token persists after the parse change.

## Forecast vs. fact

- Step 6 preregistration at `f0ac80b`. Both Yakov's 42.3% ±0.5 pp and the 42.2–43.1% forecast miss the unchanged cap-plus-merge result. Its D is 4.94% below misa77 3, outside the stated ±3% band. The joint result is a MISS.
- Contingent preregistration at `e30ff00`. The forecast of a byte optimum below 42.30% is a HIT. The joint target remains a MISS.

## Arbiter and reproduction

All seven points are in one speed series. Five A/A pairs give medians 9,540.030 and 9,542.595 MB/s, a 0.0269% difference. The accepted observations comprise ten A/A, 35 speed and seven counter observations. The log retains 18 LOADED attempts. Maximum accepted boundary load1 is 0.29. All accepted outputs are byte-equal and each stock v3 archive also passes its XXH3 check. All four PMU events have full coverage. The two objective implementations agree with an exhaustive transition search on 24 small graphs covering short and extended literal runs.

```sh
bash evidence/fast2-step6/prepare.sh "$step0" "$step1" "$step4" "$step5" "$silesia" "$step6"
bash evidence/fast2-step6/prepare_optimal.sh "$silesia" "$step6"
FAST2_PAGE_LOG="$step6/buffer-pages.tsv" python3 evidence/fast2-step5/run_reparse.py all \
  "$step4/bench" "$silesia" "$step6/archives" "$step6/measurements.jsonl" \
  --points stock fast7-both fast8-both misa fast8-cap optimal-bytes optimal-branches
```

Run on ace-core CPU0 with one worker, full RAM output, identical alignment and full 2 MiB page backing for each buffer, OVH-BENCH, at least 250 ms warm-up and one second of measured loops, as in step 5. Silesia SHA-256 is `a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`. The archive and decoder manifests, exactness checks and raw measurements are adjacent. Raw evidence bundle SHA-256 is `d841265665a9e7c2d66da9faf9eefdd7daaf47bd479552ebe6fd0dbc4394d199`.
