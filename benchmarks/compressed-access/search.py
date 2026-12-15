"""Exact search on one chromosome with persistent and streaming paths."""

import gzip
import hashlib
import os
import random
import statistics
import subprocess
import time


CHR22 = {
    "hg19": "4a5a0049b23232b163e575bf506b8af86e7d563fa9990311fb9fa3346d6865ec",
    "hg38": "05f9d97d6fbfd08a44ca45b50837ca2ae9c471f35ba79dffec04d2cb5eaaf695",
}
QUERY_COUNTS = (1, 10, 100)
DNA = b"ACGT"
COMPLEMENT = bytes.maketrans(DNA, b"TGCA")


def chromosome(directory, assembly, env):
    url = f"https://hgdownload.soe.ucsc.edu/goldenPath/{assembly}/chromosomes/chr22.fa.gz"
    zipped = directory / f"{assembly}.fa.gz"
    subprocess.run(["curl", "-fLsS", "--retry", "3", url, "-o", zipped], env=env, check=True)
    if hashlib.sha256(zipped.read_bytes()).hexdigest() != CHR22[assembly]:
        raise RuntimeError(f"{assembly} chr22 SHA-256 differs")
    path = directory / f"{assembly}.fa"
    path.write_bytes(gzip.decompress(zipped.read_bytes()))
    return path


def queries(target):
    rng = random.Random(2291)
    keys, expected, used = [], [], set()
    while len(keys) < 100:
        pos = rng.randrange(len(target) - 22)
        absent = len(keys) % 10 == 9
        word = bytes(rng.choice(DNA) for _ in range(23)) if absent else target[pos:pos + 23]
        reverse = word.translate(COMPLEMENT)[::-1]
        if set(word) - set(DNA) or word in used:
            continue
        hits = []
        for strand, needle in enumerate((word, reverse)):
            coordinate = target.find(needle)
            while coordinate != -1:
                hits.append((coordinate, strand))
                coordinate = target.find(needle, coordinate + 1)
        hits.sort()
        if (absent and hits) or any(b[0] - a[0] < 23 for a, b in zip(hits, hits[1:])):
            continue
        used.update((word, reverse))
        keys.append(word)
        expected.append(hits)
    return keys, expected


class Search:
    def __init__(self, pilot, directory):
        self.command = pilot.command
        self.env = pilot.env
        self.directory = directory

    def run(self, tool, *args, input_bytes=None):
        return subprocess.run(self.command(tool, *args), input=input_bytes, stdout=subprocess.PIPE, env=self.env,
                              check=True).stdout

    def prepare(self):
        self.ref = chromosome(self.directory, "hg19", self.env)
        fasta = chromosome(self.directory, "hg38", self.env)
        records = fasta.read_bytes().splitlines()
        if records[0] != b">chr22" or any(line.startswith(b">") for line in records[1:]):
            self.fail("expected one chromosome")
        self.target = b"".join(records[1:]).upper()
        self.raw = self.directory / "chr22.txt"
        self.raw.write_bytes(self.target + b"\n")
        self.rr3 = self.directory / "chr22.rr3"
        self.run("refrel3v1", "encode", self.ref, 16384, 1, fasta, self.rr3)
        restored = self.directory / "decoded.fa"
        self.run("refrel3v1", "decode", self.ref, self.rr3, restored)
        if restored.read_bytes() != fasta.read_bytes():
            self.fail("refrel3 FASTA round trip differs")
        self.streams = {}
        for codec, option in (("zstd", "-3"), ("xz", "-3")):
            archive = self.directory / f"chr22.{codec}"
            with archive.open("wb") as output:
                subprocess.run(self.command(codec, option, "-c", self.raw), stdout=output, env=self.env, check=True)
            if self.run(codec, "-dc", archive) != self.raw.read_bytes():
                self.fail(f"{codec} round trip differs")
            self.streams[codec] = archive
        self.keys, self.expected = queries(self.target)
        if len(self.keys) != 100 or sum(not hits for hits in self.expected) != 10:
            self.fail("search controls")
        self.fm_enabled = os.environ.get("COMPRESSED_ACCESS_FM") == "true"
        if self.fm_enabled:
            self.fm_index = self.directory / "chr22.fm"
            build_start = time.perf_counter_ns()
            self.run("fm-index", "build", self.raw, self.fm_index)
            self.fm_build_ms = (time.perf_counter_ns() - build_start) / 1e6
            if self.run("fm-index", "restore", self.fm_index) != self.raw.read_bytes():
                self.fail("FM-index full extract differs")
            self.fm(100)

    def fm(self, count):
        request = 4096
        sites = (0, 16382, len(self.target) - request)
        commands = [b"Q " + key for key in self.keys[:count]]
        commands.extend(f"E {site} {request}".encode() for site in sites)
        output = self.run("fm-index", "session", self.fm_index, input_bytes=b"\n".join(commands) + b"\n")
        setup, *rows = output.splitlines()
        if len(rows) != count + len(sites):
            self.fail("FM-index incomplete receipt")
        times = []
        for row, expected in zip(rows[:count], self.expected[:count], strict=True):
            kind, elapsed, *hits = row.split(b"\t")
            if kind != b"Q":
                self.fail("FM-index expected a query receipt")
            self.verify([tuple(map(int, hit.split(b":"))) for hit in hits], expected)
            times.append(float(elapsed))
        extract_times = []
        for row, offset in zip(rows[count:], sites, strict=True):
            kind, elapsed, encoded = row.split(b"\t")
            if kind != b"E" or bytes.fromhex(encoded.decode()) != self.target[offset:offset + request]:
                self.fail("FM-index extract differs")
            extract_times.append(float(elapsed))
        return float(setup), times, extract_times

    @staticmethod
    def fail(reason):
        raise RuntimeError(reason)

    @staticmethod
    def verify(hits, expected):
        if hits != expected:
            raise RuntimeError("search coordinates differ from independent overlapping byte search")

    def pan(self, count):
        output = self.run("search-session", self.ref, self.rr3, input_bytes=b"\n".join(self.keys[:count]) + b"\n")
        setup, *rows = output.splitlines()
        times = []
        for row, expected in zip(rows, self.expected[:count], strict=True):
            elapsed, *hits = row.split(b"\t")
            self.verify([tuple(map(int, h.split(b":"))) for h in hits], expected)
            times.append(float(elapsed))
        return float(setup), times

    def grep(self, codec, key, expected):
        opposite = key.translate(COMPLEMENT)[::-1]
        args = ["--color=never", "--no-filename", "--no-line-number", "--text", "-boF",
                "-e", key.decode(), "-e", opposite.decode()]
        start = time.perf_counter_ns()
        if codec == "raw":
            result = subprocess.run(self.command("rg", *args, self.raw), stdout=subprocess.PIPE, env=self.env)
        else:
            with subprocess.Popen(self.command(codec, "-dc", self.streams[codec]), stdout=subprocess.PIPE,
                                  env=self.env) as decoder:
                result = subprocess.run(self.command("rg", *args, "-"), stdin=decoder.stdout,
                                        stdout=subprocess.PIPE, env=self.env)
                decoder.stdout.close()
                if decoder.wait() != 0:
                    self.fail(f"{codec} streaming decode failed")
        elapsed = (time.perf_counter_ns() - start) / 1e6
        if result.returncode not in {0, 1}:
            self.fail("ripgrep query failed")
        hits = []
        for line in result.stdout.splitlines():
            position, word = line.split(b":", 1)
            if word not in (key, opposite):
                self.fail("ripgrep output is not an exact hit")
            hits.append((int(position), int(word == opposite)))
        self.verify(hits, expected)
        return elapsed

    def measure(self, label, count):
        if label == "panvram":
            return self.pan(count)
        if label == "fm":
            return self.fm(count)[:2]
        return 0, [self.grep(label, key, hits) for key, hits in
                   zip(self.keys[:count], self.expected[:count], strict=True)]


