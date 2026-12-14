#!/usr/bin/env python3
"""Add warm-up and raw samples to the pinned GPU-A1 comparison driver."""

import sys
from pathlib import Path


source, output = map(Path, sys.argv[1:])
text = source.read_text(encoding='utf-8')
before = 'for (int r = 0; r < 2; r++) if (!fn()) return false;'
after = 'p50a = pct(a, .5); p50b = pct(b, .5); p99 = pct(all, .99); return true;'
if text.count(before) != 1 or text.count(after) != 1:
    raise SystemExit('pinned GPU-A1 comparison function changed')
text = text.replace(before, 'const double warm_start = now_s();\n'
                   '    do { if (!fn()) return false; } while (now_s() - warm_start < 0.25);')
text = text.replace(after, 'for (auto t : a) printf("A1SAMPLE\\tA\\t%.12f\\n", t);\n'
                   '    for (auto t : b) printf("A1SAMPLE\\tB\\t%.12f\\n", t);\n    ' + after)
output.write_text(text, encoding='utf-8')
