# Reproduce BLOSC-814-6

Build the exact C-Blosc2 v3.10.0 library from the pinned source/dependencies in [BLOSC-814-5](https://github.com/yasha1971-coder/hw-apex-bench/tree/5cc478823c30fbbc73dba9e4a4ab8004eab1a6fb/evidence/blosc-814-5), and place the five input files from its original dataset recipe at `inputs/`. Check their SHA-256 values against `inputs.json`. Set `PRIOR` to the validated source/build directory, with source/include and build/blosc subdirectories. Example:

```sh
cc -O3 -std=c11 -Wall -Wextra -Werror -pthread -I"$PRIOR/source/include" bench.c -L"$PRIOR/build/blosc" -Wl,-rpath,"$PRIOR/build/blosc" -lblosc2 -o bench
env -u BLOSC_NTHREADS ./bench make inputs/terrain-4MiB-i16-old.bin 2 blizz1 131072 terrain128.blosc
env -u BLOSC_NTHREADS ./bench read inputs/terrain-4MiB-i16-old.bin 2 blizz1 131072 8x1 0,1,2,3,4,5,6,7 0 A terrain128.blosc
```

For the full matrix on the measured host: `python3 passport.py`, `python3 run.py . --cpus 0,1,2,3,4,5,6,7`, then `python3 reduce.py . results` and `python3 predictions.py . results`. The driver uses that host's shared OVH-BENCH lock wrapper and validates fixed input and build SHA-256 values. On another host, select its physical CPU representatives and equivalent exclusive runner lock and record a new passport. The numeric raw sample archive and manifest are included for audit.
