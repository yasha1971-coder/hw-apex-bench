"""Start one bounded pod and publish only receipt-delivery progress."""

import base64
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import re
import secrets
import shlex
import signal
import subprocess
import sys
import time
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gpu-vram"))
import runpod


POD_STOP_MINUTES = 119
CONTAINER_WALL_MINUTES = 116
CONTROLLER_WAIT_MINUTES = 117
WORKER_MEASURE_MINUTES = 101
RECEIPT_WAIT_SECONDS = 900


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout.strip()


def check_route():
    return f"repos/{os.environ['GITHUB_REPOSITORY']}/check-runs"


def mark_ready(owner, commit, pod_id):
    return gh("api", check_route(), "-f", f"name=KV receipt {owner.split('-')[0]}",
              "-f", f"head_sha={commit}", "-f", "status=in_progress",
              "-f", f"external_id={pod_id}", "--jq", ".id")


def wait_for_ack(pod_id, limit):
    runpod.pod_route(pod_id)
    endpoint = f"https://{pod_id}-{runpod.POD_PORT}.proxy.runpod.net/status"
    while time.monotonic() < limit:
        try:
            status, data = runpod.fetch(endpoint, limit=64)
            if status == 200 and data in (b"acknowledged\n", b"acknowledged-failed\n"):
                return data == b"acknowledged\n"
        except (OSError, TimeoutError, URLError):
            pass
        time.sleep(5)
    raise TimeoutError("private receipt was not acknowledged")


def run(key, recipient):
    owner = f"{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    commit = os.environ["GITHUB_SHA"]
    if not re.fullmatch(r"[1-9][0-9]*-1", owner) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("unexpected run identity")
    if any(p.get("name", "").startswith("kv-receipt-") for p in runpod.owned_pods(key)):
        raise RuntimeError("an earlier KV pod is still listed")
    started = time.monotonic()
    now = datetime.now(timezone.utc)
    stop_at = (now + timedelta(minutes=POD_STOP_MINUTES)).isoformat(timespec="seconds")
    name = f"kv-receipt-{owner}-{secrets.token_hex(4)}"
    request = runpod.create_request(name, os.environ["CUDA_IMAGE"], commit, commit, "", stop_at)
    request["gpu"]["minCudaVersion"] = "13.0"
    source = f"https://codeload.github.com/yasha1971-coder/hw-apex-bench/tar.gz/{commit}"
    worker = shlex.join(["bash", "/root/code/benchmarks/kv-h100/worker.sh"])
    request["cmd"] = [
        "unset RUNPOD_API_KEY GH_TOKEN; umask 077; cd /root; mkdir code; "
        "apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq ca-certificates curl >/dev/null 2>&1; "
        f"curl -fLsS --retry 2 --max-time 180 {shlex.quote(source)} | tar -xz -C code --strip-components=1; "
        "test -s code/benchmarks/kv-cache/gen.py; test -s code/benchmarks/kv-cache/kvgpu.cu; "
        f"exec {worker}"
    ]
    request["env"] = {
        "KV_RECIPIENT_B64": recipient,
        "KV_RUN_ID": owner,
        "KV_START": str(int(now.timestamp())),
        "KV_MEASURE_DEADLINE": str(int(now.timestamp()) + WORKER_MEASURE_MINUTES * 60),
        "KV_RECEIPT_WAIT_SECONDS": str(RECEIPT_WAIT_SECONDS),
    }
    # Leave time for receipt pickup and API deletion before the provider stop.
    request["entrypoint"][2] = f"{CONTAINER_WALL_MINUTES}m"
    deadline = started + CONTROLLER_WAIT_MINUTES * 60
    pod_id = progress = None
    possibly_created = False
    success = False
    try:
        possibly_created = True
        status, pod = runpod.api(key, "POST", "/pods", {201, 400, 401, 402, 403, 409, 422, 429}, request)
        if status != 201:
            possibly_created = False
            raise RuntimeError("pod create rejected")
        pod_id = pod["id"]
        runpod.check_created(pod, stop_at, {})
        print("Pod provisioned", flush=True)
        progress = mark_ready(owner, commit, pod_id)
        success = wait_for_ack(pod_id, deadline)
        if not success:
            raise RuntimeError("worker failed and its receipt was acknowledged")
    finally:
        try:
            if possibly_created and not pod_id:
                for delay in (0, 3, 10):
                    time.sleep(delay)
                    pod_id = runpod.lookup(key, name)
                    if pod_id:
                        break
            if pod_id:
                runpod.delete(key, pod_id)
                print("Pod deletion confirmed", flush=True)
        except Exception:
            success = False
            raise
        finally:
            if progress:
                gh("api", f"{check_route()}/{progress}", "--method", "PATCH", "-f", "status=completed",
                   "-f", f"conclusion={'success' if success else 'failure'}", "--silent")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, runpod.interrupted)
    try:
        key = os.environ.pop("RUNPOD_API_KEY").strip()
        recipient = os.environ.pop("KV_RECIPIENT_B64")
        if not key or not (200 < len(recipient) <= 8192):
            raise ValueError("missing run credentials")
        pem = base64.b64decode(recipient, validate=True)
        subprocess.run(["openssl", "x509", "-inform", "PEM", "-noout"], input=pem,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        run(key, recipient)
    except (Exception, KeyboardInterrupt):
        print("FAIL", flush=True)
        raise SystemExit(1)
    print("PASS", flush=True)
