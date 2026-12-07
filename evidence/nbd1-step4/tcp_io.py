"""Own a TCP-only NBD endpoint on a capability-isolated loopback."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import nbd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nbd1-step3"))
import nbd_io as prior
import workload

VARIANTS = ("raw", "ace7", "zstd3", "xz64")
PROFILES = {
    "10g": ("10gbit", 10_000_000_000, 0),
    "1g": ("1gbit", 1_000_000_000, 0),
    "1g-rtt": ("1gbit", 1_000_000_000, 100),
    "100m": ("100mbit", 100_000_000, 0),
}
HOST = "127.0.0.1"
PORT = 10809
URI = f"nbd://{HOST}:{PORT}/"


def isolated_command(*command, pin=False):
    wrapper = ["unshare", "--user", "--map-root-user", "--net", "--mount", "--propagation", "private"]
    if pin:
        wrapper += ["taskset", "-c", "0"]
    return wrapper + list(command)


def enable_loopback(profile):
    current = os.readlink("/proc/self/ns/net")
    host = os.environ.get("NBD1_HOST_NETNS")
    if not host or current == host:
        raise RuntimeError("the loopback must be in a private network namespace")
    subprocess.run(["ip", "link", "set", "lo", "up"], check=True)
    if profile != "unshaped":
        name, _, delay = PROFILES[profile]
        command = ["tc", "qdisc", "add", "dev", "lo", "root", "netem", "limit", "10000", "rate", name]
        if delay:
            command += ["delay", f"{delay}us"]
        subprocess.run(command, check=True)
    return current


def queue_stats():
    return json.loads(subprocess.check_output(["tc", "-s", "-j", "qdisc", "show", "dev", "lo"]))[0]


def tx_bytes():
    for line in Path("/proc/net/dev").read_text().splitlines():
        name, _, fields = line.partition(":")
        if name.strip() == "lo":
            return int(fields.split()[8])
    raise RuntimeError("private loopback counters unavailable")


@contextmanager
def export(work, variant):
    with tempfile.TemporaryDirectory(prefix="t.", dir=work) as directory:
        directory = Path(directory)
        args = ["/usr/bin/nbdkit", "-f", "-i", HOST, "-p", str(PORT), *prior.step2.plugin_args(work, variant)]
        with (directory / "nbdkit.log").open("w+") as log:
            server = subprocess.Popen(args, stdout=log, stderr=log)
            try:
                for _ in range(500):
                    if server.poll() is not None:
                        log.seek(0)
                        raise RuntimeError(f"TCP nbdkit failed: {log.read().strip()}")
                    try:
                        with socket.create_connection((HOST, PORT), timeout=0.1):
                            break
                    except ConnectionRefusedError:
                        time.sleep(0.01)
                else:
                    raise TimeoutError("TCP nbdkit did not start")
                yield server, directory
            finally:
                if server.poll() is None:
                    server.terminate()
                    server.wait(timeout=10)


@contextmanager
def connection(_server):
    handle = nbd.NBD()
    handle.connect_tcp(HOST, str(PORT))
    try:
        if not handle.is_read_only() or handle.get_size() != prior.step0.RAW_BYTES:
            raise ValueError("the TCP export has unexpected geometry or permissions")
        yield handle
    finally:
        handle.shutdown()


@contextmanager
def mount(work, _server, directory):
    mount_dir = directory / "m"
    mount_dir.mkdir()
    image = mount_dir / "db"
    command = [str(work / "tools/usr/bin/nbdfuse"), "-r", "-s", str(image), URI]
    with (directory / "nbdfuse.log").open("w+") as log:
        worker = subprocess.Popen(command, stdout=log, stderr=log)
        try:
            for _ in range(500):
                if image.is_file():
                    break
                if worker.poll() is not None:
                    log.seek(0)
                    raise RuntimeError(f"TCP nbdfuse failed: {log.read().strip()}")
                time.sleep(0.01)
            else:
                raise TimeoutError("TCP nbdfuse mount did not appear")
            yield image
        finally:
            if image.exists():
                subprocess.run(["fusermount3", "-u", str(mount_dir)], check=True)
            try:
                worker.wait(timeout=5)
            except subprocess.TimeoutExpired:
                worker.terminate()
                worker.wait(timeout=5)


def adapt_prior():
    workload.export = export
    workload.connection = connection
    workload.mount = mount
    prior.connection = connection


def qualify(work):
    enable_loopback("unshaped")
    adapt_prior()
    pinned = prior.verify_inputs(work)
    lines = ["export\tsize_bytes\tarchive_sha256\texport_sha256\tboundary_reads\tintegrity_check"]
    for variant in VARIANTS:
        with export(work, variant) as (server, directory):
            prior.boundaries(work, server)
            with mount(work, server, directory) as image:
                with prior.database(image) as sql:
                    integrity = sql.execute("PRAGMA integrity_check").fetchall()
                digest = prior.fingerprint(image)
        if integrity != [("ok",)] or digest != prior.step0.RAW_SHA:
            raise ValueError(f"{variant} TCP round trip or SQLite integrity failed")
        name = prior.step2.FILES[variant]
        lines.append(f"{variant}\t{(work / name).stat().st_size}\t{pinned[name]}\t{digest}\tok\tok")
        print(f"{variant} TCP boundary / SHA-256 / integrity_check PASS", flush=True)
    path = work / "controls.tsv.part"
    path.write_text("\n".join(lines) + "\n")
    path.replace(work / "controls.tsv")


if __name__ == "__main__":
    qualify(Path(sys.argv[1]).resolve())