def benchmark(search, timed, aa, result):
    modes = ("panvram", "zstd", "xz", "raw")
    if search.fm_enabled:
        modes += ("fm",)
    for label in modes:
        start = time.perf_counter()
        search.measure(label, 10)
        while timed and time.perf_counter() - start < 0.25:
            search.measure(label, 10)
    if not timed:
        return None

    def aa_batch():
        samples = ([], [])
        for i in range(5):
            for side in (i % 2, 1 - i % 2):
                samples[side].append(sum(search.measure("zstd", 10)[1]))
        return samples

    attempts = aa(aa_batch)
    fm_extract = []
    batches = {label: [] for label in modes}
    for i in range(5):
        order = modes[i % len(modes):] + modes[:i % len(modes)]
        for label in order[::-1] if i % 2 else order:
            if label == "fm":
                setup, times, extracted = search.fm(100)
                batches[label].append((setup, times))
                fm_extract.extend(extracted)
            else:
                batches[label].append(search.measure(label, 100))
    sizes = {"panvram": search.ref.stat().st_size + search.rr3.stat().st_size,
             "raw": search.raw.stat().st_size}
    sizes.update({codec: path.stat().st_size for codec, path in search.streams.items()})
    names = {"panvram": "panvram parse", "zstd": "zstdcat | rg", "xz": "xzcat | rg", "raw": "rg (raw)"}
    if search.fm_enabled:
        names["fm"] = "SDSL FM-index"
        sizes["fm"] = search.fm_index.stat().st_size
    rows = []
    for label in modes:
        samples = batches[label]
        series = {str(n): statistics.median(sum(t[:n]) for _, t in samples) for n in QUERY_COUNTS}
        setup = statistics.median(start for start, _ in samples)
        rows.append(dict(codec=names[label], bytes=sizes[label], setup_ms=setup, queries_ms=series,
                         total100_ms=statistics.median(s + sum(t) for s, t in samples), batches=samples))
        if label == "fm":
            rows[-1].update(build_ms=search.fm_build_ms, extract4k_ms=statistics.median(fm_extract),
                            extract_samples_ms=fm_extract)
    times = [row["total100_ms"] for row in rows]
    return result(rows, attempts, max(times) / min(times) - 1) | input_identity(search)


def input_identity(search):
    return {
        "input_sha256": hashlib.sha256(search.raw.read_bytes()).hexdigest(),
        "input_bytes": len(search.target), "chromosome": "UCSC hg38 chr22",
        "hits": sum(map(len, search.expected)), "absent": sum(not hits for hits in search.expected),
    }
