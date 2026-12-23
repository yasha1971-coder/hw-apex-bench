#!/usr/bin/env python3
"""Reproduce the ClickBench MergeTree point-read experiment on an isolated server."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.parse import urlencode
from xml.sax.saxutils import escape

from cache_pages import PartPages, evict

RELEASE = "26.11.21.36"
REVISION = "cdf307afdd103888017b98e9a287c81f5a48f838"
SHA256_BINARY = "e6d8fab19e919017d66dd63d6477461df76bac86c2bbaabd881f691b0312f034"
SHA256_INPUT = "fa134fe101e68324e0de851146fda69624f5cbb707d387141d1c2a88a219a16d"
INPUT_URL = "https://datasets.clickhouse.com/hits_compatible/athena_partitioned/hits_0.parquet"
COLUMNS = {"watch_id": "UInt64", "event_time": "DateTime('UTC')", "url": "String", "resolution_width": "Int16"}
PROJECTIONS = (
    "toUInt64(assumeNotNull(WatchID)) AS watch_id, "
    "toDateTime(assumeNotNull(EventTime), 'UTC') AS event_time, "
    "assumeNotNull(URL) AS url, assumeNotNull(ResolutionWidth) AS resolution_width"
)
CODECS = {"lz4": "LZ4", "zstd1": "ZSTD(1)", "zstd3": "ZSTD(3)"}
BLOCKS = [(4096, 16384, 512), (16384, 65536, 2048), (65536, 1048576, 2048),
          (262144, 1048576, 32768)]
POINT_SETTINGS = {"max_threads": 1, "log_queries": 1, "log_profile_events": 1,
                  "force_primary_key": 1, "use_query_cache": 0, "use_query_condition_cache": 0,
                  "use_uncompressed_cache": 0, "use_columns_cache": 0, "enable_filesystem_cache": 0,
                  "local_filesystem_read_method": "pread"}


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def utc():
    return datetime.now(timezone.utc).isoformat()


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class SQL:
    def __init__(self, port):
        self.connection = http.client.HTTPConnection("127.0.0.1", port, timeout=120)

    def query(self, text, settings=None, query_id=None):
        params = {"max_threads": 1, "log_queries": 0}
        if settings:
            params.update(settings)
        if query_id is not None:
            params["query_id"] = query_id
        method = "/?" + urlencode(params)
        start = time.perf_counter_ns()
        self.connection.request("POST", method, body=text.encode())
        response = self.connection.getresponse()
        data = response.read()
        elapsed = (time.perf_counter_ns() - start) / 1000
        if response.status != 200:
            raise RuntimeError(f"ClickHouse {response.status}: {data.decode(errors='replace')}")
        return data, elapsed

    def rows(self, text, settings=None, query_id=None):
        data, elapsed = self.query(text + " FORMAT JSONEachRow", settings, query_id)
        return [json.loads(line) for line in data.splitlines()], elapsed

    def close(self):
        self.connection.close()


@contextmanager
def server(args, work):
    port = free_port()
    data = work / "data"
    data.mkdir()
    config = work / "config.xml"
    (work / "users.xml").write_text("""
<clickhouse>
  <profiles><default><max_threads>1</max_threads><max_memory_usage>6442450944</max_memory_usage></default></profiles>
  <users><default><password></password><networks><ip>127.0.0.1</ip></networks>
    <profile>default</profile><access_management>1</access_management></default></users>
</clickhouse>
""", encoding="utf-8")
    config.write_text(f"""
