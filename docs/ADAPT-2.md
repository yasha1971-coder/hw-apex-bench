# Region reader qualification and index accounting

This is a correctness gate for maintainers, not a new performance table.
Accept a reader only if 100% of the complete restores and both passes of the
identical byte-range trace match the original. Reject a missing required
sidecar, an altered stored artifact or a wrong byte. Compare indexed_zstd
with the existing native zstd-seekable reader on the same archive bytes;
it is a different reader, not a new format or ratio result.

## Two phases for every reader

- **First read:** each offset gets a fresh reader. Include opening and
  loading the stored index or building a lazy index, as actually done.
  Label the index source; do not equate a fresh reader with a cold OS cache.
- **Repeated read:** prepare one reader by running the same trace once, then
  replay it in the same order on that reader. No reopening or index rebuild.
  Reader caches can contribute to this mode and should be reported.
- For a timed follow-up use identical offsets, input, parameters and hardware
  in each phase. Report phase-specific p50/p99, cache regime and A/A. Keep
  index generation during archive creation separate from either read phase.
  Do not pool these samples or rename historical measurements.
- Total stored bytes = complete archive + all required external index files.
  Embedded indexes are already in the archive; never add them twice. Report
  embedded bytes separately where known; use unknown otherwise. An in-memory
  index is not extra stored bytes. Report no timing for unsupported axes.

## Run the checks

On Linux x86-64 with CPython 3.12:

```sh
./run.sh --check codecs/indexed_bzip2.sh
./run.sh --check codecs/indexed_zstd.sh
```

The JSON receipt separates `first_checks`, `repeat_checks`, the ordered trace,
and archive, external index and total stored bytes for the mixed fixture.
Checks use the same common-prefix offsets, including when a reader has a
longer fixture for extra index-specific probes.
The checker also exercises the existing native byte readers and both existing
Python byte readers in the two phases. The independent sequence-coordinate
qualification is not part of this byte-range check.

- **indexed_bzip2 2.0.1:** one worker, level-1 bzip2, native exported
  `.bz2idx` charged in the total. The first phase imports that sidecar.
- **indexed_zstd 1.7.2:** the same seekable zstd 1.5.7 encoder profile as
  `zstd-seekable` (level 3, 16 KiB frames), with a distinct Python reader.
  This reader builds its in-memory frame map on access. The stored archive
  includes the encoder's embedded seek table, whether or not the reader uses it.

Both adapters declare only the ratio axis. Byte-range checks do not qualify
timed region, encode or decode axes. No performance or publication results
are changed by this correctness check.
