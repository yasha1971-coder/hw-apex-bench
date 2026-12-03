#!/usr/bin/env python3
# lb_table.py - ZSTD-LITBUF-5098 table from lb_run.sh's log: per cell and build, D = median MB/s over the rounds, and the median
# of the per-round ratios against the 64 KiB build (dev's default). Checks: sha256 of every run equals the input's (else FAIL),
# A/A (lb64k_aa against lb64k) within 2 % in every cell, the 64-byte control slower than 64 KiB in the stream mode.
# Usage: lb_table.py <log> [markdown out]
import sys, statistics as st, collections, re
log = sys.argv[1]
want = {}; rows = []
for l in open(log):
    if l.startswith('env '):
        m = re.search(r'want silesia (\w+) enwik8 (\w+)', l); want = {'silesia.ref.tar': m.group(1), 'enwik8': m.group(2)}
    if l.startswith('LBRUN'):
        p = l.rstrip('\n').split('\t'); rows.append(p[1:])
B = ['lb64', 'lb4k', 'lb16k', 'lb64k', 'lb64k_aa', 'lb128k', 'presplit']
NAME = {'lb64': '64 B', 'lb4k': '4 KiB', 'lb16k': '16 KiB', 'lb64k': '64 KiB (dev)', 'lb64k_aa': '64 KiB copy (A/A)', 'lb128k': '128 KiB', 'presplit': 'before split (0a794f5af)'}
by = collections.defaultdict(dict); dsize = {}; badsha = []
for f, lv, m, r, b, sec, mbs, sha, ds in rows:
    if sha != want.get(f): badsha.append((f, lv, m, r, b, sha))
    by[(f, lv, m, r)][b] = float(mbs) if mbs != 'ERR' else float('nan'); dsize[b] = ds
cells = sorted({(f, lv, m) for f, lv, m, r in by}, key=lambda c: (c[0], int(c[1]), ['oneshot', 'stream', 'stable'].index(c[2])))
out = []; aa_bad = []; ctl_ok = []; summary = collections.defaultdict(list)
out.append('| data | level | mode | ' + ' | '.join(NAME[b] for b in B) + ' |')
out.append('|' + '---|' * (3 + len(B)))
for c in cells:
    rs = [by[(c[0], c[1], c[2], r)] for r in sorted({k[3] for k in by if k[:3] == c}, key=int)]
    cellv = []
    for b in B:
        d = st.median(x[b] for x in rs); q = st.median(x[b] / x['lb64k'] for x in rs); summary[(b, c[2])].append(q)
        cellv.append(f'{d:.0f} ({100*(q-1):+.1f} %)' if b != 'lb64k' else f'{d:.0f}')
        if b == 'lb64k_aa' and abs(q - 1) > 0.02: aa_bad.append((c, q))
        if b == 'lb64' and c[2] == 'stream': ctl_ok.append(q < 1)
    out.append(f'| {c[0]} | {c[1]} | {c[2]} | ' + ' | '.join(cellv) + ' |')
out.append('')
out.append('sizeof(ZSTD_DCtx), B: ' + ', '.join(f'{NAME[b]} {dsize[b]}' for b in B))
out.append('')
out.append('Median over cells of the ratio to 64 KiB (D, %): ' + '; '.join(
    f'{NAME[b]}: ' + ', '.join(f'{m} {100*(st.median(summary[(b, m)])-1):+.1f}' for m in ['oneshot', 'stream', 'stable']) for b in B if b != 'lb64k'))
out.append('')
out.append(f'Checks: sha256 of every run = input: {"yes" if not badsha else "NO " + str(badsha[:3])}; '
           f'A/A within 2 % in all {len(cells)} cells: {"yes" if not aa_bad else "NO " + str(aa_bad)}; '
           f'64 B slower than 64 KiB in stream mode: {sum(ctl_ok)}/{len(ctl_ok)} cells')
txt = '\n'.join(out); print(txt)
if len(sys.argv) > 2: open(sys.argv[2], 'w').write(txt + '\n')