<clickhouse>
  <logger><level>information</level><console>1</console></logger>
  <listen_host>127.0.0.1</listen_host><http_port>{port}</http_port>
  <path>{escape(str(data))}/</path>
  <tmp_path>{escape(str(work))}/tmp/</tmp_path>
  <user_files_path>{escape(str(args.dataset.parent))}/</user_files_path>
  <users_config>{escape(str(work / "users.xml"))}</users_config>
  <mark_cache_size>67108864</mark_cache_size><uncompressed_cache_size>0</uncompressed_cache_size>
  <max_server_memory_usage>6442450944</max_server_memory_usage>
  <max_connections>32</max_connections><max_thread_pool_size>256</max_thread_pool_size>
  <background_schedule_pool_size>16</background_schedule_pool_size>
  <background_buffer_flush_schedule_pool_size>4</background_buffer_flush_schedule_pool_size>
  <background_message_broker_schedule_pool_size>4</background_message_broker_schedule_pool_size>
  <background_distributed_schedule_pool_size>4</background_distributed_schedule_pool_size>
  <background_move_pool_size>4</background_move_pool_size>
  <background_fetches_pool_size>4</background_fetches_pool_size>
  <query_log><database>system</database><table>query_log</table>
    <partition_by>toYYYYMM(event_date)</partition_by><flush_interval_milliseconds>600000</flush_interval_milliseconds>
  </query_log>
