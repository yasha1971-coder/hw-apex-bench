#!/usr/bin/env python3
"""Run the original benchmark with raw timing capture, plus the separate controls."""

import argparse
import ast
import builtins
import hashlib
import json
from pathlib import Path
import platform
import site
import sys
import time

import numpy as np


REPEATS = 40
WARMUP = 0.25
LIBRARY = {"blosc1": "c-blosc", "blosc2": "c-blosc2"}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Timing:
    def __init__(self):
        self.samples = []
        self.warmups = []
        self.start = None

    def perf_counter(self):
        if self.start is not None:
            end = time.perf_counter()
            self.samples[-1].append(end - self.start)
            self.start = None
            return end

        if not self.samples or len(self.samples[-1]) == REPEATS:
            function = sys._getframe(1).f_locals["f"]
            began = time.perf_counter()
            while time.perf_counter() - began < WARMUP:
                function()
            self.warmups.append(time.perf_counter() - began)
            self.samples.append([])
        self.start = time.perf_counter()
        return self.start

    def importer(self, name, *args, **kwargs):
        if name == "time":
            return self
        return builtins.__import__(name, *args, **kwargs)


def load_author(path, timing):
    source = path.read_bytes()
    expected = path.with_name("author.sha256").read_text().split()[0]
    require(sha(source) == expected, "the author script differs")
    environment = {"__name__": "__main__"}
    if timing:
        environment["__builtins__"] = vars(builtins) | {"__import__": timing.importer}
    else:
        tree = ast.parse(source, filename=str(path))
        require(isinstance(tree.body[-1], ast.For), "author script loop differs")
        tree.body.pop()
        source = tree
    sys.argv = [str(path), site.getsitepackages()[0]]
    exec(compile(source, str(path), "exec"), environment)
    return environment, expected


def jobs(environment, include_forced):
    result = [(codec, name, array, 0)
              for codec in ("lz4", "blosclz") for name, array in environment["cases"]]
    if include_forced:
        name, array = environment["cases"][0]
        require(name == "uint16 1MiB", "unexpected forced-block data")
        result.append(("lz4", name, array, 262144))
    return result


def encoders(blosc, codec, array, block):
    if block:
        reader = blosc.Blosc(cname=codec, clevel=5, shuffle=blosc.SHUFFLE, blocksize=block)
        return lambda: reader.encode(array), reader.decode
    return lambda: blosc.compress(array, codec.encode(), 5, blosc.SHUFFLE), blosc.decompress


def metadata(blosc, encoded, array, block):
    typesize, shuffle, copied = blosc._cbuffer_metainfo(encoded)
    stored_block = int.from_bytes(encoded[8:12], "little")
    require(typesize == array.dtype.itemsize and typesize in {2, 4, 8}, "incorrect typesize")
    require(shuffle == blosc.SHUFFLE and copied == 0, "unexpected shuffle or memcpy flag")
    require(block == 0 or stored_block == block, "forced block size differs")
    return dict(raw=array.nbytes, stored=len(encoded), bytes_sha256=sha(encoded),
                input_sha256=sha(array.tobytes()), ratio=array.nbytes / len(encoded),
                typesize=typesize, memcpyed=copied, stored_block=stored_block)


def equal(raw, array):
    decoded = np.frombuffer(raw, dtype=array.dtype)
    require(np.array_equal(decoded, array) and decoded.tobytes() == array.tobytes(), "non-identical round trip")


def show_info(blosc, digest):
    return dict(library=blosc.LIBRARY, version=blosc.VERSION_STRING,
                python=platform.python_version(), numpy=np.__version__, author_sha256=digest)


def controls(environment, digest, backend, directory, mode):
    blosc = environment["b"]
    source_backend = backend if mode == "save" else ("blosc2" if backend == "blosc1" else "blosc1")
    path = directory / source_backend
    if mode == "save":
        path.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, (codec, name, array, block) in enumerate(jobs(environment, source_backend == "blosc2")):
        chunk = path / f"{index:02d}.blosc"
        encode, decode = encoders(blosc, codec, array, block)
        if mode == "save":
            encoded = encode()
            chunk.write_bytes(encoded)
        else:
            encoded = chunk.read_bytes()
        equal(decode(encoded), array)
        rows.append(dict(codec=codec, name=name, forced_block=block, **metadata(blosc, encoded, array, block)))
    return dict(**show_info(blosc, digest), source_backend=source_backend, reader_backend=backend,
                mode=mode, rows=rows)


def measure(environment, digest, backend, directory, clock):
    blosc = environment["b"]
    rows = []
    for index, (codec, name, array, block) in enumerate(jobs(environment, backend == "blosc2")):
        encode, decode = encoders(blosc, codec, array, block)
        encoded = encode()
        equal(decode(encoded), array)
        expected = directory / backend / f"{index:02d}.blosc"
        require(encoded == expected.read_bytes(), "timed archive differs from the verified archive")
        row = metadata(blosc, encoded, array, block)
        if block:
            e = environment["mbs"](encode, array.nbytes)
            d = environment["mbs"](lambda: decode(encoded), array.nbytes)
            print(f"{codec:8s} {name:13s} block={block} ratio {row['ratio']:5.1f} encode {e:7.0f} decode {d:7.0f} MB/s")
        e, d = clock.samples[2*index:2*index+2]
        require(len(e) == len(d) == REPEATS, "timing receipt incomplete")
        rows.append(dict(codec=codec, name=name, forced_block=block, **row,
                         encode_s=e, decode_s=d, encode=rate(array.nbytes, e), decode=rate(array.nbytes, d),
                         encode_warmup_s=clock.warmups[2*index], decode_warmup_s=clock.warmups[2*index+1]))
    require(len(clock.samples) == 2 * len(rows), "unexpected number of timing cells")
    return dict(**show_info(blosc, digest), backend=backend, rows=rows)


def rate(size, samples):
    return size / min(samples) / 1e6


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("save", "cross", "measure"))
    parser.add_argument("backend", choices=tuple(LIBRARY))
    parser.add_argument("author", type=Path)
    parser.add_argument("chunks", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    import numcodecs.blosc as blosc
    require(blosc.LIBRARY == LIBRARY[args.backend], "incorrect numcodecs library")
    if args.mode == "measure":
        clock = Timing()
        environment, digest = load_author(args.author, clock)
        result = measure(environment, digest, args.backend, args.chunks, clock)
    else:
        environment, digest = load_author(args.author, None)
        result = controls(environment, digest, args.backend, args.chunks, args.mode)
    args.output.write_text(json.dumps(result, allow_nan=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
