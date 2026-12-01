#!/usr/bin/env python3
"""Sum Zstd frame sizes for object payloads in the pinned git/git history."""

import argparse
from contextlib import contextmanager
import ctypes
from pathlib import Path
import subprocess
import tempfile


ORIGIN = "https://github.com/git/git.git"
TAG_REF = "refs/tags/v1.4.0"
TAG_OID = "120530fb2e10679d9095e278c95c0e98c96f3080"
EXPECTED_OBJECTS = 19_858
ZSTD_VERSION = b"1.5.7"
LEVEL = 3
MIB = 1 << 20
GROUP_BYTES = 4 * MIB


class Zstd:
    def __init__(self, path):
        self.lib = ctypes.CDLL(path)
        self.lib.ZSTD_versionString.restype = ctypes.c_char_p
        version = self.lib.ZSTD_versionString()
        if version != ZSTD_VERSION:
            raise ValueError(f"expected libzstd {ZSTD_VERSION.decode()}, got {version.decode()}")
        size = ctypes.c_size_t
        pointer = ctypes.c_void_p
        self.lib.ZSTD_compressBound.argtypes = [size]
        self.lib.ZSTD_compressBound.restype = size
        self.lib.ZSTD_compress.argtypes = [pointer, size, ctypes.c_char_p, size, ctypes.c_int]
        self.lib.ZSTD_compress.restype = size
        self.lib.ZSTD_decompress.argtypes = [pointer, size, pointer, size]
        self.lib.ZSTD_decompress.restype = size
        self.lib.ZSTD_isError.argtypes = [size]
        self.lib.ZSTD_isError.restype = ctypes.c_uint
        self.lib.ZSTD_getErrorName.argtypes = [size]
        self.lib.ZSTD_getErrorName.restype = ctypes.c_char_p

    def checked(self, status):
        if self.lib.ZSTD_isError(status):
            raise ValueError(self.lib.ZSTD_getErrorName(status).decode())
        return status

    def frame_size(self, payload):
        frame = ctypes.create_string_buffer(self.lib.ZSTD_compressBound(len(payload)))
        size = self.checked(self.lib.ZSTD_compress(frame, len(frame), payload, len(payload), LEVEL))
        restored = ctypes.create_string_buffer(len(payload))
        restored_size = self.checked(self.lib.ZSTD_decompress(restored, len(restored), frame, size))
        if restored_size != len(payload) or restored.raw != payload:
            raise ValueError("Zstd frame did not restore the payload byte for byte")
        return size


def git(repo, *args):
    return ["git", "--no-replace-objects", "-C", str(repo), *args]


@contextmanager
def history(local_repo):
    if local_repo is not None:
        yield local_repo
        return
    with tempfile.TemporaryDirectory(prefix="git-v140-zstd-") as directory:
        repo = Path(directory)
        subprocess.run(["git", "init", "--quiet", "--bare", str(repo)], check=True)
        subprocess.run(git(repo, "fetch", "--quiet", "--no-tags", ORIGIN, f"{TAG_REF}:{TAG_REF}"), check=True)
        yield repo


def payloads(repo):
    actual = subprocess.check_output(git(repo, "rev-parse", "--verify", f"{TAG_REF}^{{tag}}")).decode().strip()
    if actual != TAG_OID:
        raise ValueError(f"{TAG_REF} should be {TAG_OID}, got {actual}")
    with tempfile.TemporaryFile() as requests:
        subprocess.run(git(repo, "rev-list", "--objects", "--no-object-names", TAG_OID),
                       stdout=requests, check=True)
        requests.seek(0)
        with subprocess.Popen(git(repo, "cat-file", "--batch"), stdin=requests, stdout=subprocess.PIPE) as process:
            for header in process.stdout:
                fields = header.rstrip(b"\n").split(b" ")
                if len(fields) != 3 or not fields[2].isdigit():
                    raise ValueError(f"unexpected Git object header: {header!r}")
                size = int(fields[2])
                payload = process.stdout.read(size)
                if len(payload) != size or process.stdout.read(1) != b"\n":
                    raise ValueError("incomplete Git object payload")
                yield payload
            if process.wait():
                raise ValueError("git cat-file failed")


def measure(repo, codec):
    individual = grouped = count = 0
    group = bytearray()
    for payload in payloads(repo):
        count += 1
        individual += codec.frame_size(payload)
        group.extend(payload)
        # End a frame after adding the whole object that reaches the threshold.
        if len(group) >= GROUP_BYTES:
            grouped += codec.frame_size(bytes(group))
            group.clear()
    if group:
        grouped += codec.frame_size(bytes(group))
    if count != EXPECTED_OBJECTS:
        raise ValueError(f"expected {EXPECTED_OBJECTS:,} Git objects, got {count:,}")
    print(f"{count:,} objects, libzstd {ZSTD_VERSION.decode()}, level {LEVEL}")
    print(f"One frame per object: {individual} B ({individual / MIB:.2f} MiB)")
    print(f"4 MiB grouping threshold: {grouped} B ({grouped / MIB:.2f} MiB)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--libzstd", default="libzstd.so.1.5.7", help="path or loader name for libzstd 1.5.7")
    parser.add_argument("--repo", type=Path, help="existing git/git clone with the annotated v1.4.0 tag")
    args = parser.parse_args()
    try:
        codec = Zstd(args.libzstd)
        with history(args.repo) as repo:
            measure(repo, codec)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"measure.py: {error}\n")


if __name__ == "__main__":
    main()
