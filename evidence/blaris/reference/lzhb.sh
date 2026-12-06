#!/usr/bin/env bash
set -euo pipefail
source "${HB_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}/harness/check_common.sh"

LZHB_PIN=09473e216ad8dc32f970e73c0e81caa4d6fe65bc
codec_name() { echo 'lzhb3-lzp-h8'; }
codec_version() { echo "$LZHB_PIN"; }
codec_supports() { echo 'ratio encode decode region break_even'; }
codec_unavailable() {
  cat <<'JSON'
{"amplification":"the upstream packed lookup has no decoded-byte counter","h_alpha":"the stream has phrases and no independent block geometry","c_g":"the upstream encoder has no frame granularity setting","batch":"no resident range batch API"}
JSON
}
codec_constraints() { echo '{"granularity":16384,"min_input_bytes":1,"min_input_reason":"the upstream position format requires at least one phrase"}'; }
codec_configuration() { echo '{"variant":"LZHB3","format":"lzp","encoder":"suffix array","height_bound":8,"encoder_threads":1,"decoder_threads":1,"granularity":16384,"region_context":"upstream PhrasePos lookup with a resident unpacked phrase index","archive_geometry":"one whole-input stream; granularity is only a harness fixture parameter"}'; }
codec_inputs() { python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$HB_ROOT/codecs/native/lzhb.cpp"; }
codec_build_artifacts() {
  python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$(codec_library)" \
    "$HB_CHECK_WORK/lzhb-build/lzhb3" "$HB_CHECK_WORK/lzhb-build/lzhb_decomp"
}
codec_build() (
  local src="$HB_CHECK_WORK/deps/lzhb" build="$HB_CHECK_WORK/lzhb-build"
  hb_checkout https://github.com/dscalgo/lzhb.git "$LZHB_PIN" "$src"
  cmake -S "$src" -B "$build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON
  cmake --build "$build" --target lzhb3 lzhb_decomp --parallel "$HB_JOBS"
  g++ -O3 -std=c++20 -Wall -Wextra -Werror -fPIC -shared -I"$HB_ROOT/harness" -I"$src" \
    -DLZHB_VERSION=\""$LZHB_PIN"\" "$HB_ROOT/codecs/native/lzhb.cpp" "$build/libliblzhb.a" -o "$(codec_library)"
)
codec_compress() (
  local tmp
  tmp=$(mktemp -d "$HB_CHECK_WORK/lzhb-encode.XXXXXX")
  trap 'rm -rf -- "$tmp"' EXIT
  "$HB_CHECK_WORK/lzhb-build/lzhb3" -f "$1" -o "$tmp/archive" -s -b 8
  mv -- "$tmp/archive.lzp" "$2"
)
codec_decompress() (
  local tmp
  tmp=$(mktemp -d "$HB_CHECK_WORK/lzhb-decode.XXXXXX")
  trap 'rm -rf -- "$tmp"' EXIT
  ln -s -- "$(realpath -- "$1")" "$tmp/archive.lzp"
  "$HB_CHECK_WORK/lzhb-build/lzhb_decomp" -f "$tmp/archive.lzp" -o "$2"
)
codec_encode_command() {
  python3 -c 'import json,sys; b,i,o=sys.argv[1:]; print(json.dumps({"argv":[b,"-f",i,"-o",o,"-s","-b","8"],"produced":o+".lzp"}))' \
    "$HB_CHECK_WORK/lzhb-build/lzhb3" "$1" "$2"
}

if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then return 0; fi
hb_entry "$@"
case "${1:-}" in
  supports) codec_supports ;;
  unavailable) codec_unavailable ;;
  *) exit 2 ;;
esac
