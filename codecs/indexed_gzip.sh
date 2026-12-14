#!/usr/bin/env bash
set -euo pipefail
source "${HB_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}/harness/check_common.sh"

codec_name() { echo 'indexed-gzip-4m'; }
codec_version() { echo '1.10.3'; }
codec_configuration() {
  echo '{"qualification_region_phases":true,"reader_backend":"python-correctness","input_domain":"bytes","coordinate_domain":"byte","compression_backend":"python-gzip/zlib","gzip_members":1,"level":6,"encoder_threads":1,"decoder_threads":1,"granularity":16384,"granularity_note":"correctness fixture geometry, not gzip block size","index_spacing":4194304,"qualification_fixture_bytes":8519680,"qualification_extra_index_check":true,"index_format":"indexed_gzip native .gzidx","auto_build":false}'
}
codec_supports() { echo 'ratio'; }
codec_unavailable() {
  cat <<'JSON'
{"encode":"no qualified timed encoder","decode":"no native resident ABI; full restore qualified in Python","region":"no native resident ABI; exact regions qualified in Python","batch":"no native batch API","amplification":"no qualified decoder counters","h_alpha":"no native archive geometry","c_g":"no matched whole-file baseline varying only granularity","break_even":"no native measured throughput and region path"}
JSON
}
codec_inputs() {
  python3 -I -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
    "$HB_ROOT/codecs/python/indexed_gzip_adapter.py" "$HB_ROOT/codecs/python/indexed_gzip-requirements.txt"
}
indexed_gzip_python() {
  "$HB_CHECK_WORK/indexed-gzip-venv/bin/python" -IB "$HB_ROOT/codecs/python/indexed_gzip_adapter.py" "$@"
}
codec_build() {
  local venv="$HB_CHECK_WORK/indexed-gzip-venv"
  python3 -I -m venv --clear "$venv"
  "$venv/bin/python" -I -m pip --isolated install --disable-pip-version-check --no-cache-dir \
    --index-url https://pypi.org/simple --require-hashes --only-binary=:all: --no-deps \
    -r "$HB_ROOT/codecs/python/indexed_gzip-requirements.txt"
  indexed_gzip_python build-artifacts >/dev/null
}
codec_build_artifacts() { indexed_gzip_python build-artifacts; }
codec_sidecar() { printf '%s.gzidx\n' "$1"; }
codec_artifacts() { python3 -I -c 'import json,sys; print(json.dumps([sys.argv[1], sys.argv[1]+".gzidx"]))' "$1"; }
codec_compress() {
  [[ "$3" == 16384 ]] || { echo 'indexed_gzip: expected correctness granularity 16384 (index spacing fixed separately)' >&2; return 2; }
  indexed_gzip_python compress "$1" "$2"
}
codec_decompress() { indexed_gzip_python restore "$1" "$2"; }
codec_region() { indexed_gzip_python region "$@"; }
codec_check_region_phases() { indexed_gzip_python region-phases "$@"; }
codec_check_regions_extra() { indexed_gzip_python check-regions "$@"; }

if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then return 0; fi
hb_entry "$@"
case "${1:-}" in
  supports) codec_supports;;
  unavailable) codec_unavailable;;
  configuration) codec_configuration;;
  compress) codec_compress "${2:?}" "${3:?}" "${4:-16384}";;
  restore|region) command=$1; shift; indexed_gzip_python "$command" "$@";;
  *) echo 'indexed_gzip.sh: use ./run.sh --check codecs/indexed_gzip.sh' >&2; exit 2;;
esac
