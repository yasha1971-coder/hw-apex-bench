"""Replay the LMCache #6740 buffered-filesystem correctness check on an L4."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile


LM_PIN = "ea6bb884fdb1706a17aa9f8cb3cfb167a0fe2304"
LM_SHA = "bbd67ea010701cd022392a3e167eba7ad257606237555aa503b540c01f444b6a"
ACE_PIN = "81c68627b74cc93283bafff11aee49c635f5bb01"
VLLM_SHA = "c1d271311e83a8272ef2b596f28f1145599dde26acdcc38046bb306fc762475b"
CUDA_WHEEL_SHA_312 = "d22edce38b41bbd793ecbac5c50ea2429b2e3d9dca30ebced4df2d64385a6dc9"
CUDA_WHEEL_SHA_313 = "2874a232f37195d2f757b20312a7bca6317c13b68207dc8a1b0ba63d2628ee97"
WORKLOAD_SHA = "1a0894d452b76650b30cb2e02133830af3616db6a76a56a410d815ef0ac910ed"
UNUSED_STORAGE = {"awscrt", "cufile-python", "google-api-core", "google-cloud-bigtable"}
MODELS = (
    ("135m", "HuggingFaceTB/SmolLM2-135M-Instruct", "12fd25f77366fa6b3b4b768ec3050bf629380bac",
     "5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c"),
)
LANES = ("raw-a", "zstd", "aceapex", "raw-b")
PREFIX_IDS = tuple(f"prefix-{index:05d}" for index in range(128))
WORKER_SECONDS = 2700


def sha(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def verify(path, expected):
    actual = sha(path)
    if actual != expected:
        raise ValueError(f"{path.name} SHA256 {actual} does not match {expected}")
    return path


def official_download(url, path, expected=None):
    with urlopen(Request(url, headers={"User-Agent": "HW-LMCACHE-E2E-1"}), timeout=45) as source:
        with path.open("xb") as dest:
            shutil.copyfileobj(source, dest)
    return verify(path, expected) if expected else path


def wheel_info(package, version, file_filter, expected=None):
    with urlopen(f"https://pypi.org/pypi/{package}/{version}/json", timeout=20) as source:
        release = json.load(source)
    assets = [asset for asset in release["urls"] if file_filter(asset["filename"])]
    if len(assets) != 1 or assets[0].get("yanked"):
        raise RuntimeError(f"Could not select one supported {package} {version} wheel")
    asset, = assets
    checksum = asset["digests"]["sha256"]
    if expected and checksum != expected:
        raise RuntimeError(f"PyPI published an unexpected {package} checksum")
    return asset["url"], asset["filename"], checksum


def write_runtime_requirements(source, destination):
    requirements = []
    for filename in ("common.txt", "cuda13_core.txt"):
        for line in (source / "requirements" / filename).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            name = re.match(r"^[\w.-]+", line).group().lower().replace("_", "-")
            if name not in UNUSED_STORAGE:
                requirements.append(line)
    destination.write_text("\n".join(requirements) + "\n", encoding="utf-8")


def extract_cuda_payload(wheel, source, suffix):
    module = f"lmcache/cuda_ops{suffix}"
    installed = {}
    with ZipFile(wheel) as archive:
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            if entry.is_dir() or (entry.filename != module and path.parts[:1] != ("lmcache.libs",)):
                continue
            if ".." in path.parts or path.is_absolute() or len(path.parts) != 2 or entry.filename in installed:
                raise ValueError(f"Unexpected CUDA wheel member {entry.filename!r}")
            destination = source.joinpath(*path.parts)
            destination.parent.mkdir(exist_ok=True)
            with archive.open(entry) as original, destination.open("xb") as copy:
                shutil.copyfileobj(original, copy)
            installed[entry.filename] = sha(destination)
    if module not in installed:
        raise RuntimeError(f"Verified wheel does not contain {module}")
    return source / module, installed


def install_harness(root):
    source = Path(__file__).resolve().with_name("harness")
    lab = root / "lmcache-e2e-1"
    shutil.copytree(source, lab, ignore=shutil.ignore_patterns("__pycache__", "smoke.py"))
    legacy = root / "lmcache-adoption"
    (legacy / "upstream-probe").mkdir(parents=True)
    tools = legacy / "serve-probe"
    tools.mkdir()
    shutil.copyfile(source / "smoke.py", tools / "smoke.py")
    sys.path.insert(0, str(lab))
    try:
        from driver import generate_workload
        workload = lab / "workload.json"
        generate_workload(workload, len(PREFIX_IDS), 1215)
        contents = workload.read_bytes().replace(b"\r\n", b"\n")
        workload.write_bytes(contents)
        workload_ids(verify(workload, WORKLOAD_SHA))
    finally:
        sys.path.pop(0)


class Runner:
    def __init__(self, root, seconds):
        self.root = root
        self.deadline = time.monotonic() + seconds
        self.out = root / "evidence"
        self.out.mkdir()
        self.env = {key: val for key, val in os.environ.items() if key not in (
            "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "VLLM_TARGET_DEVICE", "VLLM_PRECOMPILED_WHEEL_VARIANT",
            "LMCACHE_DEVICE_BACKEND", "DEVICE_TYPE", "PYTHONPATH", "VIRTUAL_ENV",
        ) and not key.startswith(("PIP_", "UV_"))}
        self.env.update(HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_TELEMETRY="1",
                        VLLM_NO_USAGE_STATS="1", DO_NOT_TRACK="1", CUDA_VISIBLE_DEVICES="0",
                        PYTHONDONTWRITEBYTECODE="1", PIP_CONFIG_FILE=os.devnull,
                        HF_HOME=str(root / "hf"), XDG_CACHE_HOME=str(root / "cache"),
                        TRITON_CACHE_DIR=str(root / "triton"))

    def remaining(self):
        return int(self.deadline - time.monotonic())

    def command(self, args, logfile, *, env=None, cwd=None, cap=900, optional=False):
        limit = min(cap, self.remaining())
        if limit <= 0:
            raise TimeoutError("Colab worker budget expired")
        args = [str(arg) for arg in args]
        with (self.out / "commands.jsonl").open("a", encoding="utf-8") as log:
            print(json.dumps({"argv": args, "timeout_s": limit}), file=log)
        with logfile.open("wb") as log:
            process = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, cwd=cwd,
                                       env=env or self.env, start_new_session=True)
            try:
                status = process.wait(timeout=limit)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGINT)
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                raise TimeoutError(f"{logfile.name} exceeded its {limit}s budget") from None
        if status and not optional:
            raise RuntimeError(f"{logfile.name} exited with status {status}")
        return status

    def phase(self, phase, **fields):
        event = json.dumps({"phase": phase, "remaining_s": self.remaining(), **fields})
        with (self.out / "phases.jsonl").open("a", encoding="utf-8") as log:
            print(event, file=log)

    def build_ace(self, path):
        probe = [sys.executable, "-c", "import ctypes,sys; ctypes.CDLL(sys.argv[1]).aceapex_decompress_ex", path]
        urls = ((f"https://codeload.github.com/yasha1971-coder/aceapex/tar.gz/{ACE_PIN}", self.root / "ace.tar.gz"),
                ("https://codeload.github.com/facebook/zstd/tar.gz/refs/tags/v1.6.0", self.root / "zstd.tar.gz"))
        with ThreadPoolExecutor(max_workers=2) as pool:
            archives = list(pool.map(lambda source: official_download(*source), urls))
        with (self.out / "ace-source-hashes.txt").open("w", encoding="utf-8") as artifact:
            for archive in archives:
                print(sha(archive), archive.name, file=artifact)
                with tarfile.open(archive) as source:
                    source.extractall(self.root, filter="data")
        src = self.root / f"aceapex-{ACE_PIN}" / "src"
        zstd = self.root / "zstd-1.6.0" / "lib"
        flags = ["g++", "-std=c++17", "-O2", "-fPIC", "-shared", "-pthread", "-DAX_NO_BWT",
                 "-I" + str(src), "-I" + str(zstd), src / "aceapex_api.cpp"]
        self.command(flags + ["-l:libzstd.so.1", "-o", path], self.out / "ace-rebuild.log", cap=140)
        self.command(probe, self.out / "ace-rebuilt-link-check.log", cap=20)

    def setup(self):
        hardware = self.out / "nvidia-smi.csv"
        self.command(["nvidia-smi", "--query-gpu=name,driver_version,compute_cap,memory.total",
                      "--format=csv"], hardware, cap=15)
        l4 = [line.split(", ") for line in hardware.read_text().splitlines()
              if "NVIDIA L4," in line and ", 8.9," in line]
        if len(l4) != 1:
            raise RuntimeError("Expected NVIDIA L4 with compute capability 8.9 from Colab")
        if int(l4[0][1].split(".")[0]) < 580:
            raise RuntimeError("Colab NVIDIA driver predates CUDA 13 compatibility")
        install_harness(self.root)
        self.lab = self.root / "lmcache-e2e-1"
        up = self.root / "lmcache-adoption/upstream-probe"
        self.source = up / f"LMCache-{LM_PIN}"
        self.ace = up / "libaceapex.so"
        self.build_ace(self.ace)
        py_digits = f"{sys.version_info.major}{sys.version_info.minor}"
        if platform.machine() != "x86_64" or py_digits not in ("312", "313"):
            raise RuntimeError(f"No reviewed CUDA wheel for {platform.machine()} CPython {py_digits}")
        vllm_asset = wheel_info("vllm", "0.35.0", lambda name: name.endswith("manylinux_2_28_x86_64.whl"), VLLM_SHA)
        cuda_sha = {"312": CUDA_WHEEL_SHA_312, "313": CUDA_WHEEL_SHA_313}.get(py_digits)
        lm_asset = wheel_info("lmcache", "0.5.9", lambda name: name.startswith(f"lmcache-0.5.9-cp{py_digits}-cp{py_digits}-")
                              and name.endswith("x86_64.whl"), cuda_sha)
        urls = [vllm_asset, lm_asset,
                (f"https://codeload.github.com/LMCache/LMCache/tar.gz/{LM_PIN}", "lmcache-pr6740.tar.gz", LM_SHA)]
        with ThreadPoolExecutor(max_workers=3) as pool:
            wheels = list(pool.map(lambda item: official_download(item[0], self.root / item[1], item[2]), urls))
        with tarfile.open(wheels[-1]) as source:
            source.extractall(up, filter="data")
        if not (self.source / "lmcache").is_dir():
            raise RuntimeError("The verified LMCache source tarball has an unexpected layout")
        self.command([sys.executable, "-m", "venv", "--without-pip", self.root / "venv"],
                     self.out / "venv.log", cap=90)
        self.py = self.root / "venv/bin/python"
        self.vllm = self.root / "venv/bin/vllm"
        runtime_requirements = self.out / "lmcache-pr-runtime.in"
        write_runtime_requirements(self.source, runtime_requirements)
        constraints = []
        if py_digits == "313":
            verified_resolution = self.out / "colab-cp313-constraints.txt"
            shutil.copy2(self.lab / verified_resolution.name, verified_resolution)
            constraints = ["--constraint", verified_resolution]
        self.command([sys.executable, "-m", "pip", "--isolated", "--python", self.py, "install",
                      "--no-compile", "--disable-pip-version-check", "--only-binary=:all:",
                      "--report", self.out / "pip-install.json", "-r", runtime_requirements, *constraints,
                      "pip", wheels[0], "torch==2.14.0", "grpcio-tools==1.78.0", "protobuf>=6.33.5,<7",
                      "pybind11==3.1.0", "zstandard==0.25.0"], self.out / "pip-install.log", cap=1050)
        build = """
