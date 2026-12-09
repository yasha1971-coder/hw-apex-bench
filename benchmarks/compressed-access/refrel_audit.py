"""Reproduce the refrel3 axis 9 point and preserve the complete archive."""

import json
import subprocess
import sys
from pathlib import Path

from extended import digest
from run import Pilot, require, run
from search import chromosome


work, results = (Path(arg).resolve() for arg in sys.argv[1:3])
pilot = Pilot(work)
reference = chromosome(work, "hg19", pilot.env)
source = chromosome(work, "hg38", pilot.env)
archive = results / "chr22.rr3"
restored = work / "restored.fa"
run(pilot.command("refrel3v1", "encode", reference, 16384, 1, source, archive), env=pilot.env)
run(pilot.command("refrel3v1", "decode", reference, archive, restored), env=pilot.env)
require(digest(source) == digest(restored), "refrel3 one-thread round trip")
receipt = {
    "runner": sys.argv[3],
    "archive": {"bytes": archive.stat().st_size, "sha256": digest(archive)},
    "input_sha256": digest(source),
    "reference_sha256": digest(reference),
    "compiler": subprocess.check_output(["c++", "--version"], text=True).splitlines()[0],
}
(results / "receipt.json").write_text(json.dumps(receipt) + "\n", encoding="utf-8")
