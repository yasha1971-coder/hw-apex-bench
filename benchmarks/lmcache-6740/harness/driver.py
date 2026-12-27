"""Offer the same prefilled filesystem-L2 prefix workload to vLLM arms."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from first_token_top2 import parse_top2
import math
from pathlib import Path
import random
import re
import statistics
import sys
import time
from urllib.request import ProxyHandler, Request, build_opener


VERSION = 1
OPENER = build_opener(ProxyHandler({}))
SENTENCES = (
    "The night crew recorded the last pressure reading before opening the gate.",
    "Every route on the harbor map ends at a numbered storage lane.",
    "A folded paper ticket gives the weight along with the date of arrival.",
    "The clerk reads the ledger in order and checks each transfer against the manifest.",
    "At dawn a small vessel crosses the river and brings supplies for the workshop.",
    "The engineers compare both copies of the drawing before repairing the pump.",
    "A visitor can follow the marked path past the red tower to reach the office.",
    "Rain changes the delivery route, leaving more work for the next shift.",
    "The old bridge has room for a single truck and a worker controls access.",
    "A second inspection confirmed the new bearings had been mounted correctly.",
    "The next schedule leaves enough time to count the crates before the ferry leaves.",
    "On the final page the supervisor lists the equipment needed for tomorrow.",
)

PREFETCH = re.compile(
    r"Prefetch request completed \(L1\+L2\): "
    r"(\d+)/(\d+) retained keys \((\d+) L1, (\d+) L2\) in ([\d.]+) ms "
    r"\(external_request_id=([^, )]+), prefetch_request_id=(\d+)\)"
)
RETRIEVE = re.compile(r"RequestMetadata\(request_id=([^, )]+), direction=RETRIEVE, num_blocks=(\d+)")


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def generate_workload(output, count, seed):
    rng = random.Random(seed)
    items = []
    for index in range(count):
        marker = f"Harbor record {index:05d} / {rng.getrandbits(48):012x}."
        prefix = " ".join([marker, *rng.choices(SENTENCES, k=80)])
        items.append({"id": f"prefix-{index:05d}", "prefix": prefix})
    save_json(output, {"schema": VERSION, "seed": seed, "items": items})


def get_request(port, path, body=None):
    return Request(f"http://127.0.0.1:{port}{path}", body,
                   {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"})


def request_json(port, path, payload, timeout):
    with OPENER.open(get_request(port, path, json_bytes(payload)), timeout=timeout) as response:
        return json.load(response)


def tokenize(args, prompt, special):
    response = request_json(args.vllm_port, "/tokenize", {
        "model": args.model, "prompt": prompt, "add_special_tokens": special,
    }, args.request_timeout)
    tokens = response["tokens"]
    if not isinstance(tokens, list) or not all(type(token) is int for token in tokens):
        raise ValueError("/tokenize did not return integer tokens")
    return tokens


def load_prompts(args):
    source = args.workload.read_bytes()
    workload = json.loads(source)
    if workload["schema"] != VERSION or not workload["items"]:
        raise ValueError("Unsupported or empty workload")
    prefix_size = args.chunk_size * args.prefix_chunks
    store_tail = tokenize(args, " Prompt A. Summarize the note:", False)
    test_tail = tokenize(args, " Prompt B. What happened in the note?", False)
    if not 0 < len(store_tail) < args.chunk_size or not 0 < len(test_tail) < args.chunk_size:
        raise ValueError("Prompt tails must be shorter than one cache chunk")
    if store_tail == test_tail:
        raise ValueError("Prefill and measured tails must differ")

    def prefix_from(row):
        tokens = tokenize(args, row["prefix"], True)
        if len(tokens) < prefix_size:
            raise ValueError(f"{row['id']} tokenized to less than {prefix_size} tokens")
        return row["id"], tokens[:prefix_size]

    with ThreadPoolExecutor(max_workers=args.prefill_workers) as pool:
        items = list(pool.map(prefix_from, workload["items"]))
    if len({name for name, _ in items}) != len(items):
        raise ValueError("Workload contains duplicate IDs")
    if len({tuple(prefix[:args.chunk_size]) for _, prefix in items}) != len(items):
        raise ValueError("Workload contains shared first chunks across distinct request pairs")
    manifest = {
        "schema": VERSION, "seed": workload["seed"], "source_sha256": hashlib.sha256(source).hexdigest(),
        "chunk_size": args.chunk_size, "prefix_chunks": args.prefix_chunks,
        "prefill_suffix_tokens": store_tail, "measured_suffix_tokens": test_tail,
        "items": [{"id": name, "shared_prefix_tokens": prefix} for name, prefix in items],
    }
    manifest_path = args.output / "tokenized-workload.json"
    save_json(manifest_path, manifest)
    return manifest, hashlib.sha256(manifest_path.read_bytes()).hexdigest()


def completion_body(model, prompt, seed, stream):
    return {
        "model": model, "prompt": prompt, "temperature": 0, "seed": seed, "max_tokens": 1,
        "ignore_eos": True, "stream": stream, "return_token_ids": True,
    }


def prefill(args, workload):
    def store(item):
        tokens = item["shared_prefix_tokens"] + workload["prefill_suffix_tokens"]
        response = request_json(args.vllm_port, "/v1/completions", completion_body(
            args.model, tokens, workload["seed"], False,
        ), args.prefill_timeout)
        count = response["usage"]["prompt_tokens"]
        if count != len(tokens):
            raise ValueError(f"Prefill {item['id']} used {count} tokens, expected {len(tokens)}")
        return {"item_id": item["id"], "response_id": response["id"], "prompt_tokens": count}

    with (args.output / "prefill.jsonl").open("w", encoding="utf-8") as log:
        # Build once outside the timed arenas. The first request also warms Triton/model initialization.
        first, *rest = workload["items"]
        log.write(json_bytes(store(first)).decode("utf-8") + "\n")
        log.flush()
        with ThreadPoolExecutor(max_workers=args.prefill_workers) as pool:
            for result in pool.map(store, rest):
                log.write(json_bytes(result).decode("utf-8") + "\n")
                log.flush()


def l2_snapshot(directory):
    files = {}
    staging = 0
    for file in directory.rglob("*"):
        if not file.is_file():
            continue
        try:
            size = file.stat().st_size
        except FileNotFoundError:
            continue
        if file.suffix == ".tmp" or size == 0:
            staging += 1
        else:
            files[file.relative_to(directory).as_posix()] = size
    return files, staging


def wait_for_files(args, expected):
    deadline = time.monotonic() + args.prefill_timeout
    while time.monotonic() < deadline:
        files, staging = l2_snapshot(args.l2_directory)
        if len(files) == expected and staging == 0:
            return files
        if len(files) > expected:
            raise RuntimeError(f"L2 has {len(files)} files, expected {expected} unique KV records")
        time.sleep(0.25)
    raise TimeoutError(f"L2 published {len(files)} of {expected} expected files with {staging} staging files")


def parse_prefetch(log_text):
    by_external_id = {}
    for total, expected, l1, l2, duration, external_id, serial in PREFETCH.findall(log_text):
        by_external_id.setdefault(external_id, []).append({
            "prefetch_id": int(serial), "retained": int(total), "expected_by_server": int(expected),
            "l1": int(l1), "l2": int(l2), "prefetch_ms": float(duration),
        })
    return by_external_id


def read_after(path, offset):
    with path.open("rb") as log:
        log.seek(offset)
        return log.read().decode("utf-8", errors="replace")


def join_external(mapping, response_id):
    if not response_id:
        return []
    # Single-prompt completions have one vLLM child ID: response ID + prompt index + suffix.
    return [entry for key, values in mapping.items() if key in (response_id, response_id + "-0") or
            key.startswith(response_id + "-0-") for entry in values]


def stream_completion(port, body, timeout, due_ns, item_id):
    result = {
        "item_id": item_id, "due_ns": due_ns, "send_ns": time.monotonic_ns(),
        "first_token_ns": None, "end_ns": None, "response_id": None,
        "first_token_id": None, "first_token_text": None, "done_marker": False,
        "error": None,
    }
    try:
        with OPENER.open(get_request(port, "/v1/completions", body), timeout=timeout) as stream:
            for line in stream:
                if not line.startswith(b"data:"):
                    continue
                stamp = time.monotonic_ns()
                data = line[5:].strip()
                if data == b"[DONE]":
                    result["done_marker"] = True
                    break
                event = json.loads(data)
                if "error" in event:
                    raise RuntimeError(str(event["error"]))
                response_id = event.get("id")
                if response_id and result["response_id"] not in (None, response_id):
                    raise RuntimeError("Response ID changed within the token stream")
                if response_id:
                    result["response_id"] = response_id
                for choice in event.get("choices", ()):
                    if result["first_token_ns"] is None and choice.get("token_ids"):
                        result["first_token_ns"] = stamp
                        result["first_token_id"] = choice["token_ids"][0]
                        result["first_token_text"] = choice.get("text", "")
                        if choice.get("logprobs") is not None:
                            result["first_token_top2"] = parse_top2(choice)
                            result["first_token_api_logprobs"] = choice["logprobs"]
        if not result["response_id"] or not result["done_marker"] or result["first_token_ns"] is None:
            raise RuntimeError("Incomplete stream or no generated token ID")
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        result["error"] = f"{type(error).__name__}: {error}"
    finally:
        result["end_ns"] = time.monotonic_ns()
    return result


def plan_offer(args, workload, rate):
    items = workload["items"].copy()
    random.Random(workload["seed"]).shuffle(items)
    return [(item["id"], json_bytes(completion_body(
        args.model, item["shared_prefix_tokens"] + workload["measured_suffix_tokens"], workload["seed"], True,
    )), int(index * 1_000_000_000 / rate)) for index, item in enumerate(items)]


def serve_arena(args, plan):
    with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
        start_ns = time.monotonic_ns() + 50_000_000
        futures = []
        for item_id, body, delta_ns in plan:
            due_ns = start_ns + delta_ns
            remaining_ns = due_ns - time.monotonic_ns()
            while remaining_ns > 0:
                time.sleep(remaining_ns / 1_000_000_000)
                remaining_ns = due_ns - time.monotonic_ns()
            futures.append(pool.submit(stream_completion, args.vllm_port, body,
                                       args.request_timeout, due_ns, item_id))
        return start_ns, [future.result() for future in futures]


def audit_arena(args, rows, lmcache_offset, vllm_offset):
    deadline = time.monotonic() + args.log_timeout
    while True:
        prefetch = parse_prefetch(read_after(args.lmcache_log, lmcache_offset))
        if all(row["error"] or join_external(prefetch, row["response_id"]) for row in rows):
            break
        if time.monotonic() >= deadline:
            break
        time.sleep(0.1)
    retrieved_by_id = {}
    if args.vllm_log:
        for external_id, count in RETRIEVE.findall(read_after(args.vllm_log, vllm_offset)):
            retrieved_by_id.setdefault(external_id, []).append(int(count))

    for row in rows:
        row["prefetch"] = join_external(prefetch, row["response_id"])
        row["vllm_retrieved_blocks"] = join_external(retrieved_by_id, row["response_id"])
        exact_l2 = [event for event in row["prefetch"] if event["l1"] == 0 and
                    event["l2"] == event["retained"] == event["expected_by_server"] == args.prefix_chunks]
        # LMCache chunks and vLLM blocks can differ in size. A vLLM RETRIEVE DEBUG
        # event is supplemental and its count should not be compared to chunks.
        row["verified_l2_hit"] = not row["error"] and len(row["prefetch"]) == len(exact_l2) == 1
        row["ttft_ms"] = ((row["first_token_ns"] - row["send_ns"]) / 1_000_000
                          if row["first_token_ns"] is not None else None)
        row["offer_to_first_token_ms"] = ((row["first_token_ns"] - row["due_ns"]) / 1_000_000
                                         if row["first_token_ns"] is not None else None)
        row["injector_delay_ms"] = (row["send_ns"] - row["due_ns"]) / 1_000_000
        row["eligible_slo"] = bool(row["verified_l2_hit"] and row["offer_to_first_token_ms"] <= args.slo_ms)


def percentile(values, probability):
    return sorted(values)[math.ceil(len(values) * probability) - 1] if values else None


def summarize(args, rate, rows, start_ns):
    ttft = [row["ttft_ms"] for row in rows if row["verified_l2_hit"]]
    eligible = sum(row["eligible_slo"] for row in rows)
    duration = max(len(rows) / rate, (max(row["end_ns"] for row in rows) - start_ns) / 1_000_000_000)
    delay = [row["injector_delay_ms"] for row in rows]
    return {
        "offered_rps": rate, "offered": len(rows), "verified_l2_hits": len(ttft),
        "error_count": sum(row["error"] is not None for row in rows),
        "actual_duration_s": duration, "ttft_p50_ms": statistics.median(ttft) if ttft else None,
        "ttft_p99_ms": percentile(ttft, 0.99), "slo_ms": args.slo_ms, "within_slo": eligible,
        "slo_attainment_fraction": eligible / len(rows), "slo_goodput_rps": eligible / duration,
        "injector_delay_p99_ms": percentile(delay, 0.99),
        "vllm_retrieve_events_seen": sum(bool(row["vllm_retrieved_blocks"]) for row in rows),
    }


def run(args):
    files, staging = l2_snapshot(args.l2_directory)
    if files or staging or not args.l2_directory.is_dir():
        raise ValueError("Point --l2-directory at an existing empty adapter directory")
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output / "tokenized-workload.json").exists():
        raise ValueError("--output already contains an earlier run")
    workload, token_sha = load_prompts(args)
    prefill(args, workload)
    file_count = len(workload["items"]) * args.prefix_chunks
    expected = wait_for_files(args, file_count)
    bytes_stored = sum(expected.values())
    tokens_stored = file_count * args.chunk_size
    save_json(args.output / "prefilled-files.json", expected)
    result = {
        "schema": VERSION, "model": args.model, "phase": "prefill-complete",
        "tokenized_workload_sha256": token_sha, "input_sha256": workload["source_sha256"],
        "files_in_l2": file_count, "unique_prefix_tokens_in_l2": tokens_stored,
        "l2_file_bytes": bytes_stored, "l2_bytes_per_unique_prefix_token": bytes_stored / tokens_stored,
        "arenas": [],
    }
    save_json(args.output / "result.json", result)
    for arena_index, rate in enumerate(args.rates):
        plan = plan_offer(args, workload, rate)
        cleared = request_json(args.lmcache_http_port, "/cache/clear", {"tier": "l1"}, args.request_timeout)
        if cleared.get("cleared", {}).get("tier") != "l1":
            raise RuntimeError("LMCache did not confirm L1 clear")
        lmcache_offset = args.lmcache_log.stat().st_size
        vllm_offset = args.vllm_log.stat().st_size if args.vllm_log else 0
        start_ns, rows = serve_arena(args, plan)
        audit_arena(args, rows, lmcache_offset, vllm_offset)
        log_path = args.output / f"arena-{arena_index:02d}.jsonl"
        log_path.write_bytes(b"".join(json_bytes(row) + b"\n" for row in rows))
        summary = summarize(args, rate, rows, start_ns)
        summary["requests_log"] = log_path.name
        summary["lmcache_log_start_byte"] = lmcache_offset
        summary["l1_clear"] = cleared
        summary["l2_inventory_unchanged"] = l2_snapshot(args.l2_directory) == (expected, 0)
        result["arenas"].append(summary)
        result["phase"] = "arenas-in-progress"
        save_json(args.output / "result.json", result)
        print(json_bytes(summary).decode("utf-8"), flush=True)
        if not summary["l2_inventory_unchanged"]:
            raise RuntimeError("L2 file inventory changed during measurement")
    result["phase"] = "complete"
    save_json(args.output / "result.json", result)
    if any(arena["verified_l2_hits"] != arena["offered"] and
           arena["offered_rps"] not in args.diagnostic_rates for arena in result["arenas"]):
        raise RuntimeError("Some offered requests lacked a verified filesystem L2 hit. See raw request logs.")


def positive_integer(value):
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("expect a positive integer")
    return parsed


def positive_float(value):
    parsed = float(value)
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("expect a positive finite number")
    return parsed


def rates(value):
    return [positive_float(part) for part in value.split(",")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    make = modes.add_parser("generate", help="write a fixed synthetic shared-prefix workload")
    make.add_argument("--output", type=Path, required=True)
    make.add_argument("--count", type=positive_integer, default=128)
    make.add_argument("--seed", type=int, default=79314)
    bench = modes.add_parser("bench", help="prefill once and measure a sequence of open-loop arenas")
    bench.add_argument("--vllm-port", type=positive_integer, required=True)
    bench.add_argument("--lmcache-http-port", type=positive_integer, required=True)
    bench.add_argument("--vllm-log", type=Path)
    bench.add_argument("--lmcache-log", type=Path, required=True)
    bench.add_argument("--l2-directory", type=Path, required=True)
    bench.add_argument("--model", required=True)
    bench.add_argument("--workload", type=Path, required=True)
    bench.add_argument("--output", type=Path, required=True)
    bench.add_argument("--slo-ms", type=positive_float, required=True)
    bench.add_argument("--rates", type=rates, required=True)
    bench.add_argument("--diagnostic-rates", type=rates, default=[])
    bench.add_argument("--chunk-size", type=positive_integer, default=128)
    bench.add_argument("--prefix-chunks", type=positive_integer, default=2)
    bench.add_argument("--prefill-workers", type=positive_integer, default=2)
    bench.add_argument("--max-workers", type=positive_integer, default=32)
    bench.add_argument("--prefill-timeout", type=positive_float, default=350)
    bench.add_argument("--request-timeout", type=positive_float, default=120)
    bench.add_argument("--log-timeout", type=positive_float, default=8)
    args = parser.parse_args()
    if args.command == "generate":
        generate_workload(args.output, args.count, args.seed)
    else:
        run(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as failure:
        sys.exit(f"{type(failure).__name__}: {failure}")
