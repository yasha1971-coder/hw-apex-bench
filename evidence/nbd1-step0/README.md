# NBD-1 step 0

The image uses the January–March 2024 yellow taxi trip files, downloaded from the NYC TLC links. `parquet.sha256`, `duckdb.sha256` and `images.sha256` pin the data, SQL import tools and three final images. From the working directory, DuckDB 1.4.4 reads `create.sql` and creates `trips.sqlite`. Build the xz exports using the stock xz installed on ace-core.

```sh
xz -T2 -6 --check=crc64 --block-size=1MiB -c trips.sqlite > trips.1MiB.sqlite.xz
xz -T2 -6 --check=crc64 --block-size=64KiB -c trips.sqlite > trips.64KiB.sqlite.xz
sha256sum --strict -c images.sha256
```

Use the apt packages listed in the protocol, extracted into `WORK/tools`. Copy `run.py`, `admission.py`, `check-exports.sh` and the repository's existing `harness/nbd_xz_probe.py` into `WORK`. From there use the commands below. The correctness check mounts each export read-only via stock nbdfuse. The collector uses the shared lock and saves the observed bytes and raw times in restartable receipts.

```sh
bash check-exports.sh "$PWD"
python3 run.py collect "$PWD"
python3 run.py report "$PWD" "$PWD/report"
```

[Protocol and forecast](CALIBRATION.md) · [Results](RESULTS.md)
