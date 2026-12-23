import gzip, hashlib, json, sys
from pathlib import Path
src=Path(sys.argv[1])
dest=Path(sys.argv[2])
files=[p for p in src.iterdir() if p.is_file() and p.name!="remote-sha256.txt"]+sorted((src/"attempts").glob("*.jsonl"))
manifest=[{"path":p.relative_to(src).as_posix(),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(files)]
(dest/"receipt-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
with (dest/"timing-samples.jsonl.gz").open("wb") as stream:
    with gzip.GzipFile(fileobj=stream,mode="wb",filename="",mtime=0) as compressed:
        for path in sorted((src/"attempts").glob("*.jsonl")):
            events=[json.loads(line) for line in path.read_text().splitlines()]
            assert events[-1]["status"]=="CLEAN"
            for event in events[1:-1]:
                assert event["kind"]=="sample"
                sample={"cell":events[0]["name"],"attempt":events[0]["attempt"],"archive_sha256":events[0]["archive_sha256"],**event["sample"]}
                compressed.write((json.dumps(sample,separators=(",",":"))+"\n").encode())
