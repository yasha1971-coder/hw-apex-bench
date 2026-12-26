# Shared adapter wiring; sourced with INDEXED_READER already set.
source "${HB_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)}/harness/check_common.sh"
indexed_python() {
  "$HB_CHECK_WORK/venv/bin/python" -IB "$HB_ROOT/codecs/python/indexed_readers.py" "$INDEXED_READER" "$@"
}
indexed_build() {
  python3 -I -m venv --clear "$HB_CHECK_WORK/venv"
  "$HB_CHECK_WORK/venv/bin/python" -I -m pip --isolated install --disable-pip-version-check --no-cache-dir \
    --index-url https://pypi.org/simple --require-hashes --only-binary=:all: --no-deps \
    -r "$HB_ROOT/codecs/python/$INDEXED_READER-requirements.txt"
  indexed_python build-artifacts >/dev/null
}
codec_inputs() {
  python3 -I -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
    "$HB_ROOT/codecs/python/indexed_readers.py" "$HB_ROOT/harness/region_phases.py" \
    "$HB_ROOT/codecs/python/indexed_reader_common.sh" "$HB_ROOT/codecs/python/$INDEXED_READER-requirements.txt"
}
codec_build_artifacts() { indexed_python build-artifacts; }
codec_supports() { echo ratio; }
codec_unavailable() {
  echo '{"encode":"untimed qualification only","decode":"untimed qualification only","region":"untimed Python qualification only","batch":"no qualified batch path","amplification":"no qualified counters","h_alpha":"no qualified measured curve","c_g":"no qualified matched baseline","break_even":"no qualified performance data"}'
}
codec_decompress() { indexed_python restore "$@"; }
codec_region() { indexed_python region "$@"; }
codec_check_region_phases() { indexed_python region-phases "$@"; }
