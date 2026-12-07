# NBD-1 step 3

```bash
bash evidence/nbd1-step3/reproduce.sh WORK STEP2_WORK
```

Use the ace-core Step 2 working directory, its six original archive or image
files and the exact two Step 2 plugins. The Step 2 manifests identify their
bytes. The required runtime also includes nbdkit, the Step 0 nbdfuse, Python
SQLite/libnbd and Python 3.10 or later.

The benchmark runs the same queries and parameters on each export. A direct
raw SQLite connection produces the reference result before timings. Each query
class uses a fresh read-only mount and SQLite connection with the declared
pager settings. Archive and image data are in the OS cache. SQL timing covers
execute and materialization, after mount and connection setup.

The independent throughput test issues random 4 KiB reads on one async libnbd
connection with 4 or 16 requests outstanding and one pinned nbdkit worker.
Depth measures pipelining at the client. The client verifies every read after
the timed interval.
