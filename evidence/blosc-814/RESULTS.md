# BLOSC-814 — seed-0 known answer and size grid

The requested C-Blosc 1.21.6 and c-blosc2 `34faca6` builds round-tripped the seed-0 input. On the exact versions from the issue, the historical ratios reproduced at the stated precision. The newer c-blosc2 pin produced different chunk bytes while retaining the same selected blocks.

| Codec | Build | Default actual KiB | Default bytes | Default ratio | 256 KiB bytes | 256 KiB ratio |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| LZ4 | C-Blosc 1.21.6 | 256 | 481483 | 2.18 | 481483 | 2.18 |
| LZ4 | c-blosc2 3.3.5 | 128 | 416519 | 2.52 | 481499 | 2.18 |
| LZ4 | c-blosc2 `34faca6` | 128 | 418279 | 2.51 | 480657 | 2.18 |
| BloscLZ | C-Blosc 1.21.6 | 256 | 537201 | 1.95 | 537201 | 1.95 |
| BloscLZ | c-blosc2 3.3.5 | 128 | 537296 | 1.95 | 537217 | 1.95 |
| BloscLZ | c-blosc2 `34faca6` | 128 | 535282 | 1.96 | 536017 | 1.96 |

The historical 3.3.5 results were reproduced both by the exact Python wrappers named in the issue and by the native compatibility API on the same EPYC 4344P used for `34faca6`. All six historical chunk hashes agreed across the two routes. The 1 MiB input SHA-256 is `47f9064d6b70d65fff3d924a71a80ffa06f275443620beda741f184955acc403`. Two independent encodes at the same explicit block produced byte-identical chunks on each requested release, and a one-byte input change produced different chunks. [Issue](https://github.com/Blosc/c-blosc2/issues/814) · [Author wrapper control](author-controls.json) · [Same-host C control](author-native-controls.json) · [Pinned builds’ control](controls.json)

The original forced-block control also exposed a C-Blosc 1.x API detail. In the splitting path, `compute_blocksize()` still multiplies the forced block argument by typesize and applies the 64 KiB minimum and 256 KiB presplit maximum. The harness divides the target by typesize for LZ4 and BloscLZ in v1. In 90 cells the v1 blocks still differed from the targets, and the table gives the actual header blocks. [C-Blosc 1.21.6 calculation](https://github.com/Blosc/c-blosc/blob/616f4b7343a8479f7e71dd3d7025bd92c9a6bbd0/blosc/blosc.c#L965-L1063) · [Initial control](controls-initial.json)

The pinned-build known-answer gate failed before timing. A/A and both speed forecasts remain untested. The separate untimed grid contains all 648 paired cells, including verified round trips, stored bytes and actual block sizes. [Ratio table](SIZES.md) · [Exact CSV](sizes.csv) · [Preregistration](CALIBRATION.md)
