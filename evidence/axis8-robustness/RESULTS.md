**Outcome:** the intact-input and known checksum-error controls passed. The malformed-input screen remains unevaluated.

# Axis 8 · integrity controls

| Configuration | Pass 1 exact | Pass 2 exact | Stored bytes, either pass |
|---|---:|---:|---:|
| zstd 1.6.0 level 3 | 1000/1000 | 1000/1000 | 2,243,994 |
| lz4frame 1.11.0 level 1 | 1000/1000 | 1000/1000 | 2,320,746 |
| brotli 1.2.0 level 3 | 1000/1000 | 1000/1000 | 2,270,266 |
| xz 5.8.4 level 1 | 1000/1000 | 1000/1000 | 2,376,224 |
| bsc 3.4.1, m0/e1 | 1000/1000 | 1000/1000 | 8,319,020 |
| zlib 1.4 level 3 | 1000/1000 | 1000/1000 | 2,398,869 |
| misa77 0.9.0 level 3 | 1000/1000 | 1000/1000 | 3,627,750 |
| kanzi 2.6.0 level 1 | 1000/1000 | 1000/1000 | 2,294,743 |
| ACEAPEX fast level 3 | 1000/1000 | 1000/1000 | 2,482,750 |
| ACEAPEX main level 11 | 1000/1000 | 1000/1000 | 2,475,846 |

Each pass used 1,000 independently compressed 16,384-byte chunks. LZBench checks both total decoded length and reconstructed bytes. All ten configurations processed the complete 16,384,000-byte input. Repeating seed 80801 reproduced the input SHA-256 `01fc5729a975c71fc65622430ce29094d036a1c4472bf13428fc803d055edb5b` and the stored sizes in every row.

The x86-64 host was EPYC 4344P, Linux 5.15.0-163-generic, GCC/G++ 11.4, CPU 0 and one thread. Both passes held OVH-BENCH and logged load1 0.45 at their boundaries. The runner had a 1 GiB virtual-memory limit and a 360-second timeout per pass. This is the pinned LZBench control build, with sources and executable identity in [identity.txt](receipts/identity.txt).

The separate positive control used the host's zstd CLI 1.4.8. It accepted the intact checksummed frame and rejected the fixed checksum mismatch through its documented integrity check. [CLI identity](receipts/zstd-cli.txt) · [Rejection log](receipts/checksum-reject.log)

Both [control forecasts](CALIBRATION.md) hit. The three forecasts and the acceptance criterion for the malformed-input screen remain untested. The screen for reproducible third-party decoder crashes and its publication workflow were left out.

The exact LZBench output is in [pass 1](receipts/pass1.csv) and [pass 2](receipts/pass2.csv). Checksum logs have terminal progress whitespace removed. The corpus can be regenerated with [generate.py](generate.py), and the bounded controls run with [controls.sh](controls.sh).
