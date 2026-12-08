# FAST-2 step 5 — encoder-side decode-cost rules on fast v3

**Outcome.** The pure match cap and the combined version clear the +5% D gate
but miss the size ceiling and misa77 3 speed. The size-constrained merge gains
2.18% D and misses the gate. No variant meets the joint target. The cap brings
branch misses per token down to the misa77 3 level in the unchanged decoder.

## A. Stock fast 7 instruction breakdown

This profile ran before the encoder prototype. `perf record` sampled
retired user-mode instructions only during stock decode. The AVX2 block
symbol received 15,472 of 15,474 samples, with zero reported lost samples.
The rates below refer to the admitted beginning and ending load1 of 0.00.
The raw disassembly shows the compiler emitted two 16-byte load/store pairs
for a logical 32-byte stock match move in the main loop.

| Part | Samples in `perf annotate` | Share of block samples | Direct-loop instructions per all fast 7 tokens |
| --- | ---: | ---: | ---: |
| Parse command, lengths and offset | 2,624 | 16.96% | 13.295 |
| Safety checks and guarded-run bounds | 1,510 | 9.76% | 3.798, distance check only |
| Literal copy and cursor updates | 2,965 | 19.16% | 7.685 |
| Match copy and cursor updates | 8,312 | 53.72% | 10.462 |
| Token-loop bookkeeping | 59 | 0.38% | 2.849 |
| Unassigned inside block symbol | 2 | 0.01% | |
| **Direct-loop subtotal** | | | **38.089** |
| Guard setup, exact path, block and caller overhead | | | **8.833 combined residual** |

The direct-loop column follows the actual compiled path counts over the
frozen parse. Of 7,269,251 commands, 6,902,982 execute that loop. The stock
minimum path is 39 assembly instructions before guard setup, with additional
copies measured separately from encoded lengths. The residual is relative
to the separate 46.922 instructions/token measurement. Sampling skid can
move a retired-instruction sample to a nearby instruction. This explains why
the sample column is used for attribution and the direct-loop count gives
the numerical instruction subtotal. Token parsing and checks occupy 26.72%
of the sampled addresses. The direct-loop count separately assigns 17.09
instructions/token to parsing and distance checks, before guard setup.

Evidence: `stock-annotate.txt`, `stock-symbols.txt`, `profile-groups.json`,
`direct-counts.json`, and the admission and data SHA-256 reports.

## B. Encoder decisions

V3 stores distance minus 64. There are zero distances below 32, and the
distance-only case aliases the exact stock archive and timing. This also
applies to combinations that only add the distance rule.

This encoder prototype works on the existing stock match decisions. It
can split or drop those matches. It leaves hash-chain search, the original
v3 framing and XXH3, block boundaries, and decoder implementation intact.
The cap keeps the original distance for all pieces and rebalances a short
remainder to preserve the minimum match of eight. The merge drops an 8–16-byte
match between short nonempty literal runs, fitting the combined literal run
in 32 bytes. It prioritizes lower byte cost and skips adjacent removals.
The combined case applies the same removals and then the cap.

The silesia size limit of 42.60% permits 90,289,643 whole bytes. The merge
uses 1,709,025 of the 1,709,029-byte allowance and removes 394,875 tokens.
The cap alone adds 1,717,696 tokens. It exceeds the archive ceiling before
speed is considered. All variants were verified against the original input
with the pinned stock decoder and its XXH3 check.

| Configuration | Bytes | Ratio | Tokens | Median D (MB/s) | D vs stock | D range (MB/s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast 7 stock (also distance floor) | 88,580,614 | 41.79365% | 7,269,251 | 10,135.51 | — | 10,110.42–10,177.48 |
| Cap 32 | 95,152,371 | 44.89431% | 8,986,947 | 11,694.60 | +15.38% | 11,672.25–11,728.59 |
| Merge | 90,289,639 | 42.599997867% | 6,874,376 | 10,356.90 | +2.18% | 10,228.32–10,399.35 |
| Cap 32 + merge | 96,861,396 | 45.70065% | 8,592,072 | 11,981.99 | +18.22% | 11,972.04–11,990.22 |
| misa77 3 | 90,280,397 | 42.59564% | 13,003,383 | 12,126.51 | | 12,079.91–12,165.20 |

Cap 32 exceeds the size budget by 4,862,728 bytes and the combination by
6,571,753 bytes. The combination is 1.19% behind misa77 3 in median D. The
merge uses all but four budget bytes. The A/A medians are 10,156.253 and
10,135.761 MB/s (0.202% difference). Ten A/A, 25 speed and five perf
observations passed. Three A/A, ten speed and three perf attempts were
load-rejected. Maximum accepted load1 was 0.29 and all recorded VMAs had full
2 MiB page backing. Accepted reconstructed bytes matched in every case.

| Configuration | Instructions/token | Instructions/B | Cycles/B | Branch misses/token | Branch misses/KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fast 7 stock | 46.92 | 1.609 | 0.519 | 0.202 | 7.082 |
| Cap 32 | 41.05 | 1.741 | 0.450 | 0.042 | 1.823 |
| Merge | 47.36 | 1.536 | 0.508 | 0.215 | 7.136 |
| Cap 32 + merge | 41.11 | 1.667 | 0.442 | 0.044 | 1.808 |
| misa77 3 | 19.44 | 1.192 | 0.437 | 0.043 | 2.685 |

The cap lowers the stock decoder's branch misses per output byte by 74.26%
while increasing instructions per byte. The combination lowers misses by
74.48%. This locates a decode-speed gain in parse geometry at the cost of more
tokens and stored bytes. The size-constrained merge cuts token count by 5.43%
with about the same branch misses per output byte. These profiles use
100% counter coverage for all five points.

## Reproduction

The preregistration is `822f1e1`. Profile using the step 4 binary with
`annotate_stock.py`, the stock archive, original silesia, and scratch output
directory. Generate the textual profile with stock `perf report` and
`perf annotate --stdio --no-source --percent-type=local-hits --show-nr-samples -s axf_dec_block`.
The address mapping in `profile_groups.py` is for the recorded step 4 ELF.
`stock-perf.sha256` identifies the local binary perf data. `stock_parse.py`
counts the direct-loop paths from the stock archive.

```sh
bash prepare.sh "$step0" "$step1" "$step4" "$silesia" "$step5"
FAST2_PAGE_LOG="$step5/buffer-pages.tsv" PYTHONPATH="$step1:$step0" \
  python3 run_reparse.py all "$step4/bench" "$silesia" "$step5/archives" "$step5/measurements.jsonl"
```

This uses the same EPYC 4344P CPU0, full output, one thread, per-process
2 MiB buffer alignment and verified huge pages as step 4. Every observation
uses OVH-BENCH, requires load1 <0.30 at both boundaries, warms for at least
250 ms, runs at least one second, and compares bytes before and after.
The file hashes, per-archive token counts and raw observations are adjacent.
