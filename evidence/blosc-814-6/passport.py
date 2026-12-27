import hashlib, json, os, platform, subprocess
from pathlib import Path
w=Path.cwd()
prior=Path.home()/"hw-blizz-1-20261219"
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def command(*args):
    return subprocess.check_output(args, text=True).strip()
def read_path(p):
    try:
        return Path(p).read_text().strip()
    except OSError:
        return None
def cpu_value(name):
    return {str(i):read_path(f"/sys/devices/system/cpu/cpu{i}/cpufreq/{name}") for i in range(8)}
p={
    "schema":"hw-blizz-3-passport-v1",
    "source_pins":{"tag":"v3.10.0","source":"b04e42ed53e432a4cb0834dbb12cd939b030f3f2","lz4":"aa4647fad575d01a874aaaadcdbe8e6a40e072f5","zstd":"916e8e70b33317d469a41ee837e47317807815c8"},
    "preregistration_commit":"117436d84591a910ece31f73825b2018c36aa20d",
    "license":"BSD-3-Clause",
    "prior_receipt":"5cc478823c30fbbc73dba9e4a4ab8004eab1a6fb",
    "binary_sha256":{"bench":sha("bench"),"libblosc2":sha(prior/"build/blosc/libblosc2.so")},
    "source_sha256":{n:sha(n) for n in ("bench.c","run.py","reduce.py","inputs.json","passport.py")},
    "inputs_sha256":sha("inputs.json"),
    "build":{"compiler":command("cc","--version").splitlines()[0],"bench_command":"cc -O3 -std=c11 -Wall -Wextra -Werror -pthread -I<prior-source>/include bench.c -L<prior-build>/blosc -Wl,-rpath,<prior-build>/blosc -lblosc2 -o bench","compile_commands_sha256":sha(prior/"build/compile_commands.json"),"compile_commands_reference":"BLOSC-814-4 and BLOSC-814-5 same pinned library build; source, dependencies, full compile command manifest in prior evidence"},
    "host":{"cpu":"AMD EPYC 4344P 8-Core Processor","logical_cpus":os.cpu_count(),"kernel":platform.release(),"arch":platform.machine(),"physical_cpu_ids":list(range(8)),"governor":cpu_value("scaling_governor"),"min_freq_khz":cpu_value("scaling_min_freq"),"max_freq_khz":cpu_value("scaling_max_freq"),"hardware_max_freq_khz":cpu_value("cpuinfo_max_freq")},
    "method":{"modes":{"1":"1 reader, nthreads=1, CPU0","8":"1 reader, nthreads=8, CPU0-7","8x1":"8 independent nthreads=1 readers pinned one per CPU0-7"},"warmup_ms":250,"batch_min_ms":1000,"repetitions":5,"aa_limit_percent":3,"start_load1_max_exclusive":0.3,"foreign_cpu_pct_max":10,"timer":"CLOCK_MONOTONIC, warm RAM input/output, repeated blosc2_decompress_ctx including loop and timer overhead, separate contexts/output and archive copies, preparation and validation outside timer","archive_size":"full compressed chunk bytes","max_loaded_attempts":2,"compression_threads":1,"environment":"all BLOSC* variables unset, LC_ALL=C","latency_sample":"first 1000 chunk durations for mode 1, first 125 on each of 8 readers for mode 8x1"}
}
Path("passport.json").write_text(json.dumps(p,indent=2)+"\n")
