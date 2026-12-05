# BLOSC-814 reproduction

Linux x86-64, GCC, CMake, Git, Python 3, NumPy 1.26.4 and `flock`. The build script pins both libraries and the newer library’s bundled LZ4 and zstd versions. Explicit local source checkouts preserve those versions on CMake 3.22, whose URL fetch route rejected the upstream download option.

```sh
mkdir -p "$WORK"
bash evidence/blosc-814/prepare.sh "$WORK"
python3 evidence/blosc-814/run.py controls "$WORK"
python3 evidence/blosc-814/run.py sizes "$WORK"
python3 evidence/blosc-814/run.py report-sizes "$WORK" "$RESULTS"
```

The original historical controls can also be audited with `author_control.py` in an isolated Python environment containing `numpy==1.26.4`, `blosc==1.11.4` and `blosc2==4.14.1`. The control prints chunk sizes, selected blocks and SHA-256 values without starting a timer. The `collect` phase requires its registered known-answer gate. It wraps every timed cell in the OVH-BENCH lock. The author control, the pinned-platform control and step-by-step provenance are in [RESULTS.md](RESULTS.md).
