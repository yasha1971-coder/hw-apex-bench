"""Verify first-token IDs and top-2 raw logits for one pre-seeded LMCache lane."""

import argparse
from collections import Counter
import json
from pathlib import Path
import time

from driver import audit_arena, completion_body, json_bytes, l2_snapshot, save_json, stream_completion
from first_token_top2 import REQUEST_OPTIONS
from seed_driver import initialize, offsets, clear_l1, verify_seed

SHA_MARKER = "HW_GATE_L1_SHA256_EQUAL "


def replay(args):
    workload, token_sha = initialize(args)
    inventory, seed_sha = verify_seed(args, workload, token_sha)
    before_clear = clear_l1(args)
    lm_start, vllm_start = offsets(args)
    rows = []
    with (args.output / "requests.jsonl").open("wb") as checkpoint:
        for index, item in enumerate(workload["items"]):
            prompt = item["shared_prefix_tokens"] + workload["measured_suffix_tokens"]
            query = completion_body(args.model, prompt, workload["seed"], True)
            query.update(REQUEST_OPTIONS)
            timeout = args.first_request_timeout if index == 0 else args.request_timeout
            row = stream_completion(args.vllm_port, json_bytes(query), timeout,
                                    time.monotonic_ns(), item["id"])
            rows.append(row)
            checkpoint.write(json_bytes(row) + b"\n")
            checkpoint.flush()
            if row["error"] or "first_token_top2" not in row:
                raise RuntimeError(f"{item['id']}: missing first-token raw logits: {row['error']}")
    audit_arena(args, rows, lm_start, vllm_start)
    (args.output / "verified-requests.jsonl").write_bytes(
        b"".join(json_bytes(row) + b"\n" for row in rows)
    )
    confirmed = sum(row["verified_l2_hit"] and any(row["vllm_retrieved_blocks"]) for row in rows)
    with args.lmcache_log.open("rb") as log:
        log.seek(lm_start)
        messages = log.read().decode("utf-8", errors="replace").splitlines()
    seen = Counter(msg[len(SHA_MARKER):] for msg in messages if msg.startswith(SHA_MARKER))
    expected = Counter(inventory.keys())
    save_json(args.output / "host-l1-sha-evidence.json", {"expected": dict(expected), "observed": dict(seen)})
    _, ending_sha = verify_seed(args, workload, token_sha)
    if seed_sha != ending_sha or l2_snapshot(args.l2_directory) != (inventory, 0):
        raise RuntimeError("The L2 seed changed during replay")
    if confirmed != len(rows) or seen != expected:
        raise RuntimeError(f"L2/RETRIEVE {confirmed}/{len(rows)}, live host SHA {sum(seen.values())}/{len(expected)}")
    save_json(args.output / "result.json", {
        "phase": "complete", "mode": args.seed_mode, "shared_seed_sha256": seed_sha,
        "tokenized_workload_sha256": token_sha, "input_sha256": workload["source_sha256"],
        "requests": len(rows), "confirmed_l2_and_retrieval": confirmed, "live_host_l1_equal": sum(seen.values()),
        "stored_bytes": sum(inventory.values()), "prefix_tokens": len(inventory) * args.chunk_size,
        "cache_policy": before_clear, "request_settings": query | {"prompt": "recorded separately"},
        "request_log": "verified-requests.jsonl",
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("bench",))
    for arg in ("l2-directory", "lmcache-log", "vllm-log", "workload", "output", "seed-manifest"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    for arg in ("model", "revision", "engine-model-path"):
        parser.add_argument(f"--{arg}", required=True)
    parser.add_argument("--seed-mode", choices=("raw", "zstd", "aceapex"), required=True)
    parser.add_argument("--vllm-port", type=int, required=True)
    parser.add_argument("--lmcache-http-port", type=int, required=True)
    parser.add_argument("--rates", required=True, choices=("1",), help="Launcher compatibility. Requests are serial.")
    parser.add_argument("--slo-ms", type=float, required=True)
    parser.add_argument("--chunk-size", type=int, default=128)
    parser.add_argument("--prefix-chunks", type=int, default=2)
    parser.add_argument("--prefill-workers", type=int, default=2)
    parser.add_argument("--first-request-timeout", type=float, default=350)
    parser.add_argument("--request-timeout", type=float, default=60)
    parser.add_argument("--log-timeout", type=float, default=8)
    replay(parser.parse_args())


if __name__ == "__main__":
    main()
