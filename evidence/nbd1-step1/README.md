# NBD-1 step 1

The read-only plugin maps an archive and forwards the part of each request in each container block to stock `aceapex_decompress_region`. Build against the pinned aceapex tree using `build.sh`. The plugin is built against the Ubuntu Jammy nbdkit plugin headers and uses API version 2.

The container uses a 32-byte header, followed by one 16-byte entry per block and the native payloads. Header fields are the 8-byte magic, uncompressed length (u64), block size (u32), a reserved zero (u32) and block count (u64). Each index entry has the payload offset (u64), payload length (u32), and a reserved zero (u32). Integers are little-endian. Payloads start at 8-byte boundaries. Archive sizes include the header, index and alignment padding.

Use the prepared Step 0 working directory for `$STEP0` and a checkout of the pinned ACEAPEX source for `$ACE`. Run from the benchmark repository root.

```sh
nbd_work=$(mktemp -d)
ln -s "$STEP0/trips.sqlite" "$nbd_work/trips.sqlite"
ln -s "$STEP0/traces.json" "$nbd_work/traces.json"
ln -s "$STEP0/tools" "$nbd_work/tools"
bash evidence/nbd1-step1/build.sh "$nbd_work" "$ACE"
(
  cd "$nbd_work"
  ./axn-pack 65536 trips.sqlite ace64.axn
  ./axn-pack 1048576 trips.sqlite ace1m.axn
  sha256sum trips.sqlite ace64.axn ace1m.axn > images.sha256
)
bash evidence/nbd1-step1/check-exports.sh "$nbd_work"
python3 evidence/nbd1-step1/measure.py collect "$nbd_work"
python3 evidence/nbd1-step1/measure.py report "$nbd_work" "$nbd_work/report"
```

The controller reuses the Step 0 observer and the exact traced offsets. The correctness script tests both archive boundaries, the short last block, and SQLite integrity through the live NBD exports. [Forecast](CALIBRATION.md) · [Results](RESULTS.md)
