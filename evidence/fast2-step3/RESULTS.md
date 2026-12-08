# FAST-2 step 3 — compact commands on the existing fast 7 parse

**Outcome.** The compact archive meets the size target at 42.08853%.
Decode speed is 37.27% below stock fast 7 and 47.39% below misa77 3.
The +10% gate and the joint target both miss.

## Same-run throughput and decode work

| Silesia configuration | Stored bytes | Size | Median D (MB/s) | D range (MB/s) | Instructions/byte | Cycles/byte | Instructions/token | Cycles/token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast 7 stock | 88,580,614 | 41.794% | 10,167.24 | 10,078.66–10,202.65 | 1.609 | 0.519 | 46.92 | 15.15 |
| Fast 7 compact | 89,205,586 | 42.089% | 6,378.26 | 6,370.23–6,386.00 | 2.725 | 0.831 | 79.44 | 24.24 |
| misa77 3 | 90,280,397 | 42.596% | 12,123.40 | 12,102.96–12,143.41 | 1.192 | 0.437 | 19.44 | 7.12 |

Misa77 3 retires 58.58% fewer instructions per token and 25.91% fewer
per output byte than fast 7. It spends 15.90% fewer cycles per byte.
The compact prototype preserves the token count and retires 69.31% more
instructions per byte than fast 7. Its cycles per byte rise by 60.05%.
The hardware observations have 100% event coverage.

The first stock A/A failed at 4.4671%, before any comparative observation.
The aligned-buffer retry passed at 0.02755% (10,131.112 vs 10,128.321 MB/s).
Each compressed-input and output VMA was fully backed by 2 MiB pages in the
recorded setups. The retry accepted ten A/A, 15 speed, and three perf
observations. Two A/A, seven speed, and one perf attempt were rejected on
load. The maximum accepted boundary load1 was 0.29. All three outputs were
byte-identical to the original, including the untimed complement-buffer tests.

## Token diagnostics

One token is one literal/match command. Length means are bytes per token,
including zero-length literal runs. Terminal literal suffixes are separate.

| Silesia parse | Tokens | Tokens/KiB | Mean match | Mean literal run | Mean nonempty literal run | Literal suffix bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast 7, also used by compact | 7,269,251 | 35.121 | 21.034 | 8.118 | 12.179 | 35,282 |
| misa77 3 | 13,003,383 | 62.824 | 12.416 | 3.883 | 6.719 | 50 |

The misa77 parser independently rebuilt the input from its forward light
control stream, backward literals and final raw suffix. It counted 1.789×
as many match commands as fast 7. The common misa77 light AVX2 path has a
three-byte control word (command plus two offset bytes), a fixed 32-byte
match copy, and a bounded 16-bit distance field. Literal escapes handle
longer runs. Fast 7 permits offsets within a one-mebibyte block. In its preserved
parse, 43.34% of all commands use a three-byte distance in the compact table
after allowing repeats, and 5.07% use repeat distance. The measured cycles
aggregate representation, copy work, and locality. The source paths at the
pinned revision are `src/format.h` and
`src/decompressor_zoo/light_safe_kernels/x86_64.inc`.
[misa77 0.9.0 format](https://github.com/welcome-to-the-sunny-side/misa77/blob/v0.9.0/src/format.h)
[misa77 0.9.0 x86-64 light kernel](https://github.com/welcome-to-the-sunny-side/misa77/blob/v0.9.0/src/decompressor_zoo/light_safe_kernels/x86_64.inc)

Measured archive arithmetic gives 29,518,128 control bytes in stock fast 7
and 30,143,100 in compact fast 7. This is **4.061 vs 4.147 bytes per token**
including distances and extensions. The one-byte command comes with
16,380,926 distance bytes and 6,492,923 ULEB128 length-extension bytes.
The compact archive is 89,205,586 bytes, exactly the step 0 prediction.
It preserves each literal byte, match length, distance, block boundary,
and suffix. Misa77 3 uses 3.060 control bytes per token, including its
literal extensions.

## Constraints

The one-byte command layout makes a decoder decision depend on the byte
position of the preceding token. Fixed-width control removes that variable
advance from the common path. Copying misa77's three-byte shape directly
onto the fast 7 parse needs a far-distance side stream. Even charging only
one extra byte for each of the 3,150,448 three-byte distances, retaining the
same ULEB128 lengths, and charging zero side-stream metadata gives
90,513,610 bytes (42.706%). That variant misses the size target by 223,967
bytes. The count uses three inline bytes per token, all literal bytes,
and the same fixed overhead.

With the measured full-buffer contract, a 10× throughput gain would require
at least 101.67 GB/s of logical output stores on the same one thread. A 100×
gain would require 1.017 TB/s. Those are required rates, independently of
the coding method. A consumer that needs only 1–10% of the data can instead
decode selected independent blocks. The bottleneck then becomes index
access, compressed-block I/O, and the excess work inside each hit block.
That changes the full-materialization workload used for this comparison.

## Fixture and reproduction

- The speed forecast was committed as `d8269d9`. The source and two stock
  archive SHA-256 values match step 2. The new archive SHA-256 and raw
  token arithmetic are in `token-stats.json`. The next A/A setup was
  registered as `8d71083` after the first A/A failed at 4.4671%. The failed
  attempts and initial build hashes are retained.
- The 68-byte header and index overhead are preserved from step 0. The
  research archive has its own signature, and the retained 12-byte block
  header stores token count, control byte count, and literal tail length.
  A command uses bits 0–2 for literal count, 3–5 for match code, and 6–7
  for distance width (zero repeats the preceding distance in this block).
  Inline limits are 6 literal bytes and a match of 10. A command is followed
  by its little-endian distance-minus-one bytes, then ULEB128 literal and match
  extensions when needed. The original literals and 64-byte pad follow the
  complete control stream. The direct loop reads a packed 64-bit token and
  uses bounded wide copies. The exact path handles long escapes and edges.
- Silesia is 211,947,520 bytes, decoded in RAM on CPU0 of ace-core (EPYC
  4344P), one thread. OVH-BENCH and load1 <0.30 at both boundaries,
  ≥250 ms warmup, ≥1 s timing, five rotated/reversed speed observations and
  a full byte comparison before and after. After the first A/A failure,
  the compressed-input and destination buffers use process-local 2 MiB
  alignment with `MADV_HUGEPAGE`. See `buffer-pages.tsv` for actual huge-page
  bytes. The hardware group is enabled only during the timed decode loop.

```sh
bash prepare.sh "$step0" "$misa_source" "$step1" "$silesia" "$step3"
FAST2_PAGE_LOG="$step3/buffer-pages.tsv" python3 run_compact.py all \
  "$step3/bench" "$silesia" "$step1/archives" "$step3/silesia-compact" "$step3/measurements.jsonl"
```

Use the checked-out evidence directories or set `PYTHONPATH="$step1:$step0"`
when running from scratch copies containing the two prior helper scripts.
