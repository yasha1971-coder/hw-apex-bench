# BLOSC-814-5 — Blizz levels 1 and 2, requested 256 KiB blocks

Pinned unchanged C-Blosc2 v3.10.0, AMD EPYC 4344P, CPU0 pinned, one thread. All five 16-bit inputs reuse the exact bytes from BLOSC-814-4. Conventional comparators run at clevel 5 throughout, as requested. All sizes include the complete chunk; ratios are uncompressed bytes divided by complete chunk bytes.

[Full CSV](results.csv) · [Raw receipts](raw.jsonl) · [Input identities](inputs.json) · [Measured passport](passport.json) · [Gates](gates.json) · [Independent block inventory](block-inventory.csv) · [Preregistration](CALIBRATION.md)

## Original 4 MiB terrain tile

| Mode | Level | Requested block bytes | Actual block KiB | Stored bytes | Ratio | C MB/s | D MB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| blizz | 1 | 0 | 128 | 2364635 | 1.774 | 3389.5 | 6482.9 |
| blizz:256k | 1 | 262144 | 256 | 2362585 | 1.775 | 3655.2 | 6548.3 |
| blizz | 2 | 0 | 128 | 2358181 | 1.779 | 3286.9 | 6340.6 |
| blizz:256k | 2 | 262144 | 256 | 2361227 | 1.776 | 3582.0 | 6446.8 |
| blizz | 5 | 0 | 128 | 2271312 | 1.847 | 2061.4 | 5426.6 |
| blosclz:256k:shuffle | 5 | 262144 | 256 | 2337853 | 1.794 | 4572.9 | 8414.2 |
| lz4:256k:shuffle | 5 | 262144 | 256 | 2388121 | 1.756 | 4190.1 | 8218.0 |

## Preregistered predictions

All verdicts use exact unrounded rate fractions or integer sizes and block counts.

| Forecast | Coordinator probability | HW probability | Measured | Verdict |
| --- | ---: | ---: | --- | --- |
| Terrain Blizz L1/256 KiB D ≥ 0.9 × LZ4 L5/256 KiB shuffle | 55% | 40% | 0.796829× | MISS |
| Terrain Blizz L1/256 KiB bytes < BloscLZ L5/256 KiB shuffle | 70% | 65% | 2,362,585 / 2,337,853 | MISS |
| Terrain L1 blizz: majority shuffle+ByteDelta of all actual blocks | 75% | 75% | 30/32 | HIT |
| Terrain L1 blizz:256k: majority shuffle+ByteDelta of all actual blocks | 75% | 75% | 16/16 | HIT |
| Terrain L2 blizz: majority shuffle+ByteDelta of all actual blocks | 75% | 75% | 30/32 | HIT |
| Terrain L2 blizz:256k: majority shuffle+ByteDelta of all actual blocks | 75% | 75% | 16/16 | HIT |
| Explicit Blizz 256 KiB actual block on all inputs | - | 95% | 10/10 | HIT |

## Complete comparison

Each cell gives stored bytes / ratio / C MB/s / D MB/s / actual block KiB. Each links to its raw receipt.

