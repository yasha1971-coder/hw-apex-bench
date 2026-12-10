# Reproduce HW-DENSE-3

Use the input and gates in [CALIBRATION.md](CALIBRATION.md). The example
separates byte-only preparation from timing. Byte counts need an x86-64
system with AVX2 and a C++20 compiler. Timing uses the named ace-core host,
the same frozen misa77 6 library and archive as HW-DENSE-2, and the shared
OVH-BENCH lock through `run.py`.

```bash
set -euo pipefail
repo=/absolute/path/to/hw-apex-bench
source=/absolute/path/to/silesia.ref.tar
base="$repo/evidence/dense-1"
evidence="$repo/evidence/dense-3"
mkdir -p grid
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c
tar xf "$base/receipts.tar.gz" grid/w4-p0.sha256 grid/w16-p0.sha256 grid/w16-p1.sha256
g++ -std=c++20 -O3 -march=haswell -DNDEBUG "$base/encode.cpp" -o dense-1
g++ -std=c++20 -O3 -march=haswell -I"$base" "$evidence/census.cpp" -o census
for pair in 4:0 16:0 16:1; do
    w=${pair%:*}; p=${pair#*:}; key=w${w}-p${p}
    ./dense-1 "$source" "grid/$key.archive" "$w" "$p" >"grid/$key.json"
    sha256sum -c "grid/$key.sha256"
    ./census "$source" "grid/$key.archive" >"grid/$key.census.json"
done
python3 "$evidence/reprice.py" "$base/encode.cpp" parse-fixed.inc
g++ -std=c++20 -O3 -march=haswell -DNDEBUG -I. -I"$base" "$evidence/encode.cpp" -o fixed2
g++ -std=c++20 -O1 -g -march=haswell -I. -I"$base" -fsanitize=address,undefined -fno-omit-frame-pointer \
    -no-pie "$evidence/encode.cpp" -o fixed2-asan
./fixed2 --edges >edges-release.txt
./fixed2-asan --edges >edges-asan.txt
./fixed2 transcode "$source" fixed-old.archive grid/w16-p0.archive >fixed-old.json
./fixed2 reprice "$source" fixed-reprice.archive 16 0 >fixed-reprice.json
sha256sum fixed-old.archive fixed-reprice.archive >fixed.sha256
```

The other six saved dense-1 parses already exceed 32.6% before adding
fixed-stride overhead. `census.cpp` first verifies the original archive's
full byte recovery and checks its command, literal and offset accounting.
Each real fixed2 archive is decoded and compared with the source before
being written. [Format](FORMAT.md)

On ace-core, transfer and hash-check only the byte-qualified candidate
archives. The existing FAST-2 and misa77 fixtures must resolve to the
pinned paths used by `run.py`.

```bash
tb="$HOME/hw-fast9-tb-20261209"
test "$(git -C "$tb/tb/misa77" rev-parse HEAD)" = 8abad1d7ef6ba3a2ebac0277654f512f3334e017
printf '7a02e62201488e8ead9d1b8c933058cf6f6afa0be7ff0829fc210d710e1114d6  %s\n' \
    "$HOME/hw-fast2-step1-20261208/archives/silesia-misa6" | sha256sum -c
python3 "$evidence/make-bench.py" "$base/bench.cpp" "$repo/evidence/dense-2/make-bench.py" paired.cpp
g++ -std=c++20 -O3 -g -DNDEBUG -march=haswell -static -I"$base" -I"$evidence" \
    -I"$tb/frozen/evidence/fast2-step3" -I"$tb/tb/misa77/include" paired.cpp \
    "$tb/tb/build/misa77/libmisa77.a" -pthread -lrt -o bench-fixed
# Pass each archive stem that satisfies the byte gate.
python3 "$evidence/run.py" . fixed-old fixed-reprice
```
