"""Create exact raw, Zstd and ACEAPEX FS L2 seeds from a completed raw arm."""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from driver import l2_snapshot, save_json


MODES = ("raw", "zstd", "aceapex")
SCHEMA = 1


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_manifest(path):
    return json.loads(path.read_bytes())


def file_identity(path):
    info = path.stat()
    return (info.st_ino, info.st_dev, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def inspect_source(raw_dir, raw_run):
    from lmcache.v1.client.chunk_hashes import lmcache_chunk_hashes
    from lmcache.v1.distributed.key_codec import decode_fs_filename, encode_fs_filename

    observed, staging = l2_snapshot(raw_dir)
    declared_path = raw_run / "prefilled-files.json"
    declared = read_manifest(declared_path)
    result = read_manifest(raw_run / "result.json")
    invocation = read_manifest(raw_run / "invocation.json")
    manifest_path = raw_run / "tokenized-workload.json"
    prompt_source = manifest_path.read_bytes()
    workload = json.loads(prompt_source)
    measured = result["phase"] == "complete" and result["arenas"] and all(
        row["offered"] == row["verified_l2_hits"] and row["l2_inventory_unchanged"] for row in result["arenas"])
    prepared = (result["phase"] == "seed-preparation-complete" and not result["arenas"]
                and result["seed_warmup_distinct_confirmed_l2_hits"] == 3)
    if invocation["mode"] != "raw" or not (measured or prepared):
        raise ValueError("seed source must be raw and have passed its filesystem L2 controls")
    if staging or not observed or observed != declared or sum(observed.values()) != result["l2_file_bytes"]:
        raise ValueError("raw source files differ from the verified first-arm inventory")
    if digest(prompt_source) != result["tokenized_workload_sha256"]:
        raise ValueError("raw source tokenized workload SHA-256 mismatch")
    engine = invocation["vllm"]
    if engine[1] != "serve" or engine[engine.index("--dtype") + 1] != "bfloat16":
        raise ValueError("seed replay supports only single-rank BF16 vLLM serve")
    model_path = engine[2]
    revision = engine[engine.index("--revision") + 1]
    chunk_size = workload["chunk_size"]
    chunks = workload["prefix_chunks"]
    hashes = {}
    for item in workload["items"]:
        prefix = item["shared_prefix_tokens"]
        if len(prefix) != chunk_size * chunks:
            raise ValueError("raw source prompt has an incomplete prefix")
        chain = lmcache_chunk_hashes(prefix, chunk_size)
        for index in range(chunks):
            chunk_hash = chain[index * 32:(index + 1) * 32]
            if len(chunk_hash) != 32 or chunk_hash in hashes:
                raise ValueError("raw source workload hashes are incomplete or duplicate")
            hashes[chunk_hash] = (item["id"], index)

    records = {}
    ranks = set()
    raw_dir = raw_dir.resolve()
    for name in observed:
        path = raw_dir / name
        if path.parent != raw_dir or path.is_symlink():
            raise ValueError("seed source must have only flat canonical FS files")
        key = decode_fs_filename(name)
        tags = key.identity.tags
        if (encode_fs_filename(key) != name or key.model_name != model_path or key.object_group_id != 0
                or key.cache_salt or tags.get("kv_dtype") != "bf16" or tags.get("revision") != revision):
            raise ValueError(f"FS key format/model/revision/group mismatch: {name}")
        if key.chunk_hash not in hashes:
            raise ValueError(f"FS key does not belong to the verified workload: {name}")
        records[name] = hashes.pop(key.chunk_hash)
        ranks.add(key.kv_rank)
    if hashes or len(ranks) != 1 or len(observed) != result["files_in_l2"]:
        raise ValueError("seed source does not cover exactly the single-rank workload")
    metadata = {
        "model_path": model_path,
        "served_model": engine[engine.index("--served-model-name") + 1],
        "revision": revision,
        "chunk_size": chunk_size,
        "prefix_chunks": chunks,
        "hash_algorithm": "blake3",
        "input_sha256": workload["source_sha256"],
        "tokenized_workload_sha256": digest(prompt_source),
        "raw_result_sha256": digest((raw_run / "result.json").read_bytes()),
        "raw_inventory_sha256": digest(declared_path.read_bytes()),
    }
    return observed, records, metadata


class MemoryBytes:
    """Expose byte buffers using the same methods as the local ACEAPEX serde."""

    def __init__(self, size_or_data):
        self.buffer = ctypes.create_string_buffer(size_or_data) if isinstance(size_or_data, int) else (
            ctypes.create_string_buffer(size_or_data, len(size_or_data)))
        self.raw_data = self

    def data_ptr(self):
        return ctypes.addressof(self.buffer)

    def get_size(self):
        return len(self.buffer)


def bytes_of(memory, size):
    return ctypes.string_at(memory.data_ptr(), size)


def create_bundle(raw_dir, raw_run, output, ace_path):
    from serde_codec import ACE_LENGTH, AceSerde, ByteSplitZstd, check_bf16_size

    source = raw_dir.resolve()
    destination = output.resolve()
    if destination == source or source in destination.parents:
        raise ValueError("seed bundle must be outside the raw adapter directory")
    initial, indexed, metadata = inspect_source(raw_dir, raw_run)
    identities = {name: file_identity(raw_dir / name) for name in initial}
    ace = AceSerde(ace_path)
    zstd = ByteSplitZstd()
    if output.exists():
        raise FileExistsError("choose a new --output bundle directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".seed-", dir=output.parent) as scratch:
        bundle = Path(scratch) / "bundle"
        for mode in MODES:
            (bundle / mode).mkdir(parents=True)
        records = []
        for name, size in sorted(initial.items()):
            check_bf16_size(size)
            source_path = raw_dir / name
            raw = source_path.read_bytes()
            if len(raw) != size or file_identity(source_path) != identities[name]:
                raise RuntimeError(f"raw seed file changed while reading: {name}")
            raw_hash = digest(raw)
            ace_source = MemoryBytes(raw)
            ace_staging = MemoryBytes(ACE_LENGTH.size + ace.lib.aceapex_compress_bound(size))
            ace_count = ace.serialize(ace_source, ace_staging, None)
            outputs = {"raw": raw, "zstd": zstd.encode(raw), "aceapex": bytes_of(ace_staging, ace_count)}
            item_id, chunk_index = indexed[name]
            record = {"name": name, "item_id": item_id, "chunk_index": chunk_index}
            for mode, data in outputs.items():
                path = bundle / mode / name
                path.write_bytes(data)
                stored = path.read_bytes()
                if stored != data:
                    raise ValueError(f"seed file write failed: {mode}/{name}")
                if mode == "aceapex":
                    decoded = MemoryBytes(size)
                    ace.deserialize(MemoryBytes(stored), decoded, None)
                    decoded = bytes_of(decoded, size)
                elif mode == "zstd":
                    decoded = zstd.decode(stored, size)
                else:
                    decoded = stored
                if decoded != raw or digest(decoded) != raw_hash:
                    raise ValueError(f"checked seed decode differs: {mode}/{name}")
                record[mode] = {"bytes": len(stored), "sha256": digest(stored)}
            records.append(record)

        latest = {name: file_identity(raw_dir / name) for name in initial}
        if latest != identities or l2_snapshot(raw_dir) != (initial, 0):
            raise RuntimeError("raw seed file set changed before publication")
        manifest = {
            "schema": SCHEMA, "source": metadata, "files": records,
            "total_bytes": {mode: sum(row[mode]["bytes"] for row in records) for mode in MODES},
        }
        save_json(bundle / "seed-manifest.json", manifest)
        if output.exists():
            raise FileExistsError("seed bundle path changed before publication")
        bundle.rename(output)
    print(json.dumps({"files": len(records), "checked_roundtrip": len(records) * len(MODES),
                      "total_bytes": manifest["total_bytes"], "manifest": str(output / "seed-manifest.json")}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", required=True, type=Path)
    parser.add_argument("--raw-run", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--ace-library", required=True, type=Path)
    args = parser.parse_args()
    create_bundle(args.raw_dir, args.raw_run, args.output, args.ace_library)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as failure:
        sys.exit(f"{type(failure).__name__}: {failure}")