| Input | L1 auto | L1 256 KiB | L2 auto | L2 256 KiB | L5 auto | BloscLZ L5/256 KiB shuffle | LZ4 L5/256 KiB shuffle |
| --- | --- | --- | --- | --- | --- | --- | --- |
| seed0-1MiB-u16 | [200,218 / 5.237 / 1227.3 / 5476.8 / 128](raw.jsonl#L18) | [198,223 / 5.290 / 1273.1 / 5516.8 / 256](raw.jsonl#L18) | [199,279 / 5.262 / 1272.5 / 5509.7 / 128](raw.jsonl#L19) | [197,553 / 5.308 / 1291.0 / 5503.1 / 256](raw.jsonl#L19) | [180,040 / 5.824 / 1819.6 / 7250.6 / 128](raw.jsonl#L20) | [536,017 / 1.956 / 15704.5 / 29907.0 / 256](raw.jsonl#L20) | [480,657 / 2.182 / 2317.6 / 15015.0 / 256](raw.jsonl#L20) |
| seed0-16MiB-u16 | [3,197,231 / 5.247 / 1212.4 / 4632.8 / 128](raw.jsonl#L21) | [3,165,241 / 5.300 / 1233.9 / 4656.2 / 256](raw.jsonl#L21) | [3,186,979 / 5.264 / 1213.8 / 4631.1 / 128](raw.jsonl#L22) | [3,158,791 / 5.311 / 1237.2 / 4672.4 / 256](raw.jsonl#L22) | [2,879,067 / 5.827 / 1684.4 / 5814.5 / 128](raw.jsonl#L23) | [8,577,490 / 1.956 / 11695.3 / 22046.4 / 256](raw.jsonl#L23) | [7,690,867 / 2.181 / 2093.7 / 8214.1 / 256](raw.jsonl#L23) |
| terrain-1MiB-u16 | [467,333 / 2.244 / 1756.5 / 8971.4 / 128](raw.jsonl#L24) | [458,005 / 2.289 / 1540.2 / 8902.5 / 256](raw.jsonl#L24) | [448,259 / 2.339 / 1385.7 / 8418.7 / 128](raw.jsonl#L25) | [441,835 / 2.373 / 1281.9 / 8398.5 / 256](raw.jsonl#L25) | [423,216 / 2.478 / 1086.0 / 6734.5 / 128](raw.jsonl#L28) | [543,762 / 1.928 / 11724.9 / 16109.2 / 256](raw.jsonl#L28) | [531,171 / 1.974 / 4364.0 / 11842.3 / 256](raw.jsonl#L28) |
| terrain-16MiB-u16 | [8,958,534 / 1.873 / 2687.0 / 6229.7 / 128](raw.jsonl#L29) | [8,881,429 / 1.889 / 2515.0 / 6073.4 / 256](raw.jsonl#L29) | [8,808,707 / 1.905 / 2207.2 / 5941.3 / 128](raw.jsonl#L30) | [8,761,095 / 1.915 / 2140.8 / 5826.1 / 256](raw.jsonl#L30) | [8,388,583 / 2.000 / 1458.8 / 5000.3 / 128](raw.jsonl#L31) | [9,114,732 / 1.841 / 4161.4 / 8445.8 / 256](raw.jsonl#L31) | [9,169,678 / 1.830 / 3478.3 / 7639.1 / 256](raw.jsonl#L31) |
| terrain-4MiB-i16-old | [2,364,635 / 1.774 / 3389.5 / 6482.9 / 128](raw.jsonl#L32) | [2,362,585 / 1.775 / 3655.2 / 6548.3 / 256](raw.jsonl#L32) | [2,358,181 / 1.779 / 3286.9 / 6340.6 / 128](raw.jsonl#L33) | [2,361,227 / 1.776 / 3582.0 / 6446.8 / 256](raw.jsonl#L33) | [2,271,312 / 1.847 / 2061.4 / 5426.6 / 128](raw.jsonl#L34) | [2,337,853 / 1.794 / 4572.9 / 8414.2 / 256](raw.jsonl#L34) | [2,388,121 / 1.756 / 4190.1 / 8218.0 / 256](raw.jsonl#L34) |

## Blizz internal block inventory

Shuffle-only, shuffle+ByteDelta, bitshuffle and NF12 are exclusive encoded-block classes. Raw, run-special, whole-chunk special and memcpy are counted separately from encoded classes. The sum is the actual header block count. Raw receipts retain `block_tags` in block order; ordinary tags are exact stored bytes and 128/129/130/131 denote memcpy/whole-chunk special/run-special/raw respectively.

| Input | Level | Mode | Actual block KiB | Total | Shuffle only | Shuffle+ByteDelta | Bitshuffle | NF12 | Raw | Run special | Chunk special (type) | Memcpy |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| seed0-1MiB-u16 | 1 | blizz | 128 | 8 | 0 | 8 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| seed0-1MiB-u16 | 1 | blizz:256k | 256 | 4 | 0 | 4 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| seed0-1MiB-u16 | 2 | blizz | 128 | 8 | 0 | 8 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| seed0-1MiB-u16 | 2 | blizz:256k | 256 | 4 | 0 | 4 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| seed0-1MiB-u16 | 5 | blizz | 128 | 8 | 0 | 8 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| seed0-16MiB-u16 | 1 | blizz | 128 | 128 | 0 | 128 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| seed0-16MiB-u16 | 1 | blizz:256k | 256 | 64 | 0 | 64 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| seed0-16MiB-u16 | 2 | blizz | 128 | 128 | 0 | 128 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| seed0-16MiB-u16 | 2 | blizz:256k | 256 | 64 | 0 | 64 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| seed0-16MiB-u16 | 5 | blizz | 128 | 128 | 0 | 128 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-1MiB-u16 | 1 | blizz | 128 | 8 | 0 | 5 | 3 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-1MiB-u16 | 1 | blizz:256k | 256 | 4 | 0 | 3 | 1 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-1MiB-u16 | 2 | blizz | 128 | 8 | 0 | 5 | 3 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-1MiB-u16 | 2 | blizz:256k | 256 | 4 | 0 | 3 | 1 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-1MiB-u16 | 5 | blizz | 128 | 8 | 0 | 5 | 3 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-16MiB-u16 | 1 | blizz | 128 | 128 | 0 | 109 | 19 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-16MiB-u16 | 1 | blizz:256k | 256 | 64 | 0 | 53 | 11 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-16MiB-u16 | 2 | blizz | 128 | 128 | 0 | 109 | 19 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-16MiB-u16 | 2 | blizz:256k | 256 | 64 | 0 | 53 | 11 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-16MiB-u16 | 5 | blizz | 128 | 128 | 0 | 36 | 92 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-4MiB-i16-old | 1 | blizz | 128 | 32 | 0 | 30 | 2 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-4MiB-i16-old | 1 | blizz:256k | 256 | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-4MiB-i16-old | 2 | blizz | 128 | 32 | 0 | 30 | 2 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-4MiB-i16-old | 2 | blizz:256k | 256 | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0 (0) | 0 |
| terrain-4MiB-i16-old | 5 | blizz | 128 | 32 | 0 | 3 | 29 | 0 | 0 | 0 | 0 (0) | 0 |

## Controls

A/A group 1: 14/14 independent duplicate cells, 28 directional comparisons, maximum C 0.6567%, D 0.2773% (limit 3%). Negative control actual blocks 1 and 256 KiB; D ratio 0.8332. 35 unique grid rows, byte-exact and deterministic. Five median rates per direction, at least 250 ms warmup, 20 ms per observation (100 ms for controls).

Attempt totals: CLEAN=30, LOADED=1, WAIT=3. LOADED and WAIT attempts retained; only CLEAN cells supply results.
