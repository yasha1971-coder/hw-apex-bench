#!/usr/bin/env bash
set -euo pipefail
# SChunk Python correctness path; no native resident timing claim.
source "${HB_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}/harness/check_common.sh"
blosc2_lock() { printf '%s\n' "$HB_ROOT/codecs/requirements/blosc2-cp312-linux-x86_64.txt"; }
blosc2_python() {
  "$HB_CHECK_WORK/blosc2-venv/bin/python" -IB "$HB_ROOT/codecs/blosc2_adapter.py" "$@"
}
codec_name() { echo 'python-blosc2-schunk'; }
codec_version() { echo '4.17.0'; }
codec_configuration() {
  python3 -IB "$HB_ROOT/codecs/blosc2_adapter.py" configuration
}
codec_constraints() {
  python3 -IB "$HB_ROOT/codecs/blosc2_adapter.py" constraints
}
codec_supports() { echo ratio; }
codec_unavailable() {
  cat <<'JSON'
{"encode":"no timed encoder backend for this profile","decode":"no native resident HC ABI","region":"Python SChunk.get_slice correctness only; no native resident HC ABI","amplification":"no decoder-work counters","batch":"no native batch backend","h_alpha":"no native archive geometry hook","c_g":"fixed chunk and block sizes; no comparable variable-granularity baseline","break_even":"no matched native region/decode timing backend"}
JSON
}
codec_inputs() {
  python3 -c 'import json,sys;print(json.dumps(sys.argv[1:]))' "$HB_ROOT/codecs/blosc2_adapter.py" "$(blosc2_lock)"
}
codec_build_artifacts() { blosc2_python runtime_artifacts; }
codec_build() {
  python3 -IB "$HB_ROOT/codecs/blosc2_adapter.py" platform_check
  python3 -I -m venv "$HB_CHECK_WORK/blosc2-venv"
  "$HB_CHECK_WORK/blosc2-venv/bin/python" -I -m pip --isolated --disable-pip-version-check --no-cache-dir install \
    --index-url https://pypi.org/simple --require-hashes --only-binary=:all: --force-reinstall -r "$(blosc2_lock)"
  "$HB_CHECK_WORK/blosc2-venv/bin/python" -I -m pip --isolated --disable-pip-version-check check
  blosc2_python runtime_version >/dev/null
}
codec_compress() { blosc2_python compress "$@"; }
codec_decompress() { blosc2_python restore "$@"; }
codec_check_region_phases() { blosc2_python region-phases "$@"; }
codec_region() { blosc2_python region "$@"; }

if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then return 0; fi
hb_entry "$@"
case "${1:-}" in
  supports) codec_supports;;
  unavailable) codec_unavailable;;
  *) exit 2;;
esac
