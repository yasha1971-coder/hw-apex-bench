#!/usr/bin/env python3
"""Fetch only a bounded, contiguous ENA gzip prefix using verified HTTP ranges."""

import argparse
import concurrent.futures
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path


URL = "https://ftp.sra.ebi.ac.uk/vol1/fastq/ERR194/ERR194147/ERR194147_1.fastq.gz"
SOURCE_SIZE = 51402085017
MAX_INITIAL = 512 * 1024**2
CHUNK_SIZE = 32 * 1024**2


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_bytes((json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    temp.replace(path)


def fetch(root, start, end):
    length = end - start + 1
    name = f"chunk-{start:012d}-{end:012d}"
    chunk, manifest = root / (name + ".gzpart"), root / (name + ".json")
    expected = f"bytes {start}-{end}/{SOURCE_SIZE}"
    if chunk.is_file() and manifest.is_file():
        previous = json.loads(manifest.read_bytes())
        if (previous.get("content_range") == expected and previous.get("status") == 206 and
                previous.get("bytes") == length and chunk.stat().st_size == length and
                previous.get("sha256") == sha(chunk)):
            print(f"existing verified {start}-{end}: {length} bytes", flush=True)
            return previous
    payload, headers = root / (name + ".part"), root / (name + ".headers.part")
    attempts = []
    for attempt in range(1, 5):
        payload.unlink(missing_ok=True)
        headers.unlink(missing_ok=True)
        command = ["curl", "-4", "--http1.1", "-L", "-sS", "--proto", "=https", "--proto-redir", "=https", "--range", f"{start}-{end}",
                   "--max-filesize", str(length), "--connect-timeout", "15", "--max-time", "180",
                   "--dump-header", str(headers), "--output", str(payload),
                   "--write-out", "%{http_code}\t%{size_download}\t%{time_total}\t%{speed_download}", URL]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=195)
        except subprocess.TimeoutExpired:
            result = subprocess.CompletedProcess(command, 124, stdout="", stderr="range process timeout")
        fields = result.stdout.strip().split("\t")
        status = int(fields[0]) if len(fields) == 4 and fields[0].isdigit() else 0
        content_ranges = re.findall(r"(?im)^Content-Range:[ \t]*(.*?)\r?$",
                                    headers.read_text(encoding="iso-8859-1") if headers.is_file() else "")
        content_range = content_ranges[-1].strip() if content_ranges else ""
        bytes_received = payload.stat().st_size if payload.is_file() else 0
        item = {"attempt": attempt, "status": status, "content_range": content_range,
                "bytes_received": bytes_received, "exit_code": result.returncode,
                "curl_metrics": fields, "error": result.stderr.strip()[:500]}
        attempts.append(item)
        if (result.returncode == 0 and status == 206 and content_range == expected and bytes_received == length):
            digest = sha(payload)
            payload.replace(chunk)
            headers.unlink(missing_ok=True)
            receipt = {"source": URL, "source_size": SOURCE_SIZE, "start": start, "end": end,
                       "content_range": expected, "status": 206, "bytes": length, "sha256": digest,
                       "attempts": attempts}
            write_json(manifest, receipt)
            print(f"verified {start}-{end}: {length} bytes attempt {attempt}, {fields[2]}s", flush=True)
            return receipt
        write_json(root / (name + ".attempts.json"), attempts)
        print(f"retry {start}-{end}: attempt {attempt}, HTTP {status}, bytes {bytes_received}, exit {result.returncode}",
              flush=True)
        if attempt != 4:
            time.sleep(attempt * 2)
    raise RuntimeError(f"verified range {start}-{end} unavailable after four attempts")


def assemble(root, receipts, limit):
    target = root / f"fastq-prefix-{limit}.gz"
    temp = target.with_suffix(".gz.part")
    digest, position = hashlib.sha256(), 0
    with temp.open("wb") as out:
        for receipt in sorted(receipts, key=lambda row: row["start"]):
            start, end = receipt["start"], receipt["end"]
            if start != position or receipt["bytes"] != end - start + 1:
                raise ValueError("noncontiguous prefix")
            chunk = root / f"chunk-{start:012d}-{end:012d}.gzpart"
            if sha(chunk) != receipt["sha256"]:
                raise ValueError("verified chunk digest changed")
            with chunk.open("rb") as source:
                for block in iter(lambda: source.read(1024**2), b""):
                    digest.update(block)
                    out.write(block)
            position = end + 1
    if position != limit or temp.stat().st_size != limit:
        raise ValueError("assembled prefix size differs")
    with temp.open("rb") as stream:
        if stream.read(3) != b"\x1f\x8b\x08":
            raise ValueError("gzip prefix magic differs")
    temp.replace(target)
    result = {"source": URL, "source_size": SOURCE_SIZE, "prefix_bytes": limit, "prefix_sha256": digest.hexdigest(),
              "chunks": sorted(receipts, key=lambda row: row["start"])}
    write_json(target.with_suffix(".json"), result)
    print(f"complete prefix {target.name} {limit} bytes SHA-256 {digest.hexdigest()}", flush=True)
    return target


def fetch_prefix(root, limit=MAX_INITIAL, workers=2):
    if not 0 < limit <= MAX_INITIAL or workers not in (1, 2):
        raise ValueError("unsupported bounded prefix or worker count")
    root.mkdir(parents=True, exist_ok=True)
    ranges = [(start, min(limit, start + CHUNK_SIZE) - 1) for start in range(0, limit, CHUNK_SIZE)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fetch, root, start, end) for start, end in ranges]
        receipts = [task.result() for task in concurrent.futures.as_completed(futures)]
    return assemble(root, receipts, limit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=MAX_INITIAL)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    fetch_prefix(args.root, args.limit, args.workers)

if __name__ == "__main__":
    main()
