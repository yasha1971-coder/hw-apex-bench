#!/usr/bin/env python3
"""Untimed exact BGZF fixture and rapidgzip index preparation."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

import rapidgzip

RAW_SIZE = 253935557
G = 16384
READ = 4096
PINS = {
    "raw_path": (RAW_SIZE, "04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0"),
    "archive_path": (82264992, "046e714000dbce0611bbefbd1fbe70ab0b95c10e537abc0365328d2ab51ace5f"),
    "gzi_path": (247976, "eb1fe3d4904a51320583be4b247cbfcb6da20b6196b4cb8b70ed4326d99d1ac6"),
    "derived_gzi_path": (247992, "f8bcef681e0669080620e11ba8d6f5d0359878e475c37fa5891d0e36badaf17e"),
    "region_time_path": (4128520, "4157fed3edf4ebfad8e10a76b0055d53ec5e53abc5bc0e54437b9301dccd8b02"),
    "offsets_path": (9520, "df204b4863f3373bc84b6522fa6fb5652d58036630ee33535e42f8e176e26cc2"),
}
RAPID_SHA = "ba30f98020d63de5eb29b2c77baf0d93ad0e23f5decdecd455b84a05390fc419"
EMPTY_BGZF = bytes.fromhex("1f8b08040000000000ff0600424302001b0003000000000000000000")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_info(path):
    with path.open("rb") as stream:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def data_info(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def check_pin(name, path):
    row = file_info(path)
    require((row["bytes"], row["sha256"]) == PINS[name], f"wrong historical input {name}")
    return row


def bgzf_members(data):
    c, u = 0, 0
    pairs = []
    while c < len(data):
        require(data[c:c+4] == b"\x1f\x8b\x08\x04" and data[c+10:c+16] == b"\x06\x00BC\x02\x00",
                f"noncanonical BGZF header at {c}")
        bsize = struct.unpack_from("<H", data, c+16)[0] + 1
        require(28 <= bsize <= 65536 and c+bsize <= len(data), "invalid BGZF member size")
        size = struct.unpack_from("<I", data, c+bsize-4)[0]
        if size == 0:
            require(data[c:] == EMPTY_BGZF, "unexpected final BGZF member")
            return pairs, c, u
        require(size == min(G, RAW_SIZE-u), "BGZF member uncompressed geometry differs")
        pairs.append((c,u))
        c += bsize
        u += size
    raise ValueError("missing terminal BGZF member")


def reader(path, archive, mode, chunk=G):
    source = str(path) if mode.startswith("pread") or mode.startswith("native") else io.BytesIO(archive)
    kwargs = {"chunk_size": chunk}
    if mode.endswith("-1"):
        kwargs["parallelization"] = 1
    if mode.startswith("bytesio"):
        kwargs["io_read_method"] = rapidgzip.IOReadMethod.LOCKED_READ_AND_SEEK
    return rapidgzip.RapidgzipFile(source, **kwargs)


def complete_map(r):
    points = r.block_offsets()
    require(r.block_offsets_complete() and r.file_type() == "BGZF", "incomplete or non-BGZF rapidgzip index")
    return points


def geometry(points, expected):
    require(all(expected.get(k) == v for k,v in points.items()), "rapidgzip position not a BGZF member or EOF")
    gaps = [b-a for a,b in zip(sorted(points.values()), sorted(points.values())[1:])]
    return {"points": len(points), "missing_points": len(set(expected)-set(points)),
            "missing_raw_offsets": [expected[k] for k in sorted(set(expected)-set(points))] if len(set(expected)-set(points)) <= 4 else None,
            "max_raw_gap": max(gaps)}


def check_restore(r, original):
    r.seek(0)
    digest = hashlib.sha256()
    offset = 0
    while offset < len(original):
        got = r.read(min(1<<20, len(original)-offset))
        require(got and got == original[offset:offset+len(got)], f"full restoration differs at {offset}")
        digest.update(got)
        offset += len(got)
    require(offset == len(original) and r.read(1) == b"", "restoration length differs")
    require(digest.hexdigest() == PINS["raw_path"][1], "restoration SHA differs")
    return {"bytes":offset,"sha256":digest.hexdigest(),"byte_equal":True}


def export_trial(r, index_format):
    out = io.BytesIO()
    try:
        r.export_index(out, index_format=index_format)
    except ValueError as exc:
        return {"success":False,"error":str(exc)}
    return {"success":True, **data_info(out.getvalue())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("bgzf", type=Path)
    parser.add_argument("gzi", type=Path)
    parser.add_argument("region_time", type=Path)
    parser.add_argument("offsets", type=Path)
    parser.add_argument("work",type=Path)
    parser.add_argument("ram",type=Path)
    args=parser.parse_args()
    require(rapidgzip.__version__=="0.16.2" and os.sched_getaffinity(0)=={2}, "wrong rapidgzip or CPU affinity")
    require(file_info(Path(rapidgzip.__file__))["sha256"]==RAPID_SHA, "wrong extension binary")
    for key,path in (("raw_path",args.raw),("archive_path",args.bgzf),("gzi_path",args.gzi),("region_time_path",args.region_time),("offsets_path",args.offsets)):
        check_pin(key,path)
    require(args.ram.parent.resolve()==Path("/dev/shm") and not args.ram.exists(), "invalid or existing private tmpfs directory")
    args.ram.mkdir(mode=0o700)
    work=args.work.resolve(strict=True)
    paths={"raw_path":args.raw.resolve(),"archive_path":args.ram/"chr1.bgzf","gzi_path":args.ram/"chr1.bgzf.gzi",
           "derived_gzi_path":args.ram/"chr1.eof.gzi","native_index_path":args.ram/"native-16k.indexed-gzip",
           "region_time_path":args.region_time.resolve(),"offsets_path":args.offsets.resolve()}
    shutil.copyfile(args.bgzf, paths["archive_path"])
    shutil.copyfile(args.gzi, paths["gzi_path"])
    check_pin("archive_path",paths["archive_path"])
    check_pin("gzi_path",paths["gzi_path"])
    require(subprocess.check_output(["findmnt","-n","-o","FSTYPE","--target",str(paths["archive_path"])],text=True).strip()=="tmpfs", "archive is not on tmpfs")
    archive=paths["archive_path"].read_bytes(); gzi=paths["gzi_path"].read_bytes(); original=paths["raw_path"].read_bytes()
    # Stream across members instead of repeatedly copying the unused suffix
    # of a 15,499-member buffer in gzip.decompress().
    with gzip.GzipFile(fileobj=io.BytesIO(archive),mode="rb") as decoded:
        check_restore(decoded,original)
    members, eof_start, raw_size=bgzf_members(archive)
    require(raw_size==RAW_SIZE and len(members)==15499, "physical member count differs")
    n=struct.unpack_from("<Q",gzi)[0]
    require(len(gzi)==8+16*n and list(struct.iter_unpack("<QQ",gzi[8:]))==members[1:], "HTSlib .gzi differs from physical member starts")
    # rapidgzip 0.16.2 omits the last stored GZI pair. Append the actual empty
    # BGZF EOF member start so every data-member start is retained. The original
    # HTSlib sidecar and archive remain byte-identical.
    derived=struct.pack("<Q",n+1)+gzi[8:]+struct.pack("<QQ",eof_start,RAW_SIZE)
    paths["derived_gzi_path"].write_bytes(derived)
    check_pin("derived_gzi_path",paths["derived_gzi_path"])
    expected={(c+18)*8:u for c,u in members}; expected[len(archive)*8]=RAW_SIZE
    with reader(paths["archive_path"],archive,"pread-1") as r:
        r.import_index(io.BytesIO(gzi))
        original_geometry=geometry(complete_map(r),expected)
    require(original_geometry["missing_points"]==1 and original_geometry["missing_raw_offsets"]==[members[-1][1]], "original GZI behavior differs")
    primary={}
    for mode in ("pread-1","pread-default","bytesio-1","bytesio-default"):
        with reader(paths["archive_path"],archive,mode) as r:
            r.import_index(io.BytesIO(derived))
            points=complete_map(r);require(points==expected,"derived GZI lost a physical member")
            primary[mode]={"geometry":geometry(points,expected),"restore":check_restore(r,original)}
            if mode=="pread-1":
                primary[mode]["export_after_import"]={"indexed_gzip":export_trial(r,rapidgzip.IndexFormat.INDEXED_GZIP),
                                                        "gztool":export_trial(r,rapidgzip.IndexFormat.GZTOOL)}
    native={}
    for chunk in (G,8192):
        with reader(paths["archive_path"],archive,"pread-1",chunk) as r:
            points=complete_map(r); stats=geometry(points,expected)
            b=io.BytesIO(); r.export_index(b); native_bytes=b.getvalue()
            g=io.BytesIO(); r.export_index(g,index_format=rapidgzip.IndexFormat.GZTOOL); gztool_bytes=g.getvalue()
        for fmt,blob in (("indexed_gzip",native_bytes),("gztool",gztool_bytes)):
            with reader(paths["archive_path"],archive,"pread-1",chunk) as r:
                r.import_index(io.BytesIO(blob))
                require(complete_map(r)==points,"native export/import changed checkpoint geometry")
                restore=check_restore(r,original) if chunk==G and fmt=="indexed_gzip" else None
            stats[fmt]={**data_info(blob),"roundtrip_geometry_equal":True,"restore":restore}
        native[str(chunk)]=stats
        if chunk==G:
            paths["native_index_path"].write_bytes(native_bytes)
            (args.ram/"native-16k.gztool").write_bytes(gztool_bytes)
    command=[str(paths["region_time_path"]),str(paths["raw_path"]),"bgzf",str(paths["archive_path"]),str(paths["gzi_path"]),str(G),str(READ),str(paths["offsets_path"]),"check","1"]
    result=subprocess.run(command,capture_output=True,check=True,text=True)
    require(result.returncode==0,"native HTSlib check failed")
    files={key:file_info(path) for key,path in paths.items()}
    structural={"physical_data_members":len(members),"empty_terminal_at":eof_start,"raw_bytes":raw_size,"original_gzi_entries":n,
                "expected_rapidgzip_points":len(expected),"original_gzi_import":original_geometry,"primary":primary,"native":native,
                "rapidgzip_extension_sha256":RAPID_SHA,"python_version":sys.version,"rapidgzip_version":rapidgzip.__version__,
                "cpu_affinity":sorted(os.sched_getaffinity(0)),"tmpfs":True,"htslib_check_stdout":result.stdout.strip(),"htslib_check_stderr":result.stderr.strip()}
    manifest={**{key:str(value) for key,value in paths.items()},"files":files,"rapidgzip_extension_sha256":RAPID_SHA,
              "primary_points":len(expected),"native_points":native[str(G)]["points"],"structural":structural}
    (work/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    (work/"structural.json").write_text(json.dumps(structural,indent=2)+"\n",encoding="utf-8")
    print("PREPARE PASS: exact fixture, 15499 members, 15500 primary points, native index verified, all full restorations byte-equal")

if __name__=="__main__":
    main()
