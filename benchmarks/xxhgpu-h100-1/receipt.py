"""Check a single driver invocation. R=15. Refuse silent failures before the next case."""
from pathlib import Path
import re
import sys
def verify(name, lines):
    if name not in ("chr1_ragpu.aet","chr1_def.aet","sil_ragpu.aet","sil_def.aet"):
        raise ValueError('unknown case')
    n,digest=(253935557,'6717ffebd3c5a5e2') if name.startswith('chr1') else (211947520,'ae64365ab6a96975')
    bs=65536 if 'ragpu' in name else 1048576
    if len(lines)!=11 or lines[0]!=f'XG {name} archive {Path(name).stat().st_size} B, original {n} B, block {bs}, header XXH3 {digest}, host split XXH3 equal':
        raise ValueError("header mismatch")
    if lines[1]!='XG output == original, status 0' or 'median of 15' not in lines[2] or 'decode without check' not in lines[3] or not lines[4].startswith('XG terms:'):
        raise ValueError('baseline check')
    expected=['A step 1048576','A step 65536',f'B block {bs}','B block 65536']
    for label,row in zip(expected,lines[5:9]):
        if not row.startswith(f'XG {label}:') or not row.endswith('clean err 0/0 status 0 | controls caught 5/5'):
            raise ValueError('failed control')
    if not lines[9].startswith('XG nvCOMP zstd') or not lines[9].endswith('output == original') or lines[10]!='XG done '+name:
        raise ValueError('failed nvCOMP or incomplete case')
if __name__=='__main__':
    verify(sys.argv[1],[l for l in sys.stdin.read().splitlines() if l.startswith('XG ')])
