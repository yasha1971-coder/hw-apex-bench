"""Verify page-cache residency for the current isolated MergeTree part."""

import ctypes
import os
from pathlib import Path


_LIBC = ctypes.CDLL(None, use_errno=True)
_LIBC.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int,
                       ctypes.c_int, ctypes.c_int, ctypes.c_long]
_LIBC.mmap.restype = ctypes.c_void_p
_LIBC.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                          ctypes.POINTER(ctypes.c_ubyte)]
_LIBC.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
_MAP_FAILED = ctypes.c_void_p(-1).value


class MappedFile:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(self.fd)
            self.size = os.fstat(self.fd).st_size
            page_size = os.sysconf("SC_PAGE_SIZE")
            self.pages = (ctypes.c_ubyte * ((self.size + page_size - 1) // page_size))()
            self.address = _LIBC.mmap(None, self.size, 0, 1, self.fd, 0)
            if self.address == _MAP_FAILED:
                raise OSError(ctypes.get_errno(), "mmap for mincore")
        except BaseException:
            os.close(self.fd)
            raise

    def evict(self):
        os.posix_fadvise(self.fd, 0, 0, os.POSIX_FADV_DONTNEED)

    def resident(self):
        if _LIBC.mincore(self.address, self.size, self.pages):
            raise OSError(ctypes.get_errno(), "mincore")
        return sum(page & 1 for page in self.pages)

    def warm(self):
        for offset in range(0, self.size, 1024 * 1024):
            os.pread(self.fd, min(self.size - offset, 1024 * 1024), offset)

    def close(self):
        _LIBC.munmap(self.address, self.size)
        os.close(self.fd)


class PartPages:
    def __init__(self, part, work):
        self.part = Path(part).resolve()
        if not self.part.is_relative_to(Path(work).resolve()):
            raise ValueError(f"Refusing to advise another instance's files: {self.part}")
        self.files = {}

    def __enter__(self):
        try:
            for path in self.part.iterdir():
                if path.is_file() and path.stat().st_size and (
                    path.suffix == ".bin" or path.suffix.startswith(".mrk")
                ):
                    if not path.resolve().is_relative_to(self.part):
                        raise ValueError("A MergeTree data or mark file points outside the part")
                    self.files[path.name] = MappedFile(path)
            if not self.files:
                raise ValueError("No Wide part data and marks found")
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *_):
        for file in self.files.values():
            file.close()

    def for_projection(self, column):
        prefixes = (f"{column}.", "watch_id.")
        files = [file for name, file in self.files.items() if name.startswith(prefixes)]
        if not files or f"{column}.bin" not in self.files or "watch_id.bin" not in self.files:
            raise ValueError(f"Missing wide files for {column}")
        return files


def evict(files):
    for file in files:
        file.evict()
    return sum(file.resident() for file in files)
