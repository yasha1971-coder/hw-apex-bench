"""Screen and measure three compressed-access workloads with exact controls."""

import argparse
import gzip
import hashlib
import json
import math
import os
import platform
import random
import re
import statistics
import struct
import subprocess
import sys
import time
from pathlib import Path


MEDIAN = statistics.median
WORKERS = (1, 2, 4)
SCREEN = 0.15
AA_LIMIT = 0.05
BATCH = 0.25
AXES = ("region", "parallel", "search")


def run(command, *, output=None, env=None):
    options = dict(check=True, env=env)
    if isinstance(output, Path):
        with output.open("wb") as handle:
            subprocess.run(command, stdout=handle, **options)
    else:
        return subprocess.run(command, stdout=output, **options).stdout


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fixture(path, mib):
    rng = random.Random(702)
    blocks = []
    for i in range(mib * 16):
        text = b"".join(
            f"record {j % 932:03d} segment {i % 27:02d} value={rng.randrange(32768):05d}\n".encode()
            for j in range(1250)
        )
        blocks.append((text + rng.randbytes(65536))[:65536])
    raw = b"".join(blocks)
    path.write_bytes(raw)
    return raw


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def batches(cases):
    def batch(case):
        command, env = case
        start = time.perf_counter()
        loops = 0
        while True:
            run(command, output=subprocess.DEVNULL, env=env)
            loops += 1
            elapsed = time.perf_counter() - start
            if elapsed >= BATCH:
                return elapsed / loops

    for case in cases:
        batch(case)
    samples = [[] for _ in cases]
    for round_id in range(5):
        order = list(range(len(cases)))
        shift = round_id % len(cases)
        order = order[shift:] + order[:shift]
        if round_id % 2:
            order.reverse()
        for idx in order:
            samples[idx].append(batch(cases[idx]))
    return samples


def aa(test):
    attempts = []
    for _ in range(3):
        a, b = test()
        ma, mb = MEDIAN(a), MEDIAN(b)
        gap = abs(ma - mb) / ((ma + mb) / 2)
        attempts.append({"a": a, "b": b, "gap": gap})
        if gap <= AA_LIMIT:
            return attempts
    raise RuntimeError(f"A/A exceeds 5%: {[round(a['gap'] * 100, 3) for a in attempts]}")


def result(rows, attempts, effect):
    accepted = effect >= SCREEN and effect > attempts[-1]["gap"]
    return {"aa": attempts, "effect": effect, "accepted": accepted, "rows": rows}