</clickhouse>
""", encoding="utf-8")
    command = ["taskset", "-c", str(args.server_cpu), str(args.binary), "server", "--config-file", str(config)]
    sql = SQL(port)
    with (args.output / "server.log").open("wb") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 90
            while True:
                try:
                    sql.query("SELECT 1")
                    break
                except (OSError, http.client.HTTPException):
                    if process.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError("The isolated server did not start. See server.log.")
                    sql.close()
                    time.sleep(.25)
            yield sql
        finally:
            sql.close()
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def prepare_source(sql, args):
    sql.query("CREATE DATABASE bench")
    columns = ", ".join(f"{name} {typ}" for name, typ in COLUMNS.items())
    sql.query(f"CREATE TABLE bench.source ({columns}) ENGINE = Memory")
    sql.query(f"INSERT INTO bench.source SELECT {PROJECTIONS} FROM file('hits_0.parquet', Parquet)")
    baseline, _ = sql.rows("""SELECT count() AS rows, uniqExact(watch_id) AS unique_keys,
        min(watch_id) AS min_key, max(watch_id) AS max_key, avg(length(url)) AS url_bytes_per_row
        FROM bench.source""")
    stats = baseline[0]
    if int(stats["rows"]) != 1_000_000 or int(stats["unique_keys"]) != int(stats["rows"]):
        raise ValueError(f"The input is not the fixed million-row shard with a unique primary key: {stats}")
    rows, _ = sql.rows("SELECT * FROM bench.source "
                       f"ORDER BY cityHash64(watch_id, toUInt64({args.seed})), watch_id LIMIT {args.requests}")
    expected = {int(row["watch_id"]): row for row in rows}
    if len(expected) != args.requests or 0 in expected:
        raise ValueError("Expected distinct keys and a known missing key")
    dump(args.output / "input.json", {"data": stats, "sample_order": list(expected)})
    return expected


def table(sql, codec, low, high, granularity):
    fields = ", ".join(f"{name} {typ} CODEC({CODECS[codec]})" for name, typ in COLUMNS.items())
    sql.query(f"""CREATE TABLE bench.t ({fields})
        ENGINE = MergeTree ORDER BY watch_id SETTINGS index_granularity={granularity},
        index_granularity_bytes=0, min_compress_block_size={low}, max_compress_block_size={high},
        min_rows_for_wide_part=0, min_bytes_for_wide_part=0""")
    for parity in (0, 1):
        sql.query(f"INSERT INTO bench.t SELECT * FROM bench.source WHERE cityHash64(watch_id) % 2 = {parity}")
    query = "SELECT name, part_type, path, rows, marks FROM system.parts WHERE database='bench' AND table='t' AND active"
    before, _ = sql.rows(query)
    sql.query("OPTIMIZE TABLE bench.t FINAL")
    after, _ = sql.rows(query)
    if len(after) != 1 or after[0]["part_type"] != "Wide" or int(after[0]["rows"]) != 1_000_000:
        raise RuntimeError(f"OPTIMIZE TABLE FINAL did not leave one complete Wide part: {after}")
    size, _ = sql.rows("""SELECT name, type, data_compressed_bytes, data_uncompressed_bytes, marks_bytes
                          FROM system.columns WHERE database='bench' AND table='t' ORDER BY name""")
    check, _ = sql.rows("CHECK TABLE bench.t", {"check_query_single_value_result": 0})
    if not check or any(int(row["is_passed"]) != 1 for row in check):
        raise RuntimeError(f"CHECK TABLE did not confirm the stored part checksums: {check}")
    return before, after, size


def point(sql, column, key, expected, query_id=None):
    settings = POINT_SETTINGS if query_id is not None else POINT_SETTINGS | {"log_queries": 0}
    rows, elapsed = sql.rows(f"SELECT {column} FROM bench.t WHERE watch_id = {key}", settings, query_id)
    want = [{column: expected[key][column]}] if key in expected else []
    if rows != want:
        raise RuntimeError(f"Point result differs from source projection: {column}/{key}")
    return elapsed


def run_case(sql, args, work, case, expected):
    codec, low, high, granularity = case
    name = f"{codec}__{low}__{high}__{granularity}"
    dest = args.output / name
    dest.mkdir()
    print(utc(), "case start", name, flush=True)
    before, after, sizes = table(sql, *case)
    part = after[0]
    dump(dest / "case.json", {"codec": codec, "min_block": low, "max_block": high,
         "index_granularity": granularity, "active_parts": [{k: v for k, v in part.items() if k != "path"}],
         "parts_before_optimize": len(before), "rows": int(part["rows"]), "check_table": "PASS"})
    (dest / "columns.jsonl").write_text("".join(json.dumps(row) + "\n" for row in sizes), encoding="utf-8")
    keys = list(expected)
    plan, _ = sql.query(f"EXPLAIN indexes = 1 SELECT url FROM bench.t WHERE watch_id = {keys[0]}",
                        POINT_SETTINGS | {"log_queries": 0})
    (dest / "explain.txt").write_bytes(plan)
    if b"PrimaryKey" not in plan:
        raise RuntimeError("EXPLAIN did not show a primary-key index read")
    point(sql, "url", 0, expected)
    with PartPages(part["path"], work) as pages, (dest / "requests.jsonl").open("w", encoding="utf-8") as log:
        for repeat, order in (("a", ("warm", "cold")), ("b", ("cold", "warm"))):
            for temperature in order:
                for column in COLUMNS:
                    files = pages.for_projection(column)
                    for file in files:
                        file.warm()
                    warmup_until = time.monotonic() + .250
                    while time.monotonic() < warmup_until:
                        point(sql, column, keys[0], expected)
                    for index, key in enumerate(keys):
                        query_id = f"chpoint-{name}-{repeat}-{temperature}-{column}-{index:04d}"
                        row = {"query_id": query_id, "pass": repeat, "cache": temperature,
                               "column": column, "key": key}
                        if temperature == "cold":
                            sql.query("SYSTEM DROP MARK CACHE")
                            resident = evict(files)
                            row.update(cold_evicted=resident == 0, cold_resident_pages=resident)
                        row["client_us"] = point(sql, column, key, expected, query_id)
                        log.write(json.dumps(row, separators=(",", ":")) + "\n")
                    log.flush()
    sql.query("SYSTEM FLUSH LOGS")
    query = f"""SELECT query_id, query_duration_ms,
        toUnixTimestamp64Micro(event_time_microseconds) - toUnixTimestamp64Micro(query_start_time_microseconds) AS server_us,
        read_rows, read_bytes, result_rows, ProfileEvents
        FROM system.query_log WHERE type='QueryFinish' AND startsWith(query_id,'chpoint-{name}-')
        ORDER BY query_id FORMAT JSONEachRow"""
    data, _ = sql.query(query)
    (dest / "query_log.jsonl").write_bytes(data)
    if len(data.splitlines()) != 4 * len(COLUMNS) * len(keys):
        raise RuntimeError(f"Timed requests and complete query-log rows differ in {name}")
    sql.query("DROP TABLE bench.t SYNC")
    print(utc(), "case complete", name, flush=True)


def cpu_record(cpu):
    root = Path(f"/sys/devices/system/cpu/cpu{cpu}")
    return {"cpu": cpu, **{file.name: file.read_text().strip() for file in (
        root / "topology/thread_siblings_list", root / "cpufreq/scaling_governor",
        root / "cpufreq/scaling_cur_freq") if file.is_file()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for param in ("binary", "dataset", "output"):
        parser.add_argument(f"--{param}", required=True, type=lambda s: Path(s).resolve())
    parser.add_argument("--scratch", type=lambda s: Path(s).resolve(), default=Path("/var/tmp"))
    parser.add_argument("--server-cpu", type=int, default=2)
    parser.add_argument("--client-cpu", type=int, default=3)
    parser.add_argument("--seed", type=int, default=133633)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--keep-work", action="store_true")
    args = parser.parse_args()
    args.requests = 5 if args.smoke else 1000
    if args.seed < 0 or args.seed >= 2**64:
        parser.error("--seed must be an unsigned 64-bit integer")
    if args.dataset.name != "hits_0.parquet" or sha(args.dataset) != SHA256_INPUT or sha(args.binary) != SHA256_BINARY:
        parser.error("Use the pinned executable and unchanged official shard")
    if shutil.disk_usage(args.scratch).free < 40_000_000_000:
        parser.error("The benchmark scratch filesystem is below the BUS 40 GB threshold")
    allowed = os.sched_getaffinity(0)
    server_cpu, client_cpu = cpu_record(args.server_cpu), cpu_record(args.client_cpu)
    siblings = server_cpu.get("thread_siblings_list")
    if (not {args.server_cpu, args.client_cpu}.issubset(allowed)
            or args.server_cpu == args.client_cpu or siblings == client_cpu.get("thread_siblings_list")):
        parser.error("Choose two permitted CPUs on distinct physical cores")
    args.output.mkdir()
    work = Path(tempfile.mkdtemp(prefix="hw-clickhouse-point-reads.", dir=args.scratch))
    os.sched_setaffinity(0, {args.client_cpu})
    passport = {
        "started_utc": utc(), "load_start": Path("/proc/loadavg").read_text().strip(),
        "platform": platform.platform(), "lscpu": subprocess.check_output(["lscpu"], text=True).splitlines(),
        "clickhouse": RELEASE, "clickhouse_commit": REVISION, "release_binary_sha256": SHA256_BINARY,
        "dataset_url": INPUT_URL, "dataset_sha256": SHA256_INPUT, "server_affinity": server_cpu,
        "client_affinity": client_cpu, "server_command": ["taskset", "-c", args.server_cpu, "clickhouse", "server", "--config-file", "config.xml"],
        "scratch_filesystem": subprocess.check_output(["findmnt", "-n", "-T", str(work), "-o", "FSTYPE,SOURCE"], text=True).strip(),
        "configuration_sha256": None, "point_settings": POINT_SETTINGS, "sample_seed": args.seed,
        "requests_per_projection_policy_and_pass": args.requests, "smoke": args.smoke,
        "defaults": "Explicit MergeTree and session overrides. See CALIBRATION.md and case.json.",
        "server_clock": "query_log finish minus start microsecond timestamps, recorded with integer query_duration_ms",
        "client_clock": "monotonic HTTP request and complete response, loopback keep-alive, no response compression",
        "cache_policy": "isolated mark cache and verified OS residency of selected part files; primary index stays loaded",
    }
    done = False
    try:
        with server(args, work) as sql:
            version, _ = sql.rows("SELECT version() AS version")
            if version[0]["version"] != RELEASE:
                raise RuntimeError(f"Unexpected server version: {version}")
            passport["configuration_sha256"] = sha(work / "config.xml")
            dump(args.output / "passport.json", passport)
            expected = prepare_source(sql, args)
            cases = [(codec, low, high, g) for codec in CODECS for low, high, matching in BLOCKS
                     for g in (8192, matching)]
            if args.smoke:
                cases = [("lz4", 16384, 65536, 2048)]
            for case in cases:
                run_case(sql, args, work, case, expected)
        done = True
    finally:
        passport["ended_utc"] = utc()
        passport["load_end"] = Path("/proc/loadavg").read_text().strip()
        passport["server_affinity_end"] = cpu_record(args.server_cpu)
        passport["complete"] = done
        dump(args.output / "passport.json", passport)
        if not args.keep_work:
            shutil.rmtree(work)


if __name__ == "__main__":
    main()
