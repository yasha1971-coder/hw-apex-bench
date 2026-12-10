# Reproduce HW-KANZI8-1

Use Linux x86-64, GCC 11.4, CMake, make, NASM, the fixed Silesia tar
from [CALIBRATION.md](CALIBRATION.md), and the OVH-BENCH wrapper. The
commands below reuse the pinned dependency trees and NASM from
[HW-FAST9-1](https://github.com/yasha1971-coder/hw-apex-bench/tree/fcee545cbcaa14ca2f28b147e88e05ce14ff8076/evidence/fast9-tb).
The source checkout used for measurement is isolated from all four
upstream repositories.

~~~bash
evidence=/absolute/path/to/hw-apex-bench/evidence/kanzi8
base=/absolute/path/to/fast9-1/tb
source=/absolute/path/to/silesia.ref.tar
work=/absolute/path/to/empty/kanzi8-work
mkdir -p "$work"
git clone --shared "$base" "$work/tb"
git clone --no-checkout https://github.com/yasha1971-coder/aceapex.git "$work/tb/aceapex"
git -C "$work/tb/aceapex" checkout --detach e90ed4e759de3465823060d889f435ae2d39d145
git clone --branch 2.6.0 --depth 1 https://github.com/flanglet/kanzi-cpp.git "$work/tb/kanzi-cpp"
git clone --branch model-v3-r66 --depth 1 https://github.com/yasha1971-coder/xqbpb.git "$work/r66"
bash "$evidence/build.sh" "$work" "$base"
bash "$evidence/suite.sh" "$work" "$source"
~~~

The local TurboBench registry enables ACEAPEX level 22. The ACEAPEX
API retains the FAST9-1 compiler options and adds AX_BWT. The BWT sources
use the product Makefile's -O2 -march=native and libsais uses
-O3 -march=native. The two libsais copies have separate link symbols.
The ACEAPEX codec sources stay at the pinned dev revision. Kanzi 2.6.0
uses its own release, built via the TurboBench CMake rule.

TurboBench runs with one thread, CPU0, -i1,3 and -C3. In pieces mode
-b8m makes the file reader invoke compression and decompression on
25 independent 8 MiB reads and one 2,232,320 B tail. Each read fits the
configured block, so TurboBench's intra-buffer block length prefix is
zero bytes. Use summed compressed bytes and the full input size divided
by the sum of per-piece decode times. Kanzi's internal defaults are
16 MiB for level 8 and 32 MiB for level 9. A complete 8 MiB piece is
one Kanzi block in either level.

Each TurboBench mode compares two complete Kanzi 8 passes for A/A
inside the same locked series, with a recorded boundary between passes.
The duration rule applies at the outer boundaries. The runner
uses their median decode time for Kanzi 8, then measures the four
other requested points. run.sh retains both rejected A/A runs and
trials that missed the host load gate. C3 checks the whole decoded
buffer after each piece, and summarize.py uses the raw TBB times.

r66 uses the unmodified executable built with one g++ invocation.
Its separate check runs r66 and Kanzi 2.6.0 CLI on the same pieces with
input and output in tmpfs. Each timed pass includes CLI startup and
tmpfs traffic. Before each pass the first chunk warms the codec for
at least 250 ms. D comes from the median of three passes per row after
CLI A/A. The report uses CLI baselines for these ratios.
Kanzi uses explicit --level and --jobs forms, and the runner verifies
TPAQ for level 8 and TPAQX for level 9 in every resulting archive.
An optional third argument to suite.sh is a prior CLI receipt. With
this argument the runner retakes the Kanzi controls and reuses only
the independently verified r66 row.
