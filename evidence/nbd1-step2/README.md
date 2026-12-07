# NBD-1 step 2

Run on the Step 1 host with the existing Step 0 and Step 1 work directories, a
clean ACEAPEX source tree at the Step 1 pin, and a clean zstd 1.5.7 tree with a
PIC static library. The Step 1 build supplies the exact old plugin, static
ACEAPEX encoder and nbdkit development header.

```bash
bash evidence/nbd1-step2/reproduce.sh WORK STEP0_WORK STEP1_WORK ACE_SOURCE ZSTD_SOURCE
```

The prepared ACEAPEX reader opens the outer archive and native member tables
once per nbdkit process. A worker owns one 64 KiB output buffer and, for the
main profile, four reusable entropy buffers and one zstd context. Each read
decodes every touched member afresh, verifies the member's native XXH3, and
only then copies the requested bytes. The adapter accepts fast members and the
main-profile literal modes produced here by the stock SQLite encoder. Other
tagged literal encodings are rejected at startup.

The zstd plugin uses the same nbdkit entry points, parses the standard seek
table once, and decodes each touched frame into the same reusable output
buffer. Each frame has the native zstd checksum enabled, verified by
`ZSTD_decompressDCtx`. The seek table omits its optional duplicate checksum.

The latency grid uses the original Step 1 binary for the old reader. In the
separate diagnostic runs, that same region implementation has clock hooks at
the table, decode and copy boundaries and around heap and libzstd context
operations. The instrumented legacy path shares the Step 2 plugin shell to
record server timestamps. The Step 1 region decode does not verify the
member's XXH3. The prepared reader verifies it on every request.
