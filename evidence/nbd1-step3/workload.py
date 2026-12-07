"""Replay the three SQLite query patterns and the two asynchronous NBD queues."""

import json
import os
from pathlib import Path
import random
import sys
import time

import nbd

from nbd_io import PAGE, connection, database, export, mount, step0

ROWS = 9_554_778
WINDOW = 4096
QUERIES = {
    "point": "SELECT total_amount FROM trips WHERE rowid = ?",
    "range": "SELECT count(*), round(sum(total_amount),2) FROM trips WHERE rowid BETWEEN ? AND ?",
    "aggregate": "SELECT PULocationID, count(*), round(sum(total_amount),2) "
                 "FROM trips GROUP BY PULocationID ORDER BY PULocationID",
}
COUNTS = {"point": 1000, "range": 100, "aggregate": 1}
DEPTHS = (4, 16)
QUEUE_READS = step0.ROUNDS * step0.READS


def plan_for(round_id):
    rng = random.Random(20261207300 + round_id)
    return {
        "point": [(i,) for i in rng.sample(range(1, ROWS + 1), COUNTS["point"])],
        "range": [(i, i + WINDOW - 1) for i in rng.sample(range(1, ROWS - WINDOW + 2), COUNTS["range"])],
        "aggregate": [()],
    }


def prepare(work):
    plans = [plan_for(i) for i in range(step0.ROUNDS)]
    with database(work / "trips.sqlite") as db:
        if db.execute("SELECT min(rowid), max(rowid), count(*) FROM trips").fetchone() != (1, ROWS, ROWS):
            raise ValueError("the SQLite rowid interval differs")
        query_plan = {}
        for kind, query in QUERIES.items():
            params = plans[0][kind][0]
            query_plan[kind] = [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + query, params)]
            if kind != "aggregate" and not any("USING INTEGER PRIMARY KEY" in p for p in query_plan[kind]):
                raise ValueError(f"{kind} does not use SQLite's primary rowid B-tree")
        aggregate = [db.execute(QUERIES["aggregate"]).fetchall()]
        if sum(row[1] for row in aggregate[0]) != ROWS:
            raise ValueError("grouped aggregation did not cover the image")
        expected = []
        for plan in plans:
            result = {kind: [db.execute(QUERIES[kind], values).fetchall() for values in plan[kind]]
                      for kind in ("point", "range")}
            if any(len(rows) != 1 for rows in result["point"]):
                raise ValueError("a planned rowid does not exist")
            if any(rows[0][0] != WINDOW for rows in result["range"]):
                raise ValueError("a planned range does not contain 4,096 rows")
            result["aggregate"] = aggregate
            expected.append(result)
    for name, value in (("plans", plans), ("expected", expected), ("query-plans", query_plan)):
        temp = work / (name + ".json.part")
        temp.write_text(json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n")
        temp.replace(work / (name + ".json"))


def warm_core():
    deadline = time.process_time_ns() + 250_000_000
    while time.process_time_ns() < deadline:
        pass


def read_sql(work, variant, kind, arguments, expected):
    values, times = [], []
    with export(work, variant) as (server, directory):
        with mount(work, server, directory) as image, database(image) as sql:
            warm_core()
            for params in arguments:
                start = time.perf_counter_ns()
                rows = sql.execute(QUERIES[kind], params).fetchall()
                times.append(time.perf_counter_ns() - start)
                values.append(rows)
    if [[list(row) for row in query] for query in values] != expected:
        raise ValueError(f"{variant} {kind}: SQL differs from the direct raw reference")
    return times


def offsets_for(work, round_id):
    traces = json.loads((work / "traces.json").read_text())
    offsets = [offset for trace in traces[round_id:] + traces[:round_id] for kind, offset in trace if kind == "A"]
    if len(offsets) != QUEUE_READS:
        raise ValueError("the queue trace length differs")
    return offsets


def fill_queue(handle, offsets, buffers, pending, next_request, depth):
    stop = min(next_request + depth - len(pending), len(offsets))
    for i in range(next_request, stop):
        pending[handle.aio_pread(buffers[i], offsets[i])] = i
    return stop


def read_queue(work, variant, offsets, depth):
    buffers = [nbd.Buffer(PAGE) for _ in offsets]
    with export(work, variant) as (server, _), connection(server) as handle:
        pending = {}
        warm_core()
        start = time.perf_counter_ns()
        next_request = fill_queue(handle, offsets, buffers, pending, 0, depth)
        while pending:
            if not handle.poll(15000):
                raise TimeoutError("NBD asynchronous read did not complete")
            for cookie in tuple(pending):
                if handle.aio_command_completed(cookie):
                    del pending[cookie]
            next_request = fill_queue(handle, offsets, buffers, pending, next_request, depth)
        elapsed = time.perf_counter_ns() - start
    with (work / "trips.sqlite").open("rb") as raw:
        for buf, offset in zip(buffers, offsets):
            if buf.to_bytearray() != os.pread(raw.fileno(), PAGE, offset):
                raise ValueError(f"{variant} QD{depth}: NBD answer differs at {offset}")
    return elapsed


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve())
