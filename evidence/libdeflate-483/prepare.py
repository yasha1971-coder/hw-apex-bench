#!/usr/bin/env python3
"""Freeze public corpus identities and extract only the registered whole inputs."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tarfile


SILESIA = ("dickens", "mozilla", "mr", "nci", "ooffice", "osdb", "reymont", "samba", "sao", "webster", "x-ray", "xml")
PIN = {
    "silesia": (211947520, "a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2"),
    "enwik8": (100000000, "2b49720ec4d78c3c9fabaee6e4179a5e997302b3a70029f30f2d582218c024a8"),
    "t2t": (932696125, "9280657210e4161147cbe13b022225b9"),  # NCBI MD5
    "chr1": (251492222, "d8838e0bc755ebbd3ba35fbbfd6d3970e74684a6906a5b0612b5c07cd7e56136"),
    "fastq": (1073739645, "975938366085477462ba934e54a3db7b341cbd6c1f96b0853717364f341030e0"),
    "source": (9523200, "716a71a0b1bec22568307fb551dff409c288503bbf1b857727d8dba8230b3a12"),
    "upstream": (32212, "5ea96b70b2e5d9a4b4f896c8d17ef092b8a33284f6284cabab03b62c3797932f"),
}
LABELS = {"Dld12": "LD12", "ZL11": "ZT11", "ZL12": "ZT12"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def file_hash(path, algorithm="sha256"):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, algorithm).hexdigest()


def verify(key, path, algorithm="sha256"):
    size, digest = PIN[key]
    require(path.stat().st_size == size, f"{key} input length differs")
    require(file_hash(path, algorithm) == digest, f"{key} input digest differs")


def records_from_log(path):
    verify("upstream", path)
    result = {}
    for line in path.read_text().splitlines():
        values = line.split()
        if len(values) != 6 or values[0] not in LABELS or values[1] not in ("r1", "r2"):
            continue
        codec, _, name, original, size, _ = values
        row = result.setdefault(name, {"bytes": int(original), "historical_expected": {}})
        require(row["bytes"] == int(original), "upstream input length differs between rows")
        old = row["historical_expected"].setdefault(LABELS[codec], int(size))
        require(old == int(size), "upstream size differs between rounds")
    require(len(result) == 42 and all(len(r["historical_expected"]) == 3 for r in result.values()), "upstream table incomplete")
    return result


def add(inputs, paths, name, group, file, source, expected=None, metadata=None):
    row = {"id": name, "group": group, "bytes": file.stat().st_size, "sha256": file_hash(file), "source": source}
    if expected is not None:
        require(row["bytes"] == expected["bytes"], f"{name} size != author's input length")
        row["historical_expected"] = expected["historical_expected"]
    if metadata is not None:
        row.update(metadata)
    inputs.append(row)
    paths[name] = str(file.resolve())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("work", "silesia", "enwik8", "t2t", "fastq", "source"):
        p.add_argument(arg, type=Path)
    a = p.parse_args()
    work = a.work.resolve(strict=True)
    root = work / "inputs"
    root.mkdir(exist_ok=False)
    upstream = records_from_log(work / "upstream-levels10-12.txt")
    inputs = []
    paths = {}
    verify("silesia", a.silesia)
    with tarfile.open(a.silesia, "r:") as tar:
        members = {Path(m.name).name: m for m in tar.getmembers() if m.isfile()}
        require(set(members) == set(SILESIA), "Silesia file set differs")
        for name in SILESIA:
            file = root / name
            with tar.extractfile(members[name]) as src, file.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            add(inputs, paths, "silesia/" + name, "silesia", file, "https://sun.aei.polsl.pl/~sdeor/index.php?page=silesia", upstream["S/" + name], {"parent_sha256": PIN["silesia"][1]})
    verify("enwik8", a.enwik8)
    add(inputs, paths, "enwik8", "enwik8", a.enwik8, "https://mattmahoney.net/dc/textdata.html", upstream["E/enwik8"])

    verify("t2t", a.t2t, "md5")
    chrom = root / "chr1-t2t.fa"
    with gzip.open(a.t2t, "rb") as src, chrom.open("xb") as dst:
        remaining = PIN["chr1"][0]
        while remaining:
            data = src.read(min(remaining, 1 << 20))
            require(bool(data), "T2T chr1 record truncated")
            dst.write(data)
            remaining -= len(data)
        require(src.read(1) == b">", "T2T next FASTA record not at registered boundary")
    verify("chr1", chrom)
    add(inputs, paths, "t2t-chr1", "genome", chrom, "https://www.ncbi.nlm.nih.gov/assembly/GCA_009914755.4", metadata={"parent_md5": PIN["t2t"][1], "recipe": "first complete CP068277.2 FASTA record, uncompressed first 251492222 bytes"})

    verify("fastq", a.fastq)
    fastq = root / "SRR19746232-first-128MiB-records.fastq"
    used = 0
    records = 0
    limit = 128 * (1 << 20)
    with a.fastq.open("rb") as src, fastq.open("xb") as dst:
        while True:
            lines = [src.readline() for _ in range(4)]
            if not lines[0]:
                break
            require(all(lines) and lines[0].startswith(b"@") and lines[2].startswith(b"+") and len(lines[1].rstrip(b"\r\n")) == len(lines[3].rstrip(b"\r\n")), "FASTQ record incorrect")
            n = sum(map(len, lines))
            if used + n > limit:
                break
            dst.writelines(lines)
            used += n
            records += 1
    require(used > 0 and used <= limit and records > 0, "FASTQ slice empty or too large")
    add(inputs, paths, "srr19746232-128mib", "fastq", fastq, "https://www.ebi.ac.uk/ena/browser/view/SRR19746232", metadata={"parent_bytes": PIN["fastq"][0], "parent_sha256": PIN["fastq"][1], "records": records, "recipe": "longest prefix of complete four-line FASTQ records within first 128 MiB of the pinned ENA 1 GiB record-aligned input"})

    verify("source", a.source)
    add(inputs, paths, "zstd-v1.6.0-source-tar", "source", a.source, "https://github.com/facebook/zstd/tree/916e8e70b33317d469a41ee837e47317807815c8", metadata={"recipe": "git archive --format=tar 916e8e70b33317d469a41ee837e47317807815c8, rootless archive, retained exact bytes"})
    require(len(inputs) == 16, "unexpected input count")
    (work / "inputs.json").write_text(json.dumps({"inputs": inputs}, indent=2) + "\n")
    (work / "paths.json").write_text(json.dumps(paths, indent=2) + "\n")
    print(f"PREPARE PASS: {len(inputs)} pinned inputs, FASTQ {records} complete records / {used} bytes", flush=True)


if __name__ == "__main__":
    main()
