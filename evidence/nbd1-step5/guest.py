#!/usr/bin/env python3
"""Cold NBD queries in the isolated benchmark VM."""

from contextlib import closing, contextmanager
import ctypes
import gzip
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback

import nbd

DATA = Path("/data")
EXCHANGE = Path("/exchange")
RUNTIME = Path("/run/bench")
CGROUP = Path("/sys/fs/cgroup")
BLOCK = Path("/dev/vda")
RAW_BYTES = 1_126_711_296
RAW_SHA = "1cab652605d1b9538c54b1a2bac05965d7cbc18570ad2c7034adbbc1c7aa8e7c"
MEMBER = 65536
PAGE = 4096
MIB = 1024 * 1024
FILES = {"raw": "trips.sqlite", "ace7": "ace7.axn", "zstd3": "zstd3.zst"}
PLUGINS = {"raw": "/usr/bin/raw.so", "ace7": "/usr/bin/ace-cold.so", "zstd3": "/usr/bin/zstd-cold.so"}
QUERIES = {
    "point": "SELECT total_amount FROM trips WHERE rowid = ?",
    "range": "SELECT count(*), round(sum(total_amount),2) FROM trips WHERE rowid BETWEEN ? AND ?",
    "aggregate": "SELECT PULocationID, count(*), round(sum(total_amount),2) "
                 "FROM trips GROUP BY PULocationID ORDER BY PULocationID",
}
LAYOUT = {"point": 1000, "range": 100, "aggregate": 1}


def require_guest():
    if "nbd1step5=1" not in Path("/proc/cmdline").read_text().split():
        raise RuntimeError("cold-cache commands are restricted to the Step 5 VM")


def drop_caches():
    require_guest()
    os.sync()
    Path("/proc/sys/vm/drop_caches").write_text("3\n")


def atomic_json(path, value):
    temp = path.with_suffix(".part")
    temp.write_text(json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n")
    temp.replace(path)


def file_sha(path):
    digest = sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(MIB), b""):
            digest.update(data)
    return digest.hexdigest()


