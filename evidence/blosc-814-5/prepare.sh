#!/usr/bin/env bash
set -euo pipefail
work=$(cd "$1" && pwd)
prior=$(cd "$2" && pwd)
python=$3
expected=e9604fb2c7edfec8b77fa5b15729d1a9ff16d4204f76b72143509f2f7e85e7de
actual=$(sha256sum "$prior/build/blosc/libblosc2.so" | cut -d' ' -f1)
[[ "$actual" = "$expected" ]]
ln -s "$prior/inputs" "$work/inputs"
ln -s "$prior/build" "$work/build"
cc -O3 -std=c11 -Wall -Wextra -Werror -I"$prior/source/include" "$work/bench.c" \
   -L"$prior/build/blosc" -Wl,-rpath,"$prior/build/blosc" -lblosc2 -o "$work/bench"
"$python" - "$work" <<'PY'
import hashlib,json,os,pathlib,subprocess,sys
w=pathlib.Path(sys.argv[1]); inputs=json.loads((w/'inputs.json').read_text())['inputs']
for i in inputs:
 p=w/'inputs'/i['file']; assert p.stat().st_size==i['bytes']; assert hashlib.sha256(p.read_bytes()).hexdigest()==i['sha256']
plans={1:['blizz','blizz:256k'],2:['blizz','blizz:256k'],5:['blizz','blosclz:256k:shuffle','lz4:256k:shuffle']}
env={k:v for k,v in os.environ.items() if not k.startswith('BLOSC')}; env.update({'BLIZZ_BENCH_VERIFY_ONLY':'1','LC_ALL':'C','LD_LIBRARY_PATH':str(w/'build/blosc')})
with (w/'smoke-grid.jsonl').open('x') as out:
 for i in inputs:
  for level,modes in plans.items():
   text=subprocess.check_output(['taskset','-c','0',str(w/'bench'),str(w/'inputs'/i['file']),'2',str(level),*modes],env=env,text=True); row=json.loads(text)
   assert row['verify_only'] and row['input_bytes']==i['bytes'] and row['clevel']==level; assert len(row['lanes'])==len(modes)
   assert all(lane['byte_equal'] and lane['deterministic'] for lane in row['lanes']); out.write(json.dumps({'input_id':i['id'],'clevel':level,'bench':row},sort_keys=True)+'\n')
print('PREPARE PASS: five exact inputs, 35 deterministic byte-equal checks')
PY
sha256sum "$work/bench" "$work/build/blosc/libblosc2.so" "$work/bench.c" "$work/run.py" "$work/inputs.json" "$work/prepare.sh" "$work/reduce.py" "$work/classify_blizz.py"