import json, sysconfig
import pybind11
print(json.dumps({'include':sysconfig.get_paths()['include'], 'extension':sysconfig.get_config_var('EXT_SUFFIX'),
                  'bind':pybind11.get_include()}))
"""
        self.command([self.py, "-c", build], self.out / "build-paths.json", cap=20)
        paths = json.loads((self.out / "build-paths.json").read_text())
        cuda, cuda_payload = extract_cuda_payload(wheels[1], self.source, paths["extension"])
        src = self.source / "csrc/lmcache_native"
        native = self.source / "lmcache" / ("lmcache_native" + paths["extension"])
        units = ("bitmap.cpp", "cache_flush.cpp", "fold.cpp", "periodic_event_notifier.cpp",
                 "pybind.cpp", "ttl_lock.cpp", "utils.cpp")
        self.command(["g++", "-std=c++17", "-O1", "-shared", "-fPIC", "-pthread",
                      "-DTORCH_EXTENSION_NAME=lmcache_native", "-I" + paths["bind"], "-I" + paths["include"],
                      "-I" + str(src), "-I" + str(self.source / "csrc"), *(src / unit for unit in units),
                      "-o", native], self.out / "native-build.log", cap=210)
        generate = self.source / "lmcache/v1/transport/grpc/_proto_gen/_generate.py"
        self.command([self.py, generate, "lmcache.v1.transport.grpc._proto_gen"], self.out / "grpc-build.log",
                     cwd=self.source, cap=90)
        verify_imports = """
