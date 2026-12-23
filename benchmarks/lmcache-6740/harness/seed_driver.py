"""Run the usual TTFT arenas on a verified, already-populated FS L2."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

from driver import (
    VERSION, audit_arena, completion_body, json_bytes, l2_snapshot, load_prompts,
    plan_offer, positive_float, positive_integer, prefill, rates, request_json, save_json,
    serve_arena, stream_completion, summarize, wait_for_files,
)
from seed_transcode import MODES, SCHEMA, digest


WARM_COUNT = 3


def save_rows(path, rows):
    path.write_bytes(b"".join(json_bytes(row) + b"\n" for row in rows))


def verify_seed(args, workload, token_sha):
    raw_manifest = args.seed_manifest.read_bytes()
    manifest = json.loads(raw_manifest)
    source = {
        "model_path": args.engine_model_path,
        "served_model": args.model,
        "revision": args.revision,
        "tokenized_workload_sha256": token_sha,
        "input_sha256": workload["source_sha256"],
        "chunk_size": args.chunk_size,
        "prefix_chunks": args.prefix_chunks,
        "hash_algorithm": "blake3",
    }
    if manifest["schema"] != SCHEMA or any(manifest["source"].get(k) != v for k, v in source.items()):
        raise ValueError("seed manifest model path, revision, tokenizer, or workload does not match")
    inventory = {}
    for row in manifest["files"]:
        name = row["name"]
        if Path(name).name != name or name in inventory:
            raise ValueError("seed manifest contains a duplicate or non-flat FS key")
        path = args.l2_directory / name
        if path.is_symlink():
            raise ValueError("seeded filesystem adapter must contain ordinary files")
        with path.open("rb") as fd:
            current = hashlib.file_digest(fd, "sha256").hexdigest()
        entry = row[args.seed_mode]
        if current != entry["sha256"]:
            raise ValueError(f"seed file SHA-256 mismatch: {name}")
        inventory[name] = entry["bytes"]
    expected_count = len(workload["items"]) * args.prefix_chunks
    if (len(inventory) != expected_count or sum(inventory.values()) != manifest["total_bytes"][args.seed_mode]
            or l2_snapshot(args.l2_directory) != (inventory, 0)):
        raise ValueError("seed files do not match the L2 inventory for this workload")
    return inventory, digest(raw_manifest)


def offsets(args):
    return (args.lmcache_log.stat().st_size, args.vllm_log.stat().st_size if args.vllm_log else 0)


def clear_l1(args):
    confirmation = request_json(args.lmcache_http_port, "/cache/clear", {"tier": "l1"}, args.request_timeout)
    if confirmation.get("cleared", {}).get("tier") != "l1":
        raise RuntimeError("LMCache did not confirm L1 clear")
    return confirmation


def warm(args, workload):
    if len(workload["items"]) < WARM_COUNT:
        raise ValueError(f"seed replay requires {WARM_COUNT} distinct warmup prefixes")
    clear_l1(args)
    before = offsets(args)
    rows = []
    for item in workload["items"][:WARM_COUNT]:
        prompt = item["shared_prefix_tokens"] + workload["measured_suffix_tokens"]
        body = json_bytes(completion_body(args.model, prompt, workload["seed"], True))
        row = stream_completion(args.vllm_port, body, args.prefill_timeout, time.monotonic_ns(), item["id"])
        rows.append(row)
    audit_arena(args, rows, *before)
    save_rows(args.output / "warmup-untimed.jsonl", rows)
    if not all(row["verified_l2_hit"] for row in rows):
        raise RuntimeError("seeded warmup did not restore all three prefixes from filesystem L2")


def initialize(args):
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output / "tokenized-workload.json").exists():
        raise ValueError("--output already contains an earlier run")
    return load_prompts(args)


def initial_result(args, workload, token_sha, inventory):
    save_json(args.output / "prefilled-files.json", inventory)
    count = len(inventory)
    stored_bytes = sum(inventory.values())
    unique_tokens = count * args.chunk_size
    return {
        "schema": VERSION, "model": args.model, "phase": "prefill-complete",
        "tokenized_workload_sha256": token_sha, "input_sha256": workload["source_sha256"],
        "files_in_l2": count, "unique_prefix_tokens_in_l2": unique_tokens,
        "l2_file_bytes": stored_bytes, "l2_bytes_per_unique_prefix_token": stored_bytes / unique_tokens,
        "seed_warmup_distinct_confirmed_l2_hits": WARM_COUNT, "arenas": [],
    }


def prepare(args):
    if not args.l2_directory.is_dir() or l2_snapshot(args.l2_directory) != ({}, 0):
        raise ValueError("seed preparation needs an existing empty raw FS directory")
    workload, token_sha = initialize(args)
    prefill(args, workload)
    inventory = wait_for_files(args, len(workload["items"]) * args.prefix_chunks)
    warm(args, workload)
    if l2_snapshot(args.l2_directory) != (inventory, 0):
        raise RuntimeError("raw L2 inventory changed during seeded preparation")
    result = initial_result(args, workload, token_sha, inventory)
    result["phase"] = "seed-preparation-complete"
    save_json(args.output / "result.json", result)
    print(json_bytes(result).decode("utf-8"), flush=True)


def run(args):
    workload, token_sha = initialize(args)
    inventory, seed_sha = verify_seed(args, workload, token_sha)
    warm(args, workload)
    result = initial_result(args, workload, token_sha, inventory)
    result.update(seed_mode=args.seed_mode, seed_manifest_sha256=seed_sha)
    save_json(args.output / "result.json", result)
    for index, rate in enumerate(args.rates):
        plan = plan_offer(args, workload, rate)
        cleared = clear_l1(args)
        before = offsets(args)
        start, rows = serve_arena(args, plan)
        audit_arena(args, rows, *before)
        log = args.output / f"arena-{index:02d}.jsonl"
        save_rows(log, rows)
        summary = summarize(args, rate, rows, start)
        summary.update(requests_log=log.name, lmcache_log_start_byte=before[0], l1_clear=cleared,
                       l2_inventory_unchanged=l2_snapshot(args.l2_directory) == (inventory, 0))
        result["arenas"].append(summary)
        result["phase"] = "arenas-in-progress"
        save_json(args.output / "result.json", result)
        print(json_bytes(summary).decode("utf-8"), flush=True)
        if not summary["l2_inventory_unchanged"]:
            raise RuntimeError("seeded L2 inventory changed during measurement")
    result["phase"] = "complete"
    save_json(args.output / "result.json", result)
    if any(row["verified_l2_hits"] != row["offered"] and
           row["offered_rps"] not in args.diagnostic_rates for row in result["arenas"]):
        raise RuntimeError("one or more seeded requests lacked a verified L2 hit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("bench", "prepare"))
    for field in ("l2-directory", "lmcache-log", "workload", "output"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    parser.add_argument("--seed-manifest", type=Path)
    parser.add_argument("--vllm-log", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--engine-model-path")
    parser.add_argument("--revision")
    parser.add_argument("--seed-mode", choices=MODES)
    parser.add_argument("--vllm-port", type=positive_integer, required=True)
    parser.add_argument("--lmcache-http-port", type=positive_integer, required=True)
    parser.add_argument("--slo-ms", type=positive_float)
    parser.add_argument("--rates", type=rates)
    parser.add_argument("--diagnostic-rates", type=rates, default=[])
    parser.add_argument("--chunk-size", type=positive_integer, default=128)
    parser.add_argument("--prefix-chunks", type=positive_integer, default=2)
    parser.add_argument("--prefill-workers", type=positive_integer, default=2)
    parser.add_argument("--max-workers", type=positive_integer, default=32)
    parser.add_argument("--prefill-timeout", type=positive_float, default=350)
    parser.add_argument("--request-timeout", type=positive_float, default=120)
    parser.add_argument("--log-timeout", type=positive_float, default=8)
    args = parser.parse_args()
    if args.command == "prepare":
        args.slo_ms = args.slo_ms or 1000
        prepare(args)
    else:
        if not all((args.seed_manifest, args.seed_mode, args.engine_model_path, args.revision, args.slo_ms, args.rates)):
            parser.error("bench needs --seed-manifest, --seed-mode, --engine-model-path, --revision, --slo-ms and --rates")
        run(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as failure:
        sys.exit(f"{type(failure).__name__}: {failure}")