def resident_pages(path):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int,
                          ctypes.c_int, ctypes.c_int, ctypes.c_long]
    libc.mmap.restype = ctypes.c_void_p
    libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
    libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    with path.open("rb") as stream:
        length = os.fstat(stream.fileno()).st_size
        mapped = libc.mmap(None, length, 0, mmap.MAP_SHARED, stream.fileno(), 0)
        if mapped == ctypes.c_void_p(-1).value:
            raise OSError(ctypes.get_errno(), "mmap for mincore")
        try:
            page = os.sysconf("SC_PAGE_SIZE")
            entries = (ctypes.c_ubyte * ((length + page - 1) // page))()
            if libc.mincore(mapped, length, entries):
                raise OSError(ctypes.get_errno(), "mincore")
            return sum(value & 1 for value in entries)
        finally:
            libc.munmap(mapped, length)


def device_key():
    dev = BLOCK.stat().st_rdev
    return f"{os.major(dev)}:{os.minor(dev)}"


def device_bytes():
    fields = Path("/sys/class/block/vda/stat").read_text().split()
    return int(fields[2]) * 512


def rbytes(group):
    for line in (group / "io.stat").read_text().splitlines():
        key, *counters = line.split()
        if key == device_key():
            values = dict(item.split("=", 1) for item in counters)
            if "rbytes" in values:
                return int(values["rbytes"])
    return 0


def reconcile_group(group, group_start, device_start):
    stat_path = Path("/sys/class/block/vda/stat")
    for _ in range(100):
        if int(stat_path.read_text().split()[8]) == 0:
            break
        time.sleep(0.01)
    group_delta = rbytes(group) - group_start
    device_delta = device_bytes() - device_start
    if abs(group_delta - device_delta) > max(MIB, device_delta * 0.002):
        raise ValueError(f"cgroup and device read bytes differ: {group_delta} vs {device_delta}")
    return group_delta, device_delta


@contextmanager
def io_group(rate):
    group = CGROUP / "bench-reader"
    group.mkdir()
    try:
        cap = str(rate) if rate else "max"
        (group / "io.max").write_text(f"{device_key()} rbps={cap}\n")
        setting = (group / "io.max").read_text().strip()
        if rate and not setting.startswith(f"{device_key()} rbps={rate} "):
            raise ValueError(f"guest io.max differs: {setting!r}")
        yield group, setting
    finally:
        group.rmdir()


def as_group(group, args):
    return [sys.executable, __file__, "exec", str(group), *map(str, args)]


@contextmanager
def export(variant, group):
    with tempfile.TemporaryDirectory(prefix="nbd-", dir="/tmp") as name:
        folder = Path(name)
        sock = folder / "nbd.sock"
        archive = DATA / FILES[variant]
        args = ["/usr/bin/nbdkit", "-f", "-r", "-t", "1", "-U", sock,
                PLUGINS[variant], f"file={archive}"]
        with (folder / "nbdkit.log").open("w+") as log:
            server = subprocess.Popen(as_group(group, args), stdout=log, stderr=log)
            try:
                for _ in range(3000):
                    if sock.is_socket():
                        break
                    if server.poll() is not None:
                        log.seek(0)
                        raise RuntimeError(f"nbdkit failed: {log.read().strip()}")
                    time.sleep(0.01)
                else:
                    raise TimeoutError("local NBD socket did not appear")
                yield sock, folder
            finally:
                if server.poll() is None:
                    server.terminate()
                    server.wait(timeout=10)


@contextmanager
def connection(sock):
    handle = nbd.NBD()
    handle.connect_unix(str(sock))
    try:
        if not handle.is_read_only() or handle.get_size() != RAW_BYTES:
            raise ValueError("the NBD export has unexpected geometry or permissions")
        yield handle
    finally:
        handle.shutdown()


@contextmanager
def fuse_mount(sock, folder):
    mount_dir = folder / "m"
    mount_dir.mkdir()
    image = mount_dir / "db"
    uri = f"nbd+unix:///?socket={sock}"
    args = ["/usr/bin/nbdfuse", "-r", "-s", image, uri]
    with (folder / "nbdfuse.log").open("w+") as log:
        worker = subprocess.Popen(args, stdout=log, stderr=log)
        try:
            for _ in range(1000):
                if image.is_file():
                    break
                if worker.poll() is not None:
                    log.seek(0)
                    raise RuntimeError(f"nbdfuse failed: {log.read().strip()}")
                time.sleep(0.01)
            else:
                raise TimeoutError("nbdfuse mount did not appear")
            yield image
        finally:
            if image.exists():
                subprocess.run(["/usr/bin/fusermount3", "-u", mount_dir], check=True)
            try:
                worker.wait(timeout=5)
            except subprocess.TimeoutExpired:
                worker.terminate()
                worker.wait(timeout=5)


@contextmanager
def database(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as sql:
        sql.execute("PRAGMA cache_size=-2048")
        sql.execute("PRAGMA mmap_size=0")
        sql.execute("PRAGMA temp_store=MEMORY")
        sql.execute("PRAGMA query_only=ON")
        sql.execute("PRAGMA schema_version").fetchone()
        yield sql


def warm_core():
    deadline = time.process_time_ns() + 250_000_000
    while time.process_time_ns() < deadline:
        pass


def qualify(variant, pins):
    path = DATA / FILES[variant]
    fingerprint = file_sha(path)
    if fingerprint != pins[path.name]:
        raise ValueError(f"{variant}: source SHA-256 differs")
    with io_group(None) as (group, _), export(variant, group) as (sock, work):
        end = (RAW_BYTES - 1) // MEMBER * MEMBER
        with connection(sock) as handle, (DATA / FILES["raw"]).open("rb") as raw:
            for offset in (MEMBER - PAGE // 2, end - PAGE // 2, RAW_BYTES - PAGE):
                if handle.pread(PAGE, offset) != os.pread(raw.fileno(), PAGE, offset):
                    raise ValueError(f"{variant}: boundary differs at {offset}")
        with fuse_mount(sock, work) as image:
            with database(image) as sql:
                if sql.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError(f"{variant}: SQLite integrity_check failed")
            digest = file_sha(image)
        if digest != RAW_SHA:
            raise ValueError(f"{variant}: full NBD image differs")
    return {"export": variant, "size_bytes": path.stat().st_size, "archive_sha256": fingerprint,
            "export_sha256": digest, "integrity_check": "ok", "boundary_reads": "ok"}


def run_sql(variant, kind, rate, arguments, expected):
    path = DATA / FILES[variant]
    drop_caches()
    initial_pages = resident_pages(path)
    if initial_pages:
        raise ValueError(f"{variant}: {initial_pages} pages resident before NBD startup")
    times, values = [], []
    with io_group(rate) as (group, setting):
        open_group, open_device = rbytes(group), device_bytes()
        opened_ns = time.perf_counter_ns()
        with export(variant, group) as (sock, work):
            open_elapsed = time.perf_counter_ns() - opened_ns
            startup, startup_device = reconcile_group(group, open_group, open_device)
            drop_caches()
            pre_query_pages = resident_pages(path)
            if pre_query_pages:
                raise ValueError(f"{variant}: {pre_query_pages} pages after post-index cache drop")
            query_group, query_device = rbytes(group), device_bytes()
            with fuse_mount(sock, work) as image, database(image) as sql:
                schema_bytes = rbytes(group) - query_group
                warm_core()
                for params in arguments:
                    start = time.perf_counter_ns()
                    rows = sql.execute(QUERIES[kind], params).fetchall()
                    times.append(time.perf_counter_ns() - start)
                    values.append(rows)
            query, query_disk = reconcile_group(group, query_group, query_device)
    if [[list(row) for row in query] for query in values] != expected:
        raise ValueError(f"{variant} {kind}: SQL differs from the direct raw reference")
    return {
        "times_ns": times, "io_max": setting, "startup_ns": open_elapsed,
        "startup_bytes": startup, "startup_device_bytes": startup_device, "query_bytes": query,
        "query_device_bytes": query_disk, "schema_bytes": schema_bytes,
        "resident_before_open": initial_pages, "resident_before_queries": pre_query_pages,
    }


def direct_read(count):
    require_guest()
    fd = os.open(DATA / FILES["raw"], os.O_RDONLY | os.O_DIRECT)
    try:
        with mmap.mmap(-1, MIB) as buffer:
            warm_core()
            started = time.perf_counter_ns()
            for _ in range(count):
                if os.readv(fd, [buffer]) != MIB:
                    raise ValueError("short direct I/O control read")
            elapsed = time.perf_counter_ns() - started
    finally:
        os.close(fd)
    print(elapsed)


def probe(rate):
    count = 512 if rate == 250_000_000 else 256
    payload = count * MIB
    drop_caches()
    with io_group(rate) as (group, setting):
        start = device_bytes()
        elapsed = int(subprocess.check_output(as_group(group, [sys.executable, __file__, "direct", str(count)]),
                                              text=True))
        read, device = reconcile_group(group, 0, start)
    rate_bps = payload * 1e9 / elapsed
    if read < payload or not 0.85 * rate <= rate_bps <= 1.05 * rate:
        raise ValueError(f"io.max probe did not establish the rate: {rate_bps:.1f} B/s, {read} bytes")
    return {"io_max": setting, "bytes": read, "device_bytes": device, "ns": elapsed, "bps": rate_bps}


def serve():
    require_guest()
    (CGROUP / "cgroup.subtree_control").write_text("+io\n")
    plans = json.loads((RUNTIME / "plans.json").read_text())
    with gzip.open(RUNTIME / "expected.json.gz", "rt") as stream:
        answers = json.load(stream)
    pins = dict((line.split()[1], line.split()[0]) for line in (RUNTIME / "images.sha256").read_text().splitlines())
    atomic_json(EXCHANGE / "ready.json", {
        "kernel": os.uname().release, "nr_cpu": os.cpu_count(), "device": device_key(),
        "sqlite": sqlite3.sqlite_version, "nbd": nbd.NBD().get_version(),
        "nbdkit": subprocess.check_output(["/usr/bin/nbdkit", "--version"], text=True).strip(),
        "controllers": (CGROUP / "cgroup.controllers").read_text().strip(),
    })
    command = EXCHANGE / "command.json"
    last = None
    while True:
        if not command.is_file():
            time.sleep(0.1)
            continue
        request = json.loads(command.read_text())
        token = request["token"]
        if last == token:
            time.sleep(0.1)
            continue
        last = token
        try:
            action = request["action"]
            if action == "qualify":
                result = qualify(request["export"], pins)
            elif action == "probe":
                result = probe(request["rate"])
            elif action == "observe":
                kind = request["kind"]
                i = request["round"]
                result = run_sql(request["export"], kind, request["rate"], plans[i][kind], answers[i][kind])
            elif action == "shutdown":
                atomic_json(EXCHANGE / f"{token}.json", {"ok": True})
                subprocess.run(["/bin/busybox", "poweroff", "-f"], check=True)
                return
            else:
                raise ValueError(action)
            response = {"ok": True, **result}
        except Exception as error:
            traceback.print_exc()
            response = {"ok": False, "error": f"{type(error).__name__}: {error}"}
        atomic_json(EXCHANGE / f"{token}.json", response)


if __name__ == "__main__":
    require_guest()
    if len(sys.argv) == 3 and sys.argv[1] == "direct" and sys.argv[2] in ("256", "512"):
        direct_read(int(sys.argv[2]))
    elif len(sys.argv) > 2 and sys.argv[1] == "exec":
        (Path(sys.argv[2]) / "cgroup.procs").write_text("0\n")
        os.execv(sys.argv[3], sys.argv[3:])
    else:
        serve()
