# BLARIS-HAB

The adapter exposes BLARIS level 4 as a resident random-access codec in hw-apex-bench. The upstream safe mode is enabled. The archive is a single native stream containing its checkpoints. Full restore and range reads use the public BLARIS API or its stock CLI. The upstream pin offers Apache-2.0 or MIT. This integration selects Apache-2.0 and fetches the source at the recorded commit. [License](https://github.com/lis05/blaris/blob/2ab47fe837fdf1793019a933227a837decae7ef4/LICENSE-APACHE)

Run inside a scratch checkout with Linux, GCC and CPU0 available. Supply the original dickens file as `$DICKENS` and an unused directory for `$PREPARED` and `$ATTEMPT`. The two LZHB3 reference files are the previous ENC-RA-1 adapters.

```sh
cp evidence/blaris/reference/lzhb.sh codecs/lzhb.sh
cp evidence/blaris/reference/lzhb.cpp codecs/native/lzhb.cpp
for codec in blaris zstd_seekable lzhb; do
  ./run.sh --check "codecs/$codec.sh"
done
python3 evidence/blaris/run_locked.py prepare "$PREPARED" "$DICKENS"
flock /run/lock/ovh-bench.lock taskset -c 0 python3 evidence/blaris/run_locked.py measure "$PREPARED" "$ATTEMPT"
```

The preparation step checks the original input and reference archive hashes. The measured output is a native 200-request trace at 16 KiB, with verification outside each timed interval and A/A on the stock zstd-seekable reader. [Protocol](CALIBRATION.md) · [Results](RESULTS.md)

To reproduce the separate heap accounting on Ubuntu/glibc, run the following command against the accepted latency attempt. The probe verifies the archive hashes, all offsets and the returned bytes.

```sh
flock /run/lock/ovh-bench.lock taskset -c 0 python3 evidence/blaris/measure_memory.py "$PREPARED/prepared.json" "$ATTEMPT" memory.json
```
