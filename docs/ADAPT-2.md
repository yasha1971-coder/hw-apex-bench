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