import ctypes, importlib.metadata as md, json, torch, sys
from pathlib import Path
import lmcache
import lmcache.cuda_ops as cuda
import lmcache.lmcache_native as native
from lmcache.integration.vllm.lmcache_mp_connector import LMCacheMPConnector
from lmcache.v1.distributed.serde import AsyncSerdeProcessor
assert torch.__version__.split('+')[0] == '2.14.0' and torch.version.cuda.startswith('13.')
assert torch.cuda.get_device_capability(0) == (8,9)
assert torch.empty(1, device='cuda').fill_(7).item() == 7
assert hasattr(cuda, 'multi_layer_block_kv_transfer') and hasattr(native, 'EngineKVFormat')
assert hasattr(ctypes.CDLL(sys.argv[1]), 'aceapex_decompress_ex')
assert Path(lmcache.__file__).resolve().parent == Path(sys.argv[2]).resolve()
assert Path(cuda.__file__).resolve() == Path(sys.argv[3]).resolve()
assert Path(native.__file__).resolve() == Path(sys.argv[4]).resolve()
try:
    md.distribution('lmcache')
except md.PackageNotFoundError:
    pass
else:
    raise RuntimeError('Published LMCache runtime metadata unexpectedly installed')
print(json.dumps({'torch':torch.__version__, 'cuda':torch.version.cuda,
                  'CXX11_ABI':torch._C._GLIBCXX_USE_CXX11_ABI, 'gpu':torch.cuda.get_device_name(0),
                  'lmcache_python_path':lmcache.__file__, 'native_path':native.__file__, 'cuda_ops_path':cuda.__file__,
                  'distributions':{name:md.version(name) for name in ('vllm','zstandard','grpcio','protobuf','opentelemetry-api')}}))
