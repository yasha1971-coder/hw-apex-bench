# Numcodecs #879 · x86-64 c-blosc1 and c-blosc2

Both release builds passed the cross-decode and A/A gates. The maximum A/A gap was 1.966% over 34 encode and decode cells, below the registered 3% limit. All four forecasts hit. The rates below are from the first pass, with the second pass reserved for A/A.

| Codec | Data | Ratio, blosc1 → blosc2 | Encode MB/s, blosc1 → blosc2 | Decode MB/s, blosc1 → blosc2 | Default block KiB, blosc1 → blosc2 |
|---|---|---:|---:|---:|---:|
| lz4 | uint16 1 MiB | 2.18 → 2.52 | 2,362 → 1,125 | 15,385 → 6,911 | 256 → 128 |
| lz4 | float32 1 MiB | 1.37 → 1.37 | 7,512 → 5,959 | 18,866 → 15,166 | 512 → 256 |
| lz4 | float64 1 MiB | 1.23 → 1.23 | 7,923 → 6,767 | 19,852 → 17,030 | 1,024 → 512 |
| lz4 | uint16 16 MiB | 2.18 → 2.52 | 1,747 → 971 | 7,841 → 5,884 | 256 → 128 |
| blosclz | uint16 1 MiB | 1.95 → 1.95 | 14,033 → 1,508 | 27,756 → 29,909 | 256 → 128 |
| blosclz | float32 1 MiB | 1.37 → 1.35 | 2,565 → 1,698 | 15,223 → 19,343 | 512 → 256 |
| blosclz | float64 1 MiB | 1.21 → 1.20 | 2,421 → 2,794 | 19,805 → 22,758 | 1,024 → 512 |
| blosclz | uint16 16 MiB | 1.95 → 1.95 | 8,924 → 1,475 | 21,157 → 24,893 | 256 → 128 |
| lz4, blosc2 forced | uint16 1 MiB | 2.18 | 2,294 | 14,679 | 256 |

The forced row is blosc2 alone. Its comparison for P4 is the first row's default blosc1. Ratios use complete chunk bytes. Rates use decimal MB of original input.

| Forecast | First-pass fact | Verdict |
|---|---:|---|
| P1 · lz4 uint16 1 MiB default D ratio < 1 | 0.4492× | HIT |
| P2 · lz4 float32 1 MiB default D ratio ≥ 0.8 | 0.8039× | HIT |
| P3 · all eight default D ratios < 3 | highest 1.2706×, blosclz float32 | HIT |
| P4 · forced 256 KiB lz4 uint16 D ratio ≥ 0.95 | 0.9541× | HIT |

P2 and P4 cleared their thresholds by small margins. The forced lz4 chunk and the default blosc1 chunk both store 256 KiB blocks and have the same compressed size for this input.

## Method and controls

EPYC 4344P, x86-64, Linux 5.15.0-163-generic, GCC/G++ 11.4.0, Python 3.12.12, NumPy 2.3.5, one pinned thread on CPU 0. Numcodecs `444a5429f430a99c7a866581969bcc7a748edd70`. Each backend has its own venv with matching dependency versions. The extension identified c-blosc 1.21.7.dev at `04c06fb7339d3df3600b1862077b8699b30a0e1d` and c-blosc2 3.3.6.dev at `d77f4b9167c72ac97bc3f4c0644bf46f77c8d71f`.

The unchanged seed-0 author script uses arrays, shuffle and level 5 with best of 40. The harness captures each of the 40 intervals and adds at least 250 ms of untimed warm-up per cell. A/A ran blosc1/blosc2 then blosc2/blosc1. All four passes used the shared OVH-BENCH lock and passed the boundary load1 gate, with a maximum reading of 0.62. The max A/A gap was blosc1 blosclz float64 1 MiB encode. [Author's method](https://github.com/zarr-developers/numcodecs/pull/879#issuecomment-6301986335) · [Author script SHA-256](author.sha256)

The save and cross receipts record 17 archives restored byte for byte by their own and opposite backend, including the forced block. All had a memcpy flag of zero and typesize matching the original dtype. The c-blosc1 extension has both SSE2 and AVX2 shuffle and unshuffle symbols. The build initially passed a redundant release flag, which Meson rejected before compilation. It was removed and the meson-python default release build was used for both backends. [Host](receipts/host.txt) · [Revisions](receipts/revisions.txt) · [SIMD symbols](receipts/blosc1-simd.txt) · [Preregistration](CALIBRATION.md)

Reproduction with the pinned source checked out in `$work/numcodecs`, Python 3.12 at `$python` and a quiet measurement window.

```sh
bash evidence/numcodecs-879-x86/build.sh "$work" "$python"
bash evidence/numcodecs-879-x86/run.sh "$work" 0 controls
bash evidence/numcodecs-879-x86/run.sh "$work" 0 measure
python3 evidence/numcodecs-879-x86/analyze.py "$work/logs"
```

The accepted run receipts and their boundary logs are in [receipts](receipts). They can be checked directly with `python3 evidence/numcodecs-879-x86/analyze.py evidence/numcodecs-879-x86/receipts`.
