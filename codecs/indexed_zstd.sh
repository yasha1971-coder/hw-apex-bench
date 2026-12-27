#!/usr/bin/env bash
set -euo pipefail
INDEXED_READER=indexed_zstd
source "$(dirname -- "${BASH_SOURCE[0]}")/python/indexed_reader_common.sh"
codec_name() { echo indexed-zstd; }
codec_version() { echo 1.7.2; }
codec_configuration() {
  echo '{"qualification_region_phases":true,"reader_backend":"python-correctness","input_domain":"bytes","coordinate_domain":"byte","format":"zstd-seekable","same_format_as":"zstd-seekable","encoder_version":"1.5.7","level":3,"granularity":16384,"encoder_threads":1,"decoder_threads":1,"index_source":"lazy-frame-scan"}'
}
codec_build() {
  indexed_build
  local z="$HB_CHECK_WORK/deps/zstd"
  hb_checkout https://github.com/facebook/zstd.git f8745da6ff1ad1e7bab384bd1f9d742439278e99 "$z"
  make -C "$z/contrib/seekable_format/examples" -j"$HB_JOBS" seekable_compression
}
indexed_zstd_encoder() { printf '%s\n' "$HB_CHECK_WORK/deps/zstd/contrib/seekable_format/examples/seekable_compression"; }
codec_build_artifacts() {
  indexed_python build-artifacts | python3 -I -c 'import json,sys; print(json.dumps(json.load(sys.stdin)+[sys.argv[1]]))' "$(indexed_zstd_encoder)"
}
codec_compress() (
  local tmp
  tmp=$(mktemp -d "$HB_CHECK_WORK/compress.XXXXXX")
  trap 'rm -rf -- "$tmp"' EXIT
  cp -- "$1" "$tmp/input"
  "$(indexed_zstd_encoder)" "$tmp/input" "$3" 3
  mv -- "$tmp/input.zst" "$2"
)
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then return 0; fi
hb_entry "$@"
case "${1:-}" in
  supports) codec_supports;;
  unavailable) codec_unavailable;;
  configuration) codec_configuration;;
  *) echo "use ./run.sh --check codecs/$INDEXED_READER.sh" >&2; exit 2;;
esac
