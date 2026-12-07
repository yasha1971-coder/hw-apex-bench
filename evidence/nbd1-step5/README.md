# NBD-1 step 5

```bash
bash evidence/nbd1-step5/reproduce.sh WORK STEP1_WORK STEP2_WORK STEP3_WORK ACE_SOURCE ZSTD_SOURCE
```

Use the original Step 1 toolchain, Step 2 reader build and Step 3 archives and
SQLite fixtures on ace-core. The host needs QEMU/KVM, cpio, e2fsprogs, BusyBox,
Python 3.10, the host kernel modules, and permission to read the host kernel
image. The script builds a networkless, single-vCPU guest with the host kernel
ABI. The Linux host's page cache stays outside the experiment.

The dedicated guest disk is opened read-only with QEMU cache=none. The nbdkit
process joins an io.max cgroup before opening the archive. The SQLite client
and FUSE transport run outside that cgroup and communicate over local Unix
NBD. Guest block sector counters cross-check the per-device cgroup byte
counts. The baseline also verifies the effective rate with aligned direct I/O.

Guest page cache is dropped before each server starts and again after its
index is opened. The compressed readers release their mapping's page table
entries once the index is built. Mincore checks the archive itself at both
boundaries. The SQL series counts device bytes from the second boundary
through SQLite setup and all requests in the series. Archive open time and
bytes are recorded separately and combined in the detailed table.
