"""Untimed fresh-reader and retained-reader qualification."""
from hashlib import sha256
import json
from pathlib import Path


def verify_phases(source, opener, read_range):
    raw = Path(source).read_bytes()
    # All mixed fixtures share a prefix even if an adapter extends its tail.
    size = min(len(raw), (4 * 1024 + 36) * 1024)
    length = min(4096, size)
    end = size - length
    offsets = list(dict.fromkeys((end, 0, end // 2)))
    trace = [(p, length) for p in offsets]

    def check(reader, offset, count):
        if read_range(reader, offset, count) != raw[offset:offset + count]:
            raise ValueError(f"region mismatch at {offset}+{count}")

    for offset, count in trace:
        with opener() as reader:
            check(reader, offset, count)
    with opener() as reader:
        for _ in range(2):  # prepare once, then verify identical trace
            for offset, count in trace:
                check(reader, offset, count)
    return {
        "trace": trace, "trace_sha256": sha256(json.dumps(trace).encode()).hexdigest(),
        "first_checks": len(trace), "repeat_checks": len(trace),
        "timings_collected": False,
    }
