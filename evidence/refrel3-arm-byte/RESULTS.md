# refrel3 · Linux ARM64 archive byte audit

`refrel3` is the reference-relative FASTA research codec built from `research/refrel/refrel3v1.cpp` in the ACEAPEX repository, pinned to `d68995137cd26689b266964828a7cd79a1588293`. It stores edits relative to a decoded reference using a shared rANS model and independent 16,384-base block streams. The benchmark uses hg19 chr22 as the reference and encodes hg38 chr22. PANVRAM reads this format for the benchmark's search axis. This is a separate format and CLI from the ACEAPEX fast and interactive releases. [Format and source](https://github.com/yasha1971-coder/aceapex/tree/d68995137cd26689b266964828a7cd79a1588293/research/refrel)

The rerun at one thread reproduced all three digests from axis 9 and restored identical FASTA bytes. All offsets in this report are zero-based.

| Runner | Archive bytes | Archive SHA-256 |
|---|---:|---|
| Ubuntu 24.04 x86-64 and macOS 15 ARM64 | 813,878 | `8e0cd07c5e7616a3d8ecbed6fca2b596678a99b4717b8597621771afdbfb376c` |
| Ubuntu 24.04 ARM64 | 813,877 | `b762c17fd01ffdf6af5b8a778a6822c1f7c2f402b4105266bf1433633c9b2f0e` |

| Section | Offset | x86-64 / macOS | Linux ARM64 |
|---|---:|---|---|
| First different archive byte, rANS payload length | 120 | `0x88` (630,408 B total) | `0x87` (630,407 B total) |
| Header XXH3 | 128–135 | `37369bb29420c66f` | `f7224445ff4f3831` |
| First different byte of the zstd meta frame | 153,484 | `0x08` | `0x07` |
| First different rANS payload byte, block 641 | 186,115 | `0x5b` | `0x1b` |
| Block 981 start and size | 747,644 | 2,898 B, starts `ac f9 01` | 2,897 B, starts `94 37 81` |

Decoded metadata has nine different rANS frequencies and exactly one different block length. All 3,102 start diagonals and every block hash match. The shared model changes bytes in 336 rANS blocks, while block 981 alone accounts for the one-byte size delta. Block 981 covers bases [16,072,704, 16,089,088) in the concatenated sequence.

## Cause

Floating-point contraction in the encoder changes the result of the parse scoring expressions of the form `L * LITB - cost` in `parse_block`. GCC can fuse the multiplication and subtraction into one rounding on ARM64. Build controls transfer the whole archive between the two exact digests in both directions. The decoder and reference input are identical throughout.

| Compiler control | Output bytes | Matches stock |
|---|---:|---|
| GCC ARM64, `-ffp-contract=off` | 813,878 | Ubuntu x86-64 and macOS |
| GCC x86-64, `-ffp-contract=off` | 813,878 | Ubuntu x86-64 and macOS |
| GCC x86-64, `-ffp-contract=fast -mfma` | 813,877 | Ubuntu ARM64 |

Each control restored the original FASTA. The event trace at block 981 itself is identical with and without contraction. The byte saved there results from the changed global rANS frequencies. The preregistered reproduction and payload hypotheses both hit. [Compiler controls and round trips](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48224315284)

The input and reference SHA-256 values are `ce3ee1ca39356238f7aee438a40a88b4f1b9d80b316b263e16fb12402212d10f` and `45892c4a591a7f6728fc42a0d1564abf49f6df8f9c0f355b9fb9c6c2834c1bb6`. The archive collection used `refrel3v1 encode hg19.fa 16384 1 hg38.fa chr22.rr3` and a full decode. [Archive reproduction](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48223414392)
