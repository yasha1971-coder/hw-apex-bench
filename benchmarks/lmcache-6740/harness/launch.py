"""Run isolated LMCache and vLLM servers for one benchmark arm."""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys


def run(args):
    lab = Path(__file__).resolve().parent
    old_lab = lab.parent / "lmcache-adoption"
    sys.path.insert(0, str(old_lab / "serve-probe"))
    from smoke import ports, request, stop, wait_for

    lm, http, api = ports(3)
    args.output.mkdir()
    if args.seed_stage == "bench":
        if not args.disk.is_dir():
            raise ValueError("Seeded FS L2 directory is missing")
    else:
        args.disk.mkdir()
    lm_log = args.output / "lmcache.log"
    vllm_log = args.output / "vllm.log"
    source = old_lab / "upstream-probe"
    upstream = source / "LMCache-ea6bb884fdb1706a17aa9f8cb3cfb167a0fe2304"
    lib = source / "libaceapex.so"
    env = dict(os.environ, PYTHONPATH=str(upstream), HF_HUB_OFFLINE="1",
               HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_TELEMETRY="1",
               VLLM_NO_USAGE_STATS="1", DO_NOT_TRACK="1", LMCACHE_LOG_LEVEL="DEBUG",
               GLOO_SOCKET_IFNAME="lo", OMP_NUM_THREADS="4", MKL_NUM_THREADS="4",
               PYTHONDONTWRITEBYTECODE="1")
    env.pop("LMCACHE_DEVICE_BACKEND", None)
    env.pop("DEVICE_TYPE", None)
    env.pop("HW_SERDE_AUDIT", None)
    if args.audit:
        env["HW_SERDE_AUDIT"] = "1"
    client = env.copy()
    if args.client_deps:
        client["PYTHONPATH"] += os.pathsep + str(args.client_deps.resolve())

    adapter = {"type": "fs", "base_path": str(args.disk), "use_odirect": False}
    server = [str(args.lmcache_python), "-m", "lmcache.cli.main"]
    if args.mode != "raw":
        adapter["serde"] = {"type": "hw_bench_codec"}
        server = [str(args.lmcache_python), str(lab / "serde_server_base.py"), args.mode,
                  str(source), str(lib)]
    if args.seed_stage == "bench":
        env["HW_SEED_MANIFEST"] = str(args.seed_manifest)
        server = [str(args.lmcache_python), str(lab / "shared_serde.py"), args.mode, str(source), str(lib)]
    lm_args = [
        *server, "server", "--transport", "grpc", "--grpc-server-mode", "aio",
        "--host", "127.0.0.1", "--port", str(lm), "--http-host", "127.0.0.1",
        "--http-port", str(http), "--supported-transfer-mode", "engine_driven",
        "--shm-name", f"hwe2e{os.getpid()}", "--l1-size-gb", args.l1_gb,
        "--eviction-policy", "LRU", "--chunk-size", "128", "--l2-store-policy", "default",
        "--l2-prefetch-policy", "default", "--l2-adapter", json.dumps(adapter),
    ]
    connector = {
        "kv_connector": "LMCacheMPConnector",
        "kv_connector_module_path": "lmcache.integration.vllm.lmcache_mp_connector",
        "kv_role": "kv_both",
        "kv_load_failure_policy": "recompute",
        "kv_connector_extra_config": {
            "lmcache.mp.host": "grpc://127.0.0.1", "lmcache.mp.port": lm,
            "lmcache.mp.use_vmm_api": False, "lmcache.mp.mp_transfer_mode": "engine_driven",
        },
    }
    engine = [
        str(args.vllm), "serve", str(args.model_directory), "--served-model-name", args.model,
        "--revision", args.revision, "--tokenizer-revision", args.revision,
        "--host", "127.0.0.1", "--port", str(api), "--dtype", "bfloat16",
        "--disable-hybrid-kv-cache-manager", "--no-enable-prefix-caching", "--enforce-eager",
        "--max-model-len", "1024", "--max-num-seqs", args.max_num_seqs,
        "--kv-cache-memory-bytes", args.kv_cache_memory_bytes,
        "--kv-transfer-config", json.dumps(connector),
    ]
    if args.seed_stage == "bench":
        engine.extend(["--logprobs-mode", "raw_logits", "--generation-config", "vllm"])
        driver_script = "shared_replay.py"
    else:
        driver_script = "seed_driver.py" if args.seed_stage else "driver.py"
    driver = [
        sys.executable, str(lab / driver_script), args.seed_stage or "bench", "--vllm-port", str(api),
        "--lmcache-http-port", str(http), "--lmcache-log", str(lm_log), "--vllm-log", str(vllm_log),
        "--l2-directory", str(args.disk), "--model", args.model, "--workload", str(args.workload),
        "--output", str(args.output), "--slo-ms", args.slo_ms, "--rates", args.rates,
    ]
    if args.diagnostic_rates:
        driver.extend(["--diagnostic-rates", args.diagnostic_rates])
    if args.seed_stage == "bench":
        driver.extend(["--seed-manifest", str(args.seed_manifest), "--seed-mode", args.mode,
                       "--engine-model-path", str(args.model_directory), "--revision", args.revision])
    flags = {name: client[name] for name in (
        "VLLM_TARGET_DEVICE", "VLLM_CPU_KVCACHE_SPACE", "VLLM_CPU_OMP_THREADS_BIND",
        "VLLM_CPU_ATTN_SPLIT_KV", "TRITON_CACHE_DIR", "CPATH", "LD_LIBRARY_PATH",
        "OMP_NUM_THREADS", "MKL_NUM_THREADS", "LMCACHE_LOG_LEVEL", "PYTHONPATH", "HF_HUB_OFFLINE",
    ) if name in client}
    (args.output / "invocation.json").write_text(json.dumps({"mode": args.mode, "audit": args.audit,
        "lmcache": lm_args, "vllm": engine, "driver": driver, "environment": flags}, indent=2) + "\n")

    with ExitStack() as stack:
        lmcache = subprocess.Popen(lm_args, env=env, start_new_session=True,
                                  stdout=stack.enter_context(lm_log.open("wb")), stderr=subprocess.STDOUT)
        stack.callback(stop, lmcache)
        wait_for(lambda: request(http, "/healthcheck"), (lmcache,), 120)
        vllm = subprocess.Popen(engine, env=client, start_new_session=True,
                               stdout=stack.enter_context(vllm_log.open("wb")), stderr=subprocess.STDOUT)
        stack.callback(stop, vllm)
        wait_for(lambda: request(api, "/v1/models"), (lmcache, vllm), 210)
        with (args.output / "driver.log").open("wb") as log:
            status = subprocess.run(driver, stdout=log, stderr=subprocess.STDOUT, check=False)
        if status.returncode:
            raise SystemExit(status.returncode)
        if args.audit and args.mode != "raw":
            snapshot = json.loads((args.output / "result.json").read_text())
            count = lm_log.read_bytes().count(b"HW_KV_SHA256_EQUAL")
            expected = sum(cell["verified_l2_hits"] for cell in snapshot["arenas"]) * 2
            evidence = {"verified_records": count, "expected_records": expected}
            (args.output / "correctness.json").write_text(json.dumps(evidence, indent=2) + "\n")
            if count != expected or count == 0:
                raise RuntimeError("Missing independently verified KV records")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "disk", "workload", "lmcache-python", "vllm", "model-directory"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--client-deps", type=Path)
    parser.add_argument("--mode", choices=("raw", "zstd", "aceapex"), required=True)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--rates", required=True)
    parser.add_argument("--diagnostic-rates")
    parser.add_argument("--seed-stage", choices=("prepare", "bench"))
    parser.add_argument("--seed-manifest", type=Path)
    parser.add_argument("--slo-ms", default="1000")
    parser.add_argument("--l1-gb", default="0.5")
    parser.add_argument("--max-num-seqs", default="8")
    parser.add_argument("--kv-cache-memory-bytes", default="268435456")
    parser.add_argument("--model", default="HuggingFaceTB/SmolLM2-135M-Instruct")
    parser.add_argument("--revision", default="12fd25f77366fa6b3b4b768ec3050bf629380bac")
    run(parser.parse_args())
