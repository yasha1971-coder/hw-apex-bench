#!/usr/bin/env python3
"""Map perf annotate samples to the stock fast 7 AVX2 assembly regions."""

from collections import Counter
import json
from pathlib import Path
import re
import sys


REGIONS = {
    "token_parse": [(0x10434, 0x1045a), (0x10495, 0x10495), (0x10508, 0x1052b),
                    (0x10535, 0x10538), (0x1059c, 0x105a3), (0x116c9, 0x11703),
                    (0x117ab, 0x117c8), (0x1186f, 0x11872), (0x11889, 0x1188d)],
    "bounds_and_guards": [(0x103c4, 0x10431), (0x10483, 0x1048c), (0x104f2, 0x104f7),
                          (0x1053e, 0x1056a), (0x10582, 0x10582), (0x10588, 0x10596),
                          (0x105a9, 0x105cb), (0x11200, 0x11209), (0x11242, 0x11257),
                          (0x117cc, 0x117de)],
    "literal_copy": [(0x10460, 0x10480), (0x10570, 0x1057e), (0x10585, 0x10585),
                     (0x11180, 0x11196), (0x114d8, 0x11522)],
    "match_copy": [(0x10492, 0x10492), (0x10498, 0x104e0), (0x104e6, 0x104e6),
                   (0x105d1, 0x10623), (0x113a8, 0x113f3)],
    "loop": [(0x104e2, 0x104e2), (0x104e9, 0x104ec), (0x104fd, 0x10502),
             (0x1052d, 0x10531), (0x10626, 0x1063f)],
}


def sample_counts(annotation):
    text = annotation.read_text()
    counts = Counter()
    for hit in re.finditer(r"^\s*(\d+)\s*:\s*([0-9a-f]+):", text, re.MULTILINE):
        count, address = int(hit[1]), int(hit[2], 16)
        labels = [name for name, spans in REGIONS.items() if any(begin <= address <= end for begin, end in spans)]
        if len(labels) > 1:
            raise ValueError(f"ambiguous address {address:x}")
        counts[labels[0] if labels else "other"] += count
    claimed = re.search(r"\((\d+) samples, percent: local hits\)", text)
    if claimed is None or sum(counts.values()) != int(claimed[1]):
        raise ValueError("incomplete perf annotate samples")
    return dict(counts)


if __name__ == "__main__":
    print(json.dumps(sample_counts(Path(sys.argv[1])), sort_keys=True))