class Pilot:
    def __init__(self, work):
        self.work = work
        self.bin = work / "bin"
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"], LC_ALL="C")
        self.sources = work / "src"

    def command(self, tool, *args):
        return [str(self.bin / tool), *(str(arg) for arg in args)]

    def region(self, directory, raw, timed):
        archives = {codec: directory / f"region.{codec}" for codec in ("aceapex", "zstd", "bgzf")}
        run(self.command("aceapex", "c", "--in", raw, "--out", archives["aceapex"], "--level", 3, "--threads", 1),
            output=subprocess.DEVNULL,
            env=dict(self.env, ACEAPEX_BS="65536"))
        with archives["aceapex"].open("rb") as archive:
            header = archive.read(24)
        require(header[:8] == b"ACEPX2\0\0" and struct.unpack_from("<I", header, 20)[0] == 65536,
                "ACEAPEX did not use 64 KiB blocks")
        run(self.command("access", "encode-zstd", raw), output=archives["zstd"], env=self.env)
        run(self.command("bgzip", "-@", 1, "-l", 3, "-c", raw), output=archives["bgzf"], env=self.env)
        run(self.command("bgzip", "-r", archives["bgzf"]), env=self.env)
        sidecar = Path(str(archives["bgzf"]) + ".gzi")
        require(sidecar.stat().st_size > 8, "BGZF sidecar has no offsets")
        for codec, archive in archives.items():
            run(self.command("access", "region", raw, codec, archive, "check"), env=self.env)
        if not timed:
            return None

        def measure(codec):
            values = run(self.command("access", "region", raw, codec, archives[codec], "time"),
                         output=subprocess.PIPE, env=self.env)
            rows = [list(map(float, line.split())) for line in values.splitlines()]
            require(len(rows) == 5 and all(len(row) == 256 for row in rows), "region sample count")
            return rows

        attempts = aa(lambda: tuple([MEDIAN(row) for row in measure("zstd")] for _ in range(2)))
        rows = []
        for codec, archive in archives.items():
            sample = measure(codec)
            rows.append(dict(codec=codec, bytes=archive.stat().st_size + (sidecar.stat().st_size if codec == "bgzf" else 0),
                             p50=MEDIAN(MEDIAN(batch) for batch in sample) / 1000,
                             p99=MEDIAN(sorted(batch)[math.ceil(len(batch) * 0.99) - 1] for batch in sample) / 1000,
                             ns=sample))
        extremes = [row["p50"] for row in rows]
        return result(rows, attempts, max(extremes) / min(extremes) - 1)

    def parallel(self, directory, raw, original, timed):
        command = self.command
        archives = {codec: directory / f"single.{codec}" for codec in
                    ("aceapex", "xz", "bgzf", "rapidgzip", "pzstd", "kanzi", "bsc")}
        run(command("access", "encode-ace", raw), output=archives["aceapex"], env=self.env)
        run(command("xz", "-T2", "--block-size=256KiB", "-3", "-c", raw), output=archives["xz"], env=self.env)
        run(command("bgzip", "-@", 1, "-l", 3, "-c", raw), output=archives["bgzf"], env=self.env)
        with archives["rapidgzip"].open("wb") as handle:
            with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0, compresslevel=3) as stream:
                stream.write(original)
        run(command("pzstd", "-p", 4, "-3", "-c", raw), output=archives["pzstd"], env=self.env)
        run(command("knz", "-c", "-i", raw, "-o", archives["kanzi"], "-l", 3, "-b", "256k", "-j", 1, "-v", 0), env=self.env)
        run(command("bsc", "e", raw, archives["bsc"], "-b1"), env=dict(self.env, OMP_NUM_THREADS="1"))

        def decode(codec, count, target):
            archive = archives[codec]
            if codec == "aceapex":
                return command("access", "decode-ace", archive, len(original), count)
            if codec == "xz":
                return command("xz", f"-T{count}", "-dc", archive)
            if codec == "bgzf":
                return command("bgzip", "-@", count, "-dc", archive)
            if codec == "rapidgzip":
                return command("rapidgzip", "-P", count, "-d", "-c", archive)
            if codec == "pzstd":
                return command("pzstd", "-p", count, "-dc", archive)
            if codec == "kanzi":
                return command("knz", "-d", "-i", archive, "-o", target, "-j", count, "-v", 0)
            return command("bsc", "d", archive, target)

        rows, cases = [], []
        target = directory / "decoded"
        for codec, archive in archives.items():
            for count in WORKERS:
                env = dict(self.env, OMP_NUM_THREADS=str(count)) if codec == "bsc" else self.env
                direct = codec in {"kanzi", "bsc"}
                run(decode(codec, count, target), output=subprocess.DEVNULL if direct else target, env=env)
                require(target.read_bytes() == original, f"{codec} with {count} workers differs")
                target.unlink()
                cases.append((decode(codec, count, "STDOUT" if codec == "kanzi" else os.devnull), env))
                rows.append(dict(codec=codec, workers=count, bytes=archive.stat().st_size))
        if not timed:
            return None

        attempts = aa(lambda: batches([cases[3], cases[3]]))
        for row, sample in zip(rows, batches(cases), strict=True):
            row.update(seconds=sample, mb_s=len(original) / MEDIAN(sample) / 1e6)
        rates = {codec: {row["workers"]: row["mb_s"] for row in rows if row["codec"] == codec} for codec in archives}
        return result(rows, attempts, max(rate[4] / rate[1] - 1 for rate in rates.values()))

    def search(self, directory, timed):
        pan = self.sources / "panvram"
        run([sys.executable, str(pan / "tests/synth.py"), str(directory)], env=self.env)
        names = ("synthA", "synthB")
        ref = directory / "synth_ref.fa"
        names_file = directory / "names"
        names_file.write_text("\n".join(names) + "\n")
        contigs = [[b"".join(record.splitlines()[1:]).upper() for record in
                    (directory / (name + ".fa")).read_bytes().split(b">")[1:]] for name in names]
        needle = next(seq[i:i + 23] for seq in contigs[0] for i in range(100, len(seq) - 23)
                      if not set(seq[i:i + 23]) - set(b"ACGT"))
        absent = b"A" * 23
        reverse = lambda word: word.translate(bytes.maketrans(b"ACGT", b"TGCA"))[::-1]
        patterns = (needle, absent)
        orientations = {p: (i, 0) for i, p in enumerate(patterns)}
        orientations.update({reverse(p): (i, 1) for i, p in enumerate(patterns)})
        tests = directory / "patterns.tsv"
        tests.write_bytes(b"id\tclass\tpattern\n0\tpresent\t" + needle + b"\n1\tabsent\t" + absent + b"\n")
        rx = re.compile(b"(?=(" + b"|".join(orientations) + b"))")
        expected = [sorted((i, m.start(), *orientations[m[1]]) for i, line in enumerate(seq) for m in rx.finditer(line))
                    for seq in contigs]
        require(any(expected) and all(hit[2] == 0 for hits in expected for hit in hits), "positive/negative search controls")
        require(all(len({(c, p, s) for c, _, p, s in hits}) == len(hits) for hits in expected),
                "fixture must have at most one hit per contig and strand")

        original = directory / "contigs.txt"
        original.write_bytes(b"\n".join(contigs[0] + contigs[1]) + b"\n")
        zst = directory / "contigs.zst"
        run(self.command("zstd", "-3", "-c", original), output=zst, env=self.env)
        require(run(self.command("zstd", "-dc", zst), output=subprocess.PIPE, env=self.env) == original.read_bytes(),
                "search archive differs")
        needles = directory / "needles"
        needles.write_bytes(b"\n".join(orientations) + b"\n")
        rg = self.command("rg", "--color=never", "-F", "-n", "-o", "-f", needles, original)
        zstdgrep = self.command("zstdgrep", "-F", "-h", "-n", "-o", "-f", needles, zst)
        psearch = self.command("psearch", "run", ref, pan / "tests/data", names_file, tests, "parse", 1)
        per_assembly = directory / "hits.tsv"
        differential = psearch.copy()
        differential[-2] = "parse,v1"
        run(differential, output=subprocess.DEVNULL, env=dict(self.env, PSEARCH_PER_ASM=str(per_assembly)))
        expected_digest = [(len(hits), sha(b"".join(struct.pack("<IQIB", *hit) for hit in hits))) for hits in expected]
        for line, name, (count, digest) in zip(per_assembly.read_text().splitlines(), names, expected_digest, strict=True):
            require(line.split("\t") == [name, f"parse {count} {digest}", f"v1 {count} {digest}"],
                    f"panvram coordinates differ: {name}")
        flat_contigs = contigs[0] + contigs[1]
        flat_expected = expected[0] + [(c + len(contigs[0]), pos, p, s) for c, pos, p, s in expected[1]]
        for case in (rg, zstdgrep):
            got = []
            for line in run(case, output=subprocess.PIPE, env=self.env).splitlines():
                lineno, word = line.split(b":", 1)
                c = int(lineno) - 1
                got.append((c, flat_contigs[c].find(word), *orientations[word]))
            require(sorted(got) == sorted(flat_expected), f"{Path(case[0]).name} coordinates differ")
        if not timed:
            return None
        paths = [("panvram parse", psearch, ref.stat().st_size + sum((pan / "tests/data" / f"{name}.q16k.rr3").stat().st_size for name in names)),
                 ("ripgrep", rg, original.stat().st_size), ("zstdgrep", zstdgrep, zst.stat().st_size)]
        attempts = aa(lambda: batches([(zstdgrep, self.env)] * 2))
        rows = [dict(codec=codec, bytes=size, seconds=sample, ms=MEDIAN(sample) * 1000)
                for (codec, _, size), sample in zip(paths, batches([(cmd, self.env) for _, cmd, _ in paths]), strict=True)]
        times = [row["ms"] for row in rows]
        return result(rows, attempts, max(times) / min(times) - 1) | {
            "input_sha256": sha(original.read_bytes()), "hits": len(flat_expected)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--runner", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    pilot = Pilot(args.work.resolve())
    data = pilot.work / "data"
    data.mkdir(exist_ok=True)
    payload = None
    for stage in ("check", "time"):
        timed = stage == "time"
        if timed and args.check_only:
            break
        directory = data / stage
        directory.mkdir()
        raw = directory / "fixture"
        original = fixture(raw, 24 if timed else 4)
        axes = {}
        for axis in AXES:
            print(f"{stage} {axis}", flush=True)
            if axis == "parallel":
                axes[axis] = pilot.parallel(directory, raw, original, timed)
            elif axis == "search":
                axes[axis] = pilot.search(directory, timed)
            else:
                axes[axis] = pilot.region(directory, raw, timed)
        payload = dict(runner=args.runner, platform=platform.platform(), machine=platform.machine(),
                       cpus=os.cpu_count(), mode=stage, input_bytes=len(original), input_sha256=sha(original),
                       grep=run(["grep", "--version"], output=subprocess.PIPE, env=pilot.env).decode().splitlines()[0],
                       axes=axes)
    args.output.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