"""
        self.command([self.py, "-c", verify_imports, self.ace, self.source / "lmcache", cuda, native], self.out / "runtime-imports.log",
                     env=dict(self.env, PYTHONPATH=str(self.source)), cap=70)
        self.command([self.py, "-m", "pip", "--isolated", "freeze", "--all"], self.out / "pip-freeze.txt", cap=40)


def read_json(path):
    return json.loads(path.read_bytes())


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_jsonl(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def workload_ids(path):
    ids = tuple(row["id"] for row in read_json(path)["items"])
    if ids != PREFIX_IDS:
        raise RuntimeError("Wrong IDs or order in the 128-prefix workload")
    return ids


def read_lane_result(result, *, sha_manifest):
    metrics = read_json(result / "result.json")
    if metrics["phase"] != "complete" or metrics["shared_seed_sha256"] != sha_manifest:
        raise RuntimeError(f"{result.name}: missing or mismatched seed SHA-256")
    if (metrics["requests"] != len(PREFIX_IDS) or metrics["confirmed_l2_and_retrieval"] != len(PREFIX_IDS)
            or metrics["live_host_l1_equal"] != 2 * len(PREFIX_IDS)):
        raise RuntimeError(f"{result.name}: incomplete live L2, host L1 or CUDA retrieval controls")
    rows = read_jsonl(result / metrics["request_log"])
    if len(rows) != len(PREFIX_IDS) or {r["item_id"] for r in rows} != set(PREFIX_IDS):
        raise RuntimeError(f"{result.name}: missing, extra or duplicated scored prefix")
    return {row["item_id"]: row["first_token_top2"] for row in rows}


def gate_lane(runner, model_dir, workload, root, disk, name, mode, manifest=None):
    _, identifier, revision, _ = MODELS[0]
    prepare = manifest is None
    runner.phase("seed-gate-lane-start", lane=name)
    args = [runner.py, runner.lab / "launch.py", "--output", root / name, "--disk", disk,
            "--workload", workload, "--lmcache-python", runner.py, "--vllm", runner.vllm,
            "--model-directory", model_dir, "--mode", mode, "--rates", "1",
            "--model", identifier, "--revision", revision, "--seed-stage", "prepare" if prepare else "bench"]
    env = runner.env.copy()
    if not prepare:
        args += ["--seed-manifest", manifest]
        env["HW_SEED_MANIFEST"] = str(manifest)
    runner.command(args, root / f"{name}-launch.log", cap=420, env=env)
    result = root / name
    vllm_log = (result / "vllm.log").read_text(encoding="utf-8", errors="replace").lower()
    if "cuda" not in vllm_log or "compiled extension not found" in vllm_log:
        raise RuntimeError(f"{name}: expected native CUDA serving in vLLM runtime log")
    if prepare:
        metrics = read_json(result / "result.json")
        if metrics["phase"] != "seed-preparation-complete" or metrics["files_in_l2"] != 2 * len(PREFIX_IDS):
            raise RuntimeError("Raw prepare did not publish the complete set of initial CUDA KV records")
        runner.phase("seed-gate-lane-complete", lane=name, files=metrics["files_in_l2"])
        return None
    shared = sha(manifest)
    rows = read_lane_result(result, sha_manifest=shared)
    runner.phase("seed-gate-lane-complete", lane=name, shared_seed_sha256=shared, checked_prefixes=len(rows))
    return rows


def validate_manifest(path, prepare_result):
    manifest = read_json(path)
    expected = {(item, index) for item in PREFIX_IDS for index in range(2)}
    rows = manifest["files"]
    actual = {(row["item_id"], row["chunk_index"]) for row in rows}
    if len(rows) != len(expected) or actual != expected or len({row["name"] for row in rows}) != len(rows):
        raise RuntimeError("Manifest does not describe exactly two unique raw records for each prefix")
    if manifest["source"]["tokenized_workload_sha256"] != prepare_result["tokenized_workload_sha256"]:
        raise RuntimeError("Manifest lost the original tokenized-workload identity")
    return manifest


def download_model(runner, root):
    _, identifier, revision, weights_digest = MODELS[0]
    model_dir = runner.root / "135m-weights"
    snapshot = """
