# ZSTD-LITBUF-5098 — zstd decoder speed vs the literal buffer size (2026-12-03, ace-core)

Question (meta/zstd issue #5098): split literals (6a7ede3df, "Reduce size of dctx by reutilizing dst buffer (#2751)")
are ~550 lines of decoder code for a ~50 % smaller `ZSTD_DCtx`. What does a smaller or larger internal literal buffer
cost in decompression speed, and what would removing the split cost?

Preregistration: yasha-context HW-APEX-BENCH/CALIBRATION.md, row «2026-12-03 | ZSTD-LITBUF-5098» (commit 8f0c083),
written before the run; the run started only through `run_template.sh` with that committed line (`logs/STATUS_*.txt`).

## What was compared
Seven decoder builds (`build.sh`; gcc 11.4.0 `-O2`, lib/common + lib/decompress + `huf_decompress_amd64.S`, sources from
`git archive`, no build tool of the zstd tree run):

| build | source | `ZSTD_DECODER_INTERNAL_BUFFER` | `sizeof(ZSTD_DCtx)`, B |
|---|---|---|---|
| 64 B (control, must be slower) | dev f8ebfae68 | 64 | 30 512 |
| 4 KiB | dev f8ebfae68 | 4096 | 34 544 |
| 16 KiB | dev f8ebfae68 | 16384 | 46 832 |
| 64 KiB (dev default, the baseline) | dev f8ebfae68 | 65536 | 95 984 |
| 64 KiB copy (A/A control) | the same binary, copied | 65536 | 95 984 |
| 128 KiB (= `ZSTD_LBMAX`: literals always fit, no split) | dev f8ebfae68 | 131072 | 161 520 |
| before split | 0a794f5af (parent of 6a7ede3df; 156 decoder commits older than dev) | — | 161 480 |

Inputs: silesia.tar (211 947 520 B, sha256 a667bac8…) and enwik8, one zstd frame each at levels 1, 3, 19
(`zd_compress.c`, dev's library, content size in the header; sizes and sha256 in `logs/frames.txt`).
Modes (`zd_bench.c`): **oneshot** — `ZSTD_decompressDCtx` into a buffer of exactly the content size; **stream** —
`ZSTD_decompressStream`, whole input, a 128 KiB output window reused (copied out); **stable** — `ZSTD_decompressStream`
with `ZSTD_d_stableOutBuffer = 1` into the full output.

Method (`lb_run.sh`, `lb_full.sh`): 18 cells (2 files × 3 levels × 3 modes) × 9 rounds; in each round the 7 builds run
once each in a seeded random order, pinned to CPU 2 (`taskset -c 2`); one run = median of 5 decodes after one warm-up.
Before each cell: the OVH-BENCH lock (taken per cell) and a quiet check (load1 < 0.3 and no process > 10 % CPU in a 3 s
`top` sample; load1 at the start of the cells 0.23–0.27). AMD EPYC 4344P, 16 threads, Ubuntu 22.04, 09:45–10:38 UTC.
`lb_table.py logs/full_all.log` (the six part logs concatenated) → `TABLE.md`: D = median MB/s of the 9 rounds; the %
is the median of the 9 per-round ratios to the 64 KiB build of the same round.

## Controls (written before the run)
- sha256 of the output equal to the input in every run of every build: **PASS** (1134/1134).
- A/A (the copy of the 64 KiB build) within 2 % in all 18 cells: **PASS** (largest −0.3 / +0.4 %).
- 64 B buffer slower than 64 KiB in the stream mode: **PASS**, 6/6 cells (−1.4 … −2.6 %).
- One round alone is noisy (single-round A/A ratios −2.6 … +4.6 % in the stream mode); the medians over 9 rounds are
  what the table reports. The 1-round method check (`logs/method_r1.log`) failed the A/A gate in 2 cells for that reason.

## Result: median over the 6 cells of each mode [smallest, largest cell], decompression speed vs the 64 KiB build

| build | `ZSTD_DCtx`, B | oneshot | stream (128 KiB out) | stable |
|---|---|---|---|---|
| 64 B | 30 512 | −0.1 % [−0.4, +0.5] | −2.0 % [−2.6, −1.4] | −0.1 % [−0.4, +0.4] |
| 4 KiB | 34 544 | −0.1 % [−0.4, +0.3] | −1.4 % [−2.7, −0.8] | −0.1 % [−0.2, −0.0] |
| 16 KiB | 46 832 | +0.1 % [−0.3, +0.2] | −0.3 % [−1.2, −0.1] | +0.0 % [−0.1, +0.2] |
| 64 KiB copy (A/A) | 95 984 | +0.0 % [−0.3, +0.2] | −0.1 % [−0.3, +0.4] | −0.0 % [−0.1, +0.1] |
| 128 KiB (no split) | 161 520 | +0.1 % [−0.1, +0.3] | +0.1 % [−0.2, +0.9] | −0.1 % [−0.3, +0.3] |
| before split (0a794f5af) | 161 480 | −3.7 % [−5.2, −2.9] | −4.1 % [−5.8, −2.0] | −3.6 % [−5.9, −3.3] |

Per-cell MB/s: `TABLE.md`.

Reading:
- A 4 KiB buffer: `ZSTD_DCtx` 34.5 KB (−64 % vs 96.0 KB); no measurable cost when the output goes to the caller's
  buffer (oneshot, stable: within the A/A band); 0.8–2.7 % slower with a 128 KiB streaming output window.
- 16 KiB: 46.8 KB (−51 %); within 1.2 % in every cell.
- Removing the split on today's code (= 128 KiB, every literal block fits): 161.5 KB (+68 %), speed within the A/A band
  except one stream cell (+0.9 %). The split costs no speed on this machine; it is a trade of code against DCtx size.
- The pre-split tree is 2.0–5.9 % slower, but it is 156 decoder commits older: that difference is not attributable to the
  split.

## Limits
One machine (Zen 4 EPYC 4344P), one compiler (gcc 11.4 `-O2`, x86-64 asm enabled), one thread, two inputs, one frame per
input decoded whole. Not measured: ARM, clang, other `-O`, small frames / small messages (where the DCtx size matters
most), outputs smaller than the 128 KiB stream window, many contexts at once (cache pressure of a larger DCtx).

## Files
`zd_bench.c`, `zd_compress.c`, `build.sh`, `lb_run.sh`, `lb_full.sh` (6 parts through `run_template.sh`, the copy in the
aceapex repository), `lb_table.py`, `TABLE.md`; `logs/`: the six part logs, their concatenation `full_all.log`,
the run_template `STATUS` of each part, the method check `method_r1.log`, `bins.txt` (sha256 of the built binaries),
`frames.txt` (sha256 and sizes of the frames).
