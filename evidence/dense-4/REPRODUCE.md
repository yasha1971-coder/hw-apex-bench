# Reproduce HW-DENSE-4

The benchmark uses the frozen Fixed2 archive, the explicit-offset
transcode and the common CPU2 arbiter in [CALIBRATION.md](CALIBRATION.md).
Build the byte preparation tools on x86-64 AVX2. Timing and perf use
ace-core under the shared OVH-BENCH lock. Run the explicit phase first.

```bash
set -euo pipefail
repo=/absolute/path/to/hw-apex-bench
source=/absolute/path/to/silesia.ref.tar
evidence="$repo/evidence/dense-4"
dense1="$repo/evidence/dense-1"
dense3="$repo/evidence/dense-3"
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c
python3 "$dense3/reprice.py" "$dense1/encode.cpp" parse-fixed.inc
g++ -std=c++20 -O3 -march=haswell -DNDEBUG -I. -I"$dense1" "$dense3/encode.cpp" -o dense3
./dense3 reprice "$source" fixed.archive 16 0 >fixed.json
printf '139a3fa5ef2f49a5c1ae1691ec2fbf168a9238ccae1e5f695a89fdf64b6a1ab4  fixed.archive\n' | sha256sum -c

g++ -std=c++20 -O3 -march=haswell -DNDEBUG -I"$dense1" -I"$dense3" "$evidence/transcode.cpp" -o explicit
g++ -std=c++20 -O1 -g -march=haswell -I"$dense1" -I"$dense3" -fsanitize=address,undefined \
    -fno-omit-frame-pointer -no-pie "$evidence/transcode.cpp" -o explicit-asan
./explicit --edges >early-edges-release.txt
./explicit-asan --edges >early-edges-asan.txt
./explicit "$source" fixed.archive explicit.archive >explicit.json
sha256sum fixed.archive explicit.archive >archives.sha256
python3 "$evidence/trace-explicit.py" explicit.archive >explicit-paths.json
```

Each explicit command is a `uint32_t`. A low byte indexes the original
length descriptor, and the high 24 bits carry distance minus 32. Code
255 consumes a descriptor from the separate escape stream. Literal-only
commands ignore the offset field. Frame headers store output, command,
escape and literal lengths, followed by those streams and sixteen literal
padding bytes. The transcode keeps Fixed2 frame boundaries, parse and
literal bytes and resolves its repeats. It is a diagnostic archive.

Use the unchanged reference from [FAST-2 step 9][step9]. The profile point
`fast9` runs the exact step-9 `wide_copy.cpp` decoder A on the paired B
parse, and is labeled separately from the dense codecs. The run uses the
same frozen FAST-2 helpers and misa77 library as HW-DENSE-3.

```bash
tb="$HOME/hw-fast9-tb-20261209"
ax="$HOME/hw-fast2-step0-20261207/aceapex"
a="$HOME/hw-fast2-step9-20261209/evidence/fast2-step9"
test "$(git -C "$ax" rev-parse HEAD)" = 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6
test "$(git -C "$tb/tb/misa77" rev-parse HEAD)" = 8abad1d7ef6ba3a2ebac0277654f512f3334e017
sha256sum -c archives.sha256
python3 "$evidence/make-bench.py" "$dense1/bench.cpp" "$repo/evidence/dense-2/make-bench.py" paired-explicit.cpp explicit
headers=(-I"$dense1" -I"$dense3" -I"$evidence" -I"$a" -I"$ax/src" \
    -I"$tb/frozen/evidence/fast2-step3" -I"$tb/tb/misa77/include")
g++ -std=c++20 -O3 -g -DNDEBUG -march=haswell -static "${headers[@]}" \
    paired-explicit.cpp "$a/wide_copy.cpp" "$tb/tb/build/misa77/libmisa77.a" -pthread -lrt -o bench-explicit
sha256sum bench-explicit >explicit-bench.sha256
python3 "$evidence/run.py" . explicit
bash "$evidence/inspect.sh" bench-explicit explicit_block explicit_checked wide_copy_decode
```

After the first phase, run the published Fixed2 edge cases through the
new decoder. The frozen Fixed2 archive uses the existing wire format.
Every accepted observation checks its decoded bytes against Silesia.

```bash
python3 "$evidence/fixed-edges.py" "$dense3/encode.cpp" fixed-test.cpp
g++ -std=c++20 -O3 -march=haswell -DNDEBUG -I. -I"$dense1" -I"$dense3" -I"$evidence" \
    fixed-test.cpp -o fixed-release
g++ -std=c++20 -O1 -g -march=haswell -I. -I"$dense1" -I"$dense3" -I"$evidence" \
    -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie fixed-test.cpp -o fixed-asan
./fixed-release --edges >fixed-edges-release.txt
./fixed-asan --edges >fixed-edges-asan.txt

python3 "$evidence/make-bench.py" "$dense1/bench.cpp" "$repo/evidence/dense-2/make-bench.py" paired-fixed.cpp fixed
g++ -std=c++20 -O3 -g -DNDEBUG -march=haswell -static "${headers[@]}" \
    paired-fixed.cpp "$a/wide_copy.cpp" "$tb/tb/build/misa77/libmisa77.a" -pthread -lrt -o bench-fixed
sha256sum bench-fixed >fixed-bench.sha256
python3 "$evidence/run.py" . fixed
bash "$evidence/inspect.sh" bench-fixed fixed_hot fixed_block
python3 "$evidence/summarize.py" . >summary.json
```

[step9]: https://github.com/yasha1971-coder/hw-apex-bench/tree/81fda9da400ac124264a0c62ad56fc47d9a692e1/evidence/fast2-step9
