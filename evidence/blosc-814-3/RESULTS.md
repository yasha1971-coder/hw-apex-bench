# BLOSC-814-3 · released C-Blosc2 3.9.1

At clevel 5 with automatic blocks, seed-0 BloscLZ shuffle changed compression by +2.13% and decompression by +3.25% with a 535,282-byte chunk in both versions. That missed the registered 5% forecast. The seed-0 BloscLZ shuffle+bytedelta decompression rate rose 43.72% (4,759 to 6,840 MB/s), with the same 188,283-byte chunk. On terrain, BloscLZ shuffle decompression rose 12.09% at the same chunk size. Across both inputs, all levels and both block settings, 66/72 old/release chunk sizes match. The six differences are all BloscLZ at level 9. Seed-0 shuffle dropped from 536,629 to 432,554 bytes at automatic block size and from 486,813 to 437,793 bytes with 256 KiB blocks. The four terrain differences are 35–61 bytes.

Both Zstd forecasts passed. At clevel 5 with automatic blocks, adding bytedelta to shuffle changed the seed-0 archive by -45.86% and decompression by +17.80%. On terrain the changes were -32.45% and -45.74% respectively.

## Default blocks at clevel 5

Cells show compression MB/s / decompression MB/s / raw-to-stored ratio. The block size column shows the actual C-Blosc2 header values in the old/release libraries. Complete chunk sizes, both requested block settings, all levels and the C-Blosc 1.21.6 shuffle controls are in [results.csv](results.csv).

| Input | Codec | Filter | Actual block, old/release KiB | `34faca6` | v3.9.1 |
|---|---|---|---:|---:|---:|
| seed0 | lz4 | shuffle | 128/128 | 1,108 / 6,863 / 2.507 | 1,112 / 7,118 / 2.507 |
| seed0 | lz4 | shuffle+bytedelta | 128/128 | 1,747 / 4,241 / 2.904 | 1,675 / 4,332 / 2.904 |
| seed0 | blosclz | shuffle | 128/128 | 13,730 / 28,721 / 1.959 | 14,023 / 29,654 / 1.959 |
| seed0 | blosclz | shuffle+bytedelta | 128/128 | 1,449 / 4,759 / 5.569 | 1,522 / 6,840 / 5.569 |
| seed0 | zstd | shuffle | 128/128 | 113 / 2,542 / 4.245 | 112 / 2,556 / 4.245 |
| seed0 | zstd | shuffle+bytedelta | 128/128 | 76 / 3,007 / 7.842 | 73 / 3,011 / 7.842 |
| terrain | lz4 | shuffle | 128/128 | 3,624 / 7,821 / 1.752 | 3,665 / 7,846 / 1.752 |
| terrain | lz4 | shuffle+bytedelta | 128/128 | 1,723 / 4,462 / 1.797 | 1,712 / 4,457 / 1.797 |
| terrain | blosclz | shuffle | 128/128 | 4,275 / 7,442 / 1.794 | 4,246 / 8,342 / 1.794 |
| terrain | blosclz | shuffle+bytedelta | 128/128 | 3,972 / 6,610 / 1.779 | 3,946 / 6,815 / 1.779 |
| terrain | zstd | shuffle | 128/128 | 142 / 3,341 / 1.988 | 142 / 3,323 / 1.988 |
| terrain | zstd | shuffle+bytedelta | 128/128 | 102 / 1,811 / 2.942 | 102 / 1,803 / 2.942 |

## Method and controls

Ace-core, AMD EPYC 4344P, CPU0 pinned, one thread, 2026-12-08 UTC. The targeted grid has 36 input/codec/level/block pairs and 180 published rows. Both libraries used the same pinned LZ4 and Zstd dependencies. Block sizes were automatic or requested 256 KiB. All six C/D A/A controls on the release passed (maximum 1.9204%). Three loaded attempts were excluded. Compression was deterministic and full restoration matched in each lane. Raw boundary and timing logs are retained with the run outside this branch.

Run `bash prepare.sh BLOSC_814_WORK BLOSC_814_2_WORK NEW_WORK`, then `python3 release_followup.py NEW_WORK collect` and `python3 release_followup.py NEW_WORK reduce results.csv`. The reducer checks that every clean pair and A/A receipt appears once. The input and version pins are in [CALIBRATION.md](CALIBRATION.md) and `prepare.sh`.
