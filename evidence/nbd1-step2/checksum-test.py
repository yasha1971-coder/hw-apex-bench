#!/usr/bin/env python3
"""Verify that the three checksummed reader paths reject a changed checksum."""

import errno
from pathlib import Path
import subprocess
import sys
import tempfile

import nbd

from measure import step0


def check(work, name, options, checksum_at):
    with tempfile.TemporaryDirectory(dir=work) as directory:
        directory = Path(directory)
        raw = directory / "raw"
        archive = directory / "archive"
        with (work / "trips.sqlite").open("rb") as stream:
            data = stream.read(65536)
        raw.write_bytes(data)
        if name == "zstd":
            pack = [work / "pack-zstd", raw, archive, "3"]
            plugin = work / "zstd-seekable.so"
        else:
            pack = [work / "pack-ace", "65536", raw, archive, options]
            plugin = work / "ace-prepared.so"
        subprocess.run(pack, check=True, stdout=subprocess.DEVNULL)
        original = archive.read_bytes()
        args = ["-r", "-t", "1", str(plugin), "file=" + str(archive)]
        for modified in (False, True):
            if modified:
                body = bytearray(original)
                body[checksum_at(body)] ^= 1
                archive.write_bytes(body)
            instance = directory / ("bad" if modified else "good")
            instance.mkdir()
            server = step0.Server("/usr/bin/nbdkit", args, instance)
            try:
                handle = nbd.NBD()
                handle.connect_unix(server.sock)
                try:
                    result = handle.pread(4096, 0)
                except nbd.Error as error:
                    if not modified or error.errnum != errno.EIO:
                        raise
                else:
                    if modified or result != data[:4096]:
                        raise ValueError(f"{name} checksum control failed")
                handle.shutdown()
            finally:
                server.stop()
    return f"{name}\tok"


work = Path(sys.argv[1]).resolve()
ace_checksum = lambda data: int.from_bytes(data[32:40], "little") + 28
# A one-frame archive followed by the 25-byte skippable table. Last four frame bytes are its checksum.
zstd_checksum = lambda data: len(data) - 25 - 4
rows = [
    "export\tEIO",
    check(work, "fast", "5", ace_checksum),
    check(work, "main", "12", ace_checksum),
    check(work, "zstd", None, zstd_checksum),
]
(work / "checksum-tests.tsv").write_text("\n".join(rows) + "\n")
