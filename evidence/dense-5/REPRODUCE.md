# Reproduce HW-DENSE-5

The independent implementation uses the published Heavy wire description
at misa77 `8abad1d7ef6ba3a2ebac0277654f512f3334e017`. Its two 256-entry
codebooks are tuples extracted from `src/codebook.h`. Their attribution
and MIT terms are in [LICENSE.misa77](LICENSE.misa77). The numeric wire
limits are 32 bytes for Small mode and the literal suffix, a 9-byte block
header, and a minimum match distance of 33. The reference library is a
separate comparison point linked through its public API.
[Published format](https://github.com/welcome-to-the-sunny-side/misa77/blob/8abad1d7ef6ba3a2ebac0277654f512f3334e017/docs/format.md) ·
[Pinned tuple source](https://github.com/welcome-to-the-sunny-side/misa77/blob/8abad1d7ef6ba3a2ebac0277654f512f3334e017/src/codebook.h)

From a fresh work directory on x86-64 with AVX2, set `repo` to the
benchmark checkout. The synthetic fixtures exercise both books,
cross-block repeats, tails, maximum distance and invalid input.

```bash
set -euo pipefail
repo=/absolute/path/to/hw-apex-bench
evidence="$repo/evidence/dense-5"
python3 "$evidence/make-tables.py" "$evidence/codebooks.csv" heavy-tables.inc
g++ -std=c++20 -O3 -march=haswell -DNDEBUG -I. "$evidence/edges.cpp" -o edges
g++ -std=c++20 -O1 -g -march=haswell -fsanitize=address,undefined -fno-omit-frame-pointer \
    -no-pie -I. "$evidence/edges.cpp" -o edges-asan
./edges
./edges-asan
```

Verify the complete corpus and the output guard bytes in a separate,
untimed process using the same generated tables.

```bash
g++ -std=c++20 -O3 -march=haswell -DNDEBUG -I. "$evidence/verify.cpp" -o verify
bash "$HOME/yasha-context/tools/bench-lock" --who HW-DENSE-5-verify -- \
    taskset -c 2 ./verify "$HOME/hw-crown3a-3-final-retry-20261129-01/silesia.ref.tar" \
    "$HOME/hw-fast2-step1-20261208/archives/silesia-misa6" >verify.tsv
```

The ace-core judge uses the frozen FAST-2 paths and reference library
selected by `prepare.sh`. Copy the sources into an empty directory on
the judge or run from a checkout with those dependencies available.

```bash
cp "$repo/evidence/dense-1/bench.cpp" "$repo/evidence/dense-1/dense.h" .
cp "$repo/evidence/dense-2/make-bench.py" bench-adapter2.py
cp "$repo/evidence/dense-4/run.py" arbiter.py
cp "$evidence/"{codebooks.csv,make-tables.py,heavy.h,make-bench.py,run.py,prepare.sh} .
bash prepare.sh .
python3 run.py arbiter.py .
bash "$HOME/yasha-context/tools/bench-lock" --who HW-DENSE-5-wire-census -- \
    python3 "$evidence/census.py" codebooks.csv "$HOME/hw-fast2-step1-20261208/archives/silesia-misa6" >census.json
```

Both decoders see the same SHA-256 input and output bytes. Comparisons use
five alternating pairs, CPU2, identical huge-page backing, OVH-BENCH,
minimum 250 ms warm-up and minimum 1 s timed. Each accepted measurement
performs a full byte comparison. Decode-only PMU counts divide by exact
timed iterations times 211,947,520 output bytes. [Protocol](CALIBRATION.md)
