#!/usr/bin/env bash
# Observe decoder symbols in the very same TurboBench binary as FAST9-1.
set -euo pipefail
export LC_ALL=C OMP_NUM_THREADS=1
[[ $# == 3 ]] || { echo 'Usage: profile.sh TB SILESIA WORK' >&2; exit 2; }
tree=$(realpath -- "$1")
source=$(realpath -- "$2")
work=$(realpath -- "$3")
mkdir -p "$work/profile"
cd "$work/profile"
printf 'aca865d67e7c6df2f473d6e884554e2ec00324792593ba12dac5e0ef40954e56  %s\n' "$tree/turbobench" | sha256sum -c --status
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c --status
head -c 8388608 "$source" >prefix.tar
ln -sfn "$tree/turbobench.ini" turbobench.ini
bash "$HOME/yasha-context/tools/bench-lock" --who HW-FAST9-2-path -- \
    perf record -o perf.data -F 199 -e cycles:u -- \
    taskset -c 0 "$tree/turbobench" prefix.tar -U -C3 -i1,3 -eaceapex,9/misa77,3 >profile-stdout.txt 2>profile-record.txt
awk -F '\t' 'NR==1 {next} {n++; if ($2 != 8388608 || $14 != "") exit 2} END {if(n!=2) exit 2}' prefix.tar.tbb
perf script -i perf.data -F ip,sym >symbols.txt
{
    sha256sum prefix.tar perf.data
    printf 'Matching user-space cycle symbols (8 MiB prefix)\n'
    printf 'ACEAPEX AVX2 A: '; grep -Fc 'axw::dec_wide' symbols.txt || true
    printf 'ACEAPEX generated fallback: '; grep -Fc 'axf_dec_block(' symbols.txt || true
    printf 'misa77 AVX2 light kernel: '; grep -Fc 'misa77_light_safe_kernel_avx2' symbols.txt || true
    printf 'misa77 SSE2 light kernel: '; grep -Fc 'misa77_light_safe_kernel_sse2' symbols.txt || true
    printf 'Total sampled symbols: '; wc -l <symbols.txt
    grep -E 'Captured|lost|throttl' profile-record.txt || true
} >path-samples.txt
cat path-samples.txt