import sys
from huggingface_hub import snapshot_download
snapshot_download(repo_id=sys.argv[1], revision=sys.argv[2], local_dir=sys.argv[3], token=False,
                  allow_patterns=['config.json','generation_config.json','tokenizer*','model.safetensors',
                                  'merges.txt','vocab.json','special_tokens_map.json','added_tokens.json',
                                  'chat_template.jinja'])
"""
    runner.command([runner.py, "-c", snapshot, identifier, revision, model_dir], root / "model-download.log", cap=160)
    verify(model_dir / "model.safetensors", weights_digest)
    write_json(root / "model-passport.json", {"model": identifier, "revision": revision, "weights": weights_digest,
               "files": {file.name: sha(file) for file in sorted(model_dir.iterdir()) if file.is_file()}})
    return model_dir


def gate(runner):
    root = runner.out / "shared-seed-gate"
    root.mkdir()
    workload = root / "workload.json"
    shutil.copyfile(runner.lab / workload.name, workload)
    workload_ids(workload)
    model_dir = download_model(runner, root)
    raw = runner.root / "raw-source-l2"
    gate_lane(runner, model_dir, workload, root, raw, "raw-prepare", "raw")
    seed = runner.root / "shared-seed-l2"
    runner.command([runner.py, runner.lab / "seed_transcode.py", "--raw-dir", raw,
                    "--raw-run", root / "raw-prepare", "--output", seed, "--ace-library", runner.ace],
                   root / "seed-transcode.log", env=dict(runner.env, PYTHONPATH=str(runner.source)), cap=240)
    manifest = seed / "seed-manifest.json"
    validate_manifest(manifest, read_json(root / "raw-prepare/result.json"))
    shutil.copyfile(manifest, root / manifest.name)
    runner.command([runner.py, runner.lab / "check_corruption.py", seed, runner.ace],
                   root / "codec-corruption.json", cap=120)
    # These are disposable runtime files. The manifest and replay receipts are already in evidence.
    shutil.rmtree(raw)
    shutil.copytree(seed / "raw", seed / "raw-b")
    lanes = {}
    for name in LANES:
        mode = "raw" if name.startswith("raw-") else name
        disk = seed / (mode if name != "raw-b" else name)
        lanes[name] = gate_lane(runner, model_dir, workload, root, disk, name, mode, manifest)
    sys.path.insert(0, str(runner.lab))
    from first_token_top2 import compare_lanes
    comparison = compare_lanes(lanes, PREFIX_IDS)
    if comparison["status"] != "PASS":
        raise RuntimeError(f"Shared-seed first-token gate {comparison['status']}")
    return {
        "status": comparison["status"],
        "prefixes": len(PREFIX_IDS),
        "arms": list(LANES),
        "verified_l2_and_cuda_retrieval_per_arm": len(PREFIX_IDS),
        "verified_host_kv_chunks_per_arm": 2 * len(PREFIX_IDS),
        "first_token_match": True,
        "exact_top2_matches_per_arm": {
            lane: comparison["summary"][lane]["top2_raw_logits_exact_matches_raw_a"] for lane in LANES
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=WORKER_SECONDS)
    parser.add_argument("--self-test", action="store_true", help="check the synthetic workload and compile the harness without CUDA or network")
    args = parser.parse_args()
    if not 0 < args.seconds <= WORKER_SECONDS:
        parser.error(f"use a worker cap of at most {WORKER_SECONDS}s")
    with tempfile.TemporaryDirectory(prefix="lmcache-6740-") as temp:
        root = Path(temp)
        if args.self_test:
            install_harness(root)
            for path in (root / "lmcache-e2e-1").glob("*.py"):
                compile(path.read_text(encoding="utf-8"), path.name, "exec")
            print("Replay self-test PASS: synthetic workload SHA-256 and harness syntax")
            return
        runner = Runner(root, args.seconds)
        runner.setup()
        print(json.dumps(gate(runner), sort_keys=True))


if __name__ == "__main__":
    main()
