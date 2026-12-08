# FAST-2 step 4 — short copies on the current fast 7 archive

**Outcome.** Reject the short-copy prototype. It gains no speed at the +5%
gate, with a 6.49% median loss against stock. It retires 44.86 instructions
per token at the 25-instruction target and decodes 21.75% slower than
same-run misa77 3. Both fast 7 paths read the same 88,580,614-byte archive
(41.79365% of silesia).

## Speed and work

| Configuration | Median D (MB/s) | Range (MB/s) | Instructions/byte | Instructions/token | Cycles/token | Branch misses/token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast 7 stock | 10,147.96 | 10,109.86–10,185.30 | 1.6093 | 46.92 | 15.15 | 0.2019 |
| Fast 7 short-copy prototype | 9,489.68 | 9,397.12–9,512.96 | 1.5387 | 44.86 | 16.29 | 0.2898 |
| misa77 3 | 12,127.40 | 12,116.42–12,141.26 | 1.1924 | 19.44 | 7.14 | 0.0427 |

Instructions per token fell by 4.39%. Cycles per token rose by 7.50% and
branch misses per token by 43.56%. In the stock decoder, `axf_cpw` already
performs exactly one 32-byte copy when a match is at most 32 bytes. The
specialization changes control flow and reduces the literal copy width on
the smallest runs. The combined test measures these changes together.

The two A/A medians were 10,121.372 and 10,117.278 MB/s, a 0.04046%
difference against the 2% gate. The accepted set has 10 A/A, 15 speed,
and three perf observations. Six speed and two perf attempts are excluded
for load. Maximum accepted boundary load1 was 0.29. Every admitted sample
passed the byte comparison, and every profiled counter had 100% coverage.
The recorded compressed-input and output VMAs were fully backed by 2 MiB
pages in all three configurations.

## Implementation and controls

- Preregistered in `1d24402`. The stock fast 7 archive, its token count of
  7,269,251, and the misa77 3 archive and parse are the same as in step 3.
  All output is silesia, 211,947,520 bytes. SHA-256 of the source and both
  archives was verified against step 3. The ACEAPEX and misa77 pinned trees
  were read only. The prototype uses ACEAPEX's checked v3 layout and AVX2
  copy helpers, with no misa77 code in the prototype.
- The prototype uses an exact 16-byte move for direct literal lengths
  of at most 16 and one 32-byte move for 17–32. A direct match of at most
  32 bytes uses one 32-byte move regardless of its logical length.
  The fast v3 distance field has a minimum of 64, so its source range ends
  before the destination. Subsequent copies overwrite any bytes past the
  logical match. The existing source-position check is retained.
- A guarded direct run leaves 160 output bytes and 32 literal bytes of
  slack outside the new path. Long direct lengths, escapes, and the end
  of the block use the existing copy behavior. Tokens are read as complete
  32-bit words, and block and cursor bounds are checked. Nine untimed
  stock-encoded fixtures exercise 159/160/161 and 319/320/321 byte outputs
  and 1 MiB−1/exact/+1. Their reconstruction matches the input bit for bit.
- Of all 7,269,251 commands, 6,917,929 (95.17%) are direct, 6,277,852
  (86.36%) are direct short matches, and 6,152,052 (84.63%) meet both the
  short match and literal conditions. This is encoded eligibility before
  the guarded-run and tail checks. See `coverage.json`.
- The stock and research decoders share the step 3 harness. EPYC 4344P at
  CPU0, one thread, full in-RAM output, equal 2 MiB alignment and huge-page
  backing for compressed-input and destination buffers. OVH-BENCH,
  load1 <0.30 at both boundaries, >=250 ms warming, >=1 s of timing,
  five rotated/reversed observations per case, byte checks before and
  after timing, and a stock A/A maximum of 2%. The decode-only PMU group
  counts instructions and cycles. The instruction/token denominator is
  the full frozen token count for each archive times decoded iterations.

## Reproduction

With the existing step 0, step 1 and step 3 scratch directories:

```sh
bash prepare.sh "$step0" "$misa_source" "$step1" "$step3" "$silesia" "$step4"
FAST2_PAGE_LOG="$step4/buffer-pages.tsv" PYTHONPATH="$step1:$step0" \
  python3 "$step4/run_short.py" all "$step4/bench" "$silesia" \
  "$step1/archives" "$step4/measurements.jsonl"
```

The preparation script verifies and reuses the previous generated driver,
then substitutes the benchmark decoder and regenerates the runner for the
unchanged input archives. The raw logs retain load-rejected attempts.
