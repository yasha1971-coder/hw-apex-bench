"""The six checked Step 2 exports and the read-only SQLite mount."""

from contextlib import contextmanager, closing
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

import nbd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nbd1-step2"))
import measure as step2

step0 = step2.step0
VARIANTS = ("raw", "ace7", "ace8", "zstd3", "zstd19", "xz64")
PLUGINS = ("ace-prepared.so", "zstd-seekable.so")
PAGE = 4096
BLOCK = 65536


def fingerprint(path):
    digest = sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(data)
    return digest.hexdigest()


def verify_inputs(work):
    images = (work / "step2-images.sha256").read_text().splitlines()
    build = (work / "step2-build-info.txt").read_text().splitlines()
    wanted = {step2.FILES[key] for key in VARIANTS} | set(PLUGINS)
    pinned = {parts[1]: parts[0] for line in images + build if len(parts := line.split()) == 2
              and parts[1] in wanted}
    if pinned.keys() != wanted or pinned["trips.sqlite"] != step0.RAW_SHA:
        raise ValueError("the Step 2 image and reader manifests are incomplete")
    for path, digest in pinned.items():
        if fingerprint(work / path) != digest:
            raise ValueError(f"{path} differs from Step 2")
    if fingerprint(work / "traces.json") != step2.TRACE_SHA:
        raise ValueError("the Step 2 NBD trace differs")
    return pinned


@contextmanager
def export(work, variant):
    with tempfile.TemporaryDirectory(prefix="s.", dir=work) as directory:
        directory = Path(directory)
        server = step0.Server("/usr/bin/nbdkit", step2.plugin_args(work, variant), directory)
        try:
            yield server, directory
        finally:
            server.stop()


@contextmanager
def connection(server):
    handle = nbd.NBD()
    handle.connect_unix(server.sock)
    try:
        if not handle.is_read_only() or handle.get_size() != step0.RAW_BYTES:
            raise ValueError("the NBD export has unexpected geometry or permissions")
        yield handle
    finally:
        handle.shutdown()


@contextmanager
def mount(work, server, directory):
    mount_dir = directory / "m"
    mount_dir.mkdir()
    image = mount_dir / "db"
    uri = "nbd+unix:///?socket=" + server.sock
    command = [str(work / "tools/usr/bin/nbdfuse"), "-r", "-s", str(image), uri]
    with (directory / "nbdfuse.log").open("w+") as log:
        worker = subprocess.Popen(command, stdout=log, stderr=log)
        try:
            for _ in range(500):
                if image.is_file():
                    break
                if worker.poll() is not None:
                    log.seek(0)
                    raise RuntimeError(f"nbdfuse failed: {log.read().strip()}")
                time.sleep(0.01)
            else:
                raise TimeoutError("nbdfuse mount did not appear")
            yield image
        finally:
            if image.exists():
                subprocess.run(["fusermount3", "-u", str(mount_dir)], check=True)
            try:
                worker.wait(timeout=5)
            except subprocess.TimeoutExpired:
                worker.terminate()
                worker.wait(timeout=5)


@contextmanager
def database(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as sql:
        sql.execute("PRAGMA cache_size=-2048")
        sql.execute("PRAGMA mmap_size=0")
        sql.execute("PRAGMA temp_store=MEMORY")
        sql.execute("PRAGMA query_only=ON")
        sql.execute("PRAGMA schema_version").fetchone()
        yield sql


def boundaries(work, server):
    size = step0.RAW_BYTES
    end = (size - 1) // BLOCK * BLOCK
    with connection(server) as handle, (work / "trips.sqlite").open("rb") as raw:
        for offset in (BLOCK - PAGE // 2, end - PAGE // 2, size - PAGE):
            if handle.pread(PAGE, offset) != os.pread(raw.fileno(), PAGE, offset):
                raise ValueError(f"boundary read mismatch at {offset}")


def qualify(work):
    pinned = verify_inputs(work)
    lines = ["export\tsize_bytes\tarchive_sha256\texport_sha256\tboundary_reads\tintegrity_check"]
    for variant in VARIANTS:
        with export(work, variant) as (server, directory):
            boundaries(work, server)
            with mount(work, server, directory) as image:
                with database(image) as sql:
                    integrity = sql.execute("PRAGMA integrity_check").fetchall()
                digest = fingerprint(image)
        if integrity != [("ok",)] or digest != step0.RAW_SHA:
            raise ValueError(f"{variant} SQLite integrity or full hash failed")
        name = step2.FILES[variant]
        lines.append(f"{variant}\t{(work / name).stat().st_size}\t{pinned[name]}\t{digest}\tok\tok")
        print(f"{variant} boundary / SHA-256 / integrity_check PASS", flush=True)
    result = work / "controls.tsv.part"
    result.write_text("\n".join(lines) + "\n")
    result.replace(work / "controls.tsv")


if __name__ == "__main__":
    qualify(Path(sys.argv[1]).resolve())
