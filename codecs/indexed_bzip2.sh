#!/usr/bin/env bash
set -euo pipefail
INDEXED_READER=indexed_bzip2
source "$(dirname -- "${BASH_SOURCE[0]}")/python/indexed_reader_common.sh"
codec_name() { echo indexed-bzip2; }
codec_version() { echo 2.0.1; }
codec_configuration() {
  echo '{"qualification_region_phases":true,"reader_backend":"python-correctness","input_domain":"bytes","coordinate_domain":"byte","compression_backend":"stdlib-bz2","bzip2_level":1,"granularity":16384,"granularity_note":"qualification geometry only; bzip2 block size is codec-native","decoder_threads":1,"index_format":"indexed_bzip2 native .bz2idx","qualification_fixture_bytes":524288}'
}
codec_build() { indexed_build; }
codec_compress() {
  [[ "$3" == 16384 ]] || return 2
  indexed_python compress "$1" "$2"
}
codec_sidecar() { printf '%s.bz2idx\n' "$1"; }
codec_artifacts() { python3 -I -c 'import json,sys; print(json.dumps([sys.argv[1],sys.argv[1]+".bz2idx"]))' "$1"; }
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then return 0; fi
hb_entry "$@"
case "${1:-}" in
  supports) codec_supports;;
  unavailable) codec_unavailable;;
  configuration) codec_configuration;;
  *) echo "use ./run.sh --check codecs/$INDEXED_READER.sh" >&2; exit 2;;
esac
