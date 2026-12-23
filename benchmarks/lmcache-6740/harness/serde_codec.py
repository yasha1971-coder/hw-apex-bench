"""Lossless benchmark codec records for LMCache filesystem L2."""

import ctypes
import struct
import zlib

import zstandard


FRAME_BYTES = 16 * 1024
MAX_RECORD_BYTES = 64 * 1024 * 1024
FRAME_LENGTH = struct.Struct("<I")
ZSTD_HEADER = struct.Struct("<4sIII")
ACE_LENGTH = struct.Struct("<Q")
ZSTD_MAGIC = b"KBZ1"


def check_bf16_size(size):
    if size <= 0 or size > MAX_RECORD_BYTES or size % 2:
        raise ValueError("invalid BF16 record size")


def frame_count(size):
    check_bf16_size(size)
    return 2 * ((size // 2 + FRAME_BYTES - 1) // FRAME_BYTES)


def read_bytes(memory):
    return ctypes.string_at(memory.raw_data.data_ptr(), memory.get_size())


def layout_size(layout):
    return sum(shape.numel() * dtype.itemsize
               for shape, dtype in zip(layout.shapes, layout.dtypes, strict=True))


class ByteSplitZstd:
    """KVBytePack low/high planes and independent level-1 16 KiB Zstd frames."""

    def __init__(self):
        self.encoder = zstandard.ZstdCompressor(level=1, threads=0)
        self.decoder = zstandard.ZstdDecompressor()

    @staticmethod
    def bound(size):
        # ZSTD_compressBound(n) - n is at most 120 for n <= 16 KiB.
        return ZSTD_HEADER.size + size + (128 + FRAME_LENGTH.size) * frame_count(size)

    def encode(self, raw):
        count = frame_count(len(raw))
        frames = [self.encoder.compress(plane[offset:offset + FRAME_BYTES])
                  for plane in (raw[0::2], raw[1::2])
                  for offset in range(0, len(plane), FRAME_BYTES)]
        index = b"".join(FRAME_LENGTH.pack(len(frame)) for frame in frames)
        payload = b"".join((index, *frames))
        return ZSTD_HEADER.pack(ZSTD_MAGIC, len(raw), count, zlib.crc32(payload)) + payload

    def decode(self, stored, expected_size):
        expected_count = frame_count(expected_size)
        if not ZSTD_HEADER.size < len(stored) <= self.bound(expected_size):
            raise ValueError("invalid encoded buffer size")
        magic, size, count, checksum = ZSTD_HEADER.unpack_from(stored)
        if magic != ZSTD_MAGIC or size != expected_size or count != expected_count:
            raise ValueError("invalid Zstd byte-plane header")
        payload = memoryview(stored)[ZSTD_HEADER.size:]
        if zlib.crc32(payload) != checksum:
            raise ValueError("Zstd byte-plane record CRC mismatch")
        index_size = FRAME_LENGTH.size * count
        if len(payload) <= index_size:
            raise ValueError("truncated Zstd byte-plane frame index")

        half = size // 2
        byte_planes = (bytearray(half), bytearray(half))
        index_offset, cursor = 0, index_size
        for plane in byte_planes:
            for offset in range(0, half, FRAME_BYTES):
                raw_size = min(FRAME_BYTES, half - offset)
                frame_size, = FRAME_LENGTH.unpack_from(payload, index_offset)
                if not 0 < frame_size <= min(len(payload) - cursor, raw_size + 128):
                    raise ValueError("invalid Zstd byte-plane frame length")
                frame = payload[cursor:cursor + frame_size]
                parameters = zstandard.get_frame_parameters(frame)
                if parameters.content_size != raw_size or parameters.window_size > FRAME_BYTES:
                    raise ValueError("invalid Zstd byte-plane frame parameters")
                decoded = self.decoder.decompress(frame, max_output_size=raw_size, allow_extra_data=False)
                if len(decoded) != raw_size:
                    raise ValueError("Zstd byte-plane frame decoded the wrong length")
                plane[offset:offset + raw_size] = decoded
                cursor += frame_size
                index_offset += FRAME_LENGTH.size
        if cursor != len(payload):
            raise ValueError("trailing bytes after Zstd byte-plane record")
        raw = bytearray(size)
        raw[0::2], raw[1::2] = byte_planes
        return raw


class ZstdSerde:
    def __init__(self):
        self.codec = ByteSplitZstd()

    def estimate_serialized_size(self, layout):
        return self.codec.bound(layout_size(layout))

    def serialize(self, src, dst, key):
        record = self.codec.encode(read_bytes(src))
        if len(record) > dst.get_size():
            raise ValueError("Zstd L2 staging buffer is too small")
        ctypes.memmove(dst.raw_data.data_ptr(), record, len(record))
        return len(record)

    def deserialize(self, src, dst, key):
        decoded = self.codec.decode(read_bytes(src), dst.get_size())
        pointer = (ctypes.c_ubyte * len(decoded)).from_buffer(decoded)
        ctypes.memmove(dst.raw_data.data_ptr(), pointer, len(decoded))


class AceSerde:
    """Existing CPU ACEAPEX level-13 C reader/writer with exact framed loads."""

    def __init__(self, library_path):
        self.lib = ctypes.CDLL(str(library_path.resolve()))
        pointer, size, integer = ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int
        self.lib.aceapex_compress_bound.argtypes = [size]
        self.lib.aceapex_compress_bound.restype = size
        self.lib.aceapex_compress.argtypes = [pointer, size, pointer, size, integer, integer]
        self.lib.aceapex_compress.restype = ctypes.c_int64
        self.lib.aceapex_decompress_ex.argtypes = [pointer, size, pointer, size, integer, ctypes.c_uint]
        self.lib.aceapex_decompress_ex.restype = ctypes.c_int64

    def estimate_serialized_size(self, layout):
        return ACE_LENGTH.size + self.lib.aceapex_compress_bound(layout_size(layout))

    def serialize(self, src, dst, key):
        raw = dst.raw_data.data_ptr()
        size = self.lib.aceapex_compress(src.raw_data.data_ptr(), src.get_size(), raw + ACE_LENGTH.size,
                                         dst.get_size() - ACE_LENGTH.size, 13, 1)
        if not 0 < size <= dst.get_size() - ACE_LENGTH.size:
            raise ValueError(f"ACEAPEX compression returned {size}")
        ctypes.memmove(raw, ACE_LENGTH.pack(size), ACE_LENGTH.size)
        return ACE_LENGTH.size + size

    def deserialize(self, src, dst, key):
        if src.get_size() <= ACE_LENGTH.size:
            raise ValueError("ACEAPEX framed record is truncated")
        raw = src.raw_data.data_ptr()
        size, = ACE_LENGTH.unpack(ctypes.string_at(raw, ACE_LENGTH.size))
        if size != src.get_size() - ACE_LENGTH.size:
            raise ValueError("ACEAPEX framed record length mismatch")
        decoded = self.lib.aceapex_decompress_ex(raw + ACE_LENGTH.size, size,
                                                dst.raw_data.data_ptr(), dst.get_size(), 1, 1)
        if decoded != dst.get_size():
            raise ValueError(f"ACEAPEX checked decode returned {decoded}")
