# BLOSC-814 — seed-0 controls

The requested C-Blosc 1.21.6 and c-blosc2 `34faca6` builds round-tripped the seed-0 input. On the exact versions from the issue, the historical ratios reproduced at the stated precision. The newer c-blosc2 pin produced different chunk bytes while retaining the same selected blocks.

| Codec | Build | Default actual KiB | Default bytes | Default ratio | 256 KiB bytes | 256 KiB ratio |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| LZ4 | C-Blosc 1.21.6 | 256 | 481483 | 2.18 | 481483 | 2.18 |
| LZ4 | c-blosc2 3.3.5 | 128 | 416519 | 2.52 | 481499 | 2.18 |
| LZ4 | c-blosc2 `34faca6` | 128 | 418279 | 2.51 | 480657 | 2.18 |
| BloscLZ | C-Blosc 1.21.6 | 256 | 537201 | 1.95 | 537201 | 1.95 |
| BloscLZ | c-blosc2 3.3.5 | 128 | 537296 | 1.95 | 537217 | 1.95 |
| BloscLZ | c-blosc2 `34faca6` | 128 | 535282 | 1.96 | 536017 | 1.96 |

The historical results were reproduced by the author’s Python packages, blosc 1.11.4 (C-Blosc 1.21.7.dev) and blosc2 4.14.1 (c-blosc2 3.3.5), and by the native compatibility APIs, C-Blosc 1.21.6 and c-blosc2 3.3.5, on the same EPYC 4344P used for `34faca6`. All six historical chunk hashes agreed across the two routes. The 1 MiB input SHA-256 is `47f9064d6b70d65fff3d924a71a80ffa06f275443620beda741f184955acc403`. Two independent encodes at the same explicit block produced byte-identical chunks on each requested release, and a one-byte input change produced different chunks. [Issue](https://github.com/Blosc/c-blosc2/issues/814) · [Author wrapper control](author-controls.json) · [Same-host C control](author-native-controls.json) · [Pinned builds’ control](controls.json)

The timing builds use the bundled codecs for their respective releases. C-Blosc 1.21.6 uses LZ4 1.9.4 and zstd 1.5.6. c-blosc2 `34faca6` uses LZ4 1.11.1 and zstd 1.6.0. [Source pins](prepare.sh) · [Host and compiler](host.txt)

The original forced-block control also exposed a C-Blosc 1.x API detail. In the splitting path, `compute_blocksize()` still multiplies the forced block argument by typesize and applies the 64 KiB minimum and 256 KiB presplit maximum. The harness divides the target by typesize for LZ4 and BloscLZ in v1. In 90 cells the v1 blocks still differed from the targets, and the table gives the actual header blocks. [C-Blosc 1.21.6 calculation](https://github.com/Blosc/c-blosc/blob/616f4b7343a8479f7e71dd3d7025bd92c9a6bbd0/blosc/blosc.c#L965-L1063) · [Initial control](controls-initial.json)

The pinned-build control reproduced seed-0 round trips and chunk determinism. The historical-control amendment records which printed ratios apply to each version and admits timing on the pinned builds. [Timed grid](RESULTS.md) · [Untimed ratio grid](SIZES.md) · [Exact untimed CSV](sizes.csv) · [Preregistration](CALIBRATION.md)

## LZ4 dependency check

Built the parent `9168d0c` and the LZ4 1.10.0 → 1.11.1 update `a2f6f84` on x86-64 Linux, using the same seed-0 buffer, C API, typesize 2, clevel 5 and byte shuffle. Both builds used their respective bundled LZ4 sources, with zstd and zlib disabled. No times were collected for this check.

| Codec | Actual block | Parent bytes | Update bytes |
| --- | ---: | ---: | ---: |
| LZ4 | 128 KiB (default) | 416519 | 418279 |
| LZ4 | 256 KiB | 481499 | 480657 |
| BloscLZ | 128 KiB (default) | 537296 | 537296 |
| BloscLZ | 256 KiB | 537217 | 537217 |

The LZ4 update reproduced both modern LZ4 sizes and the recorded 256 KiB chunk hash. Both BloscLZ chunks stayed byte-identical across the update. [Dependency update](https://github.com/Blosc/c-blosc2/commit/a2f6f8434181c5e834b6e02904200c56b6adde6b) · [Before/after chunk receipts](lz4-bump-control.json)
