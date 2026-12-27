import sys,json
from pathlib import Path
from statistics import median
from reduce import result_table
w=Path(sys.argv[1])
rows, vals, gates,status = result_table(w,w/"results")
ids=[r["id"] for r in json.loads((w/"inputs.json").read_text())["inputs"]]
codecs=["blizz1","blizz2","blosclz5","lz45"]
for mode in ("1","8","8x1"):
    ratios=[vals[i,c,262144,mode]["D"]/vals[i,c,131072,mode]["D"] for i in ids for c in codecs]
    print(mode,"256/128",float(median(ratios)),sum(r>1 for r in ratios),len(ratios))
for i in ids:
    ratios=[vals[i,c,b,"8x1"]["D"]/vals[i,c,b,"8"]["D"] for c in codecs for b in (131072,262144)]
    print(i,"8x1/1x8",float(median(ratios)),sum(r>1 for r in ratios),len(ratios))
print("max D A/A",max(g["spreads_percent"]["D"] for g in gates))
