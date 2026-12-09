"""Reproduce the refrel3 axis 9 point and preserve the complete archive."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from extended import digest
from run import Pilot, require, run
from search import chromosome


work, results = (Path(arg).resolve() for arg in sys.argv[1:3])
runner = sys.argv[3]
pilot = Pilot(work)
reference = chromosome(work, "hg19", pilot.env)
source = chromosome(work, "hg38", pilot.env)
archive = results / "chr22.rr3"
restored = work / "restored.fa"
run(pilot.command("refrel3v1", "encode", reference, 16384, 1, source, archive), env=pilot.env)
run(pilot.command("refrel3v1", "decode", reference, archive, restored), env=pilot.env)
require(digest(source) == digest(restored), "refrel3 one-thread round trip")
receipt = {
    "runner": runner,
    "archive": {"bytes": archive.stat().st_size, "sha256": digest(archive)},
    "input_sha256": digest(source),
    "reference_sha256": digest(reference),
    "compiler": subprocess.check_output(["c++", "--version"], text=True).splitlines()[0],
}

research = work / "src" / "encoder" / "research" / "refrel"
trace_source = work / "refrel-trace"
trace_source.mkdir()
for pattern in ("*.cpp", "*.h"):
    for source_file in research.glob(pattern):
        shutil.copyfile(source_file, trace_source / source_file.name)
main = trace_source / "refrel3v1.cpp"
source_code = main.read_text()
anchor = "    std::vector<std::vector<Sym>> sy(nb);"
require(source_code.count(anchor) == 1, "unexpected refrel3 source")
main.write_text(source_code.replace(anchor, """    if (nb > 981) for (const auto& e : ev[981])
        fprintf(stderr, "block981 %u %u %d %u %llu\\n",
                e.at, e.L, e.kind, e.dir, (unsigned long long)e.p);
""" + anchor))

control_flags = {"trace-stock": [], "contract-off": ["-ffp-contract=off"]}
if runner == "ubuntu-24.04":
    control_flags["contract-fma"] = ["-ffp-contract=fast", "-mfma"]
prefix = work / "install"
receipt["controls"] = {}
for name, flags in control_flags.items():
    executable = work / name
    subprocess.run([
        "c++", "-O3", "-std=c++17", *flags, "-I" + str(work / "src" / "aceapex" / "src"),
        "-I" + str(trace_source), "-I" + str(prefix / "include"), str(main),
        str(work / "build-ace" / "libaceapex.a"), str(prefix / "lib" / "libzstd.a"),
        "-lz", "-pthread", "-o", str(executable),
    ], check=True)
    control = results / f"{name}.rr3"
    with (results / f"{name}.events").open("wb") as trace:
        subprocess.run([executable, "encode", reference, "16384", "1", source, control],
                       check=True, stderr=trace, env=pilot.env)
    restored.unlink()
    run([str(executable), "decode", str(reference), str(control), str(restored)], env=pilot.env)
    require(digest(source) == digest(restored), f"{name} round trip")
    receipt["controls"][name] = {"flags": flags, "bytes": control.stat().st_size, "sha256": digest(control)}
require(receipt["archive"]["sha256"] == receipt["controls"]["trace-stock"]["sha256"], "tracing changed the stock archive")
(results / "receipt.json").write_text(json.dumps(receipt) + "\n", encoding="utf-8")
