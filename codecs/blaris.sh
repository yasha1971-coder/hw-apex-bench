#!/usr/bin/env bash
set -euo pipefail
source "${HB_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}/harness/check_common.sh"

BLARIS_PIN=2ab47fe837fdf1793019a933227a837decae7ef4
codec_name() { echo 'blaris-4'; }
codec_version() { echo "$BLARIS_PIN"; }
codec_supports() { echo 'ratio encode decode region break_even'; }
codec_unavailable() {
  cat <<'JSON'
{"amplification":"no upstream decoded-byte counter","h_alpha":"checkpoints do not define independent decoded blocks","c_g":"fixed archive profile with one whole-input stream","batch":"no upstream multi-range API"}
JSON
}
codec_constraints() { echo '{"granularity":16384,"min_input_bytes":1,"min_input_reason":"the stock preset encodes a nonempty payload"}'; }
codec_configuration() {
  echo '{"level":4,"safe_mode":true,"encoder_threads":1,"decoder_threads":1,"granularity":16384,"checkpoint_spread_bytes":256,"archive_geometry":"one native stream with embedded checkpoints"}'
}
codec_inputs() {
  python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$HB_ROOT/codecs/native/blaris.c"
}
codec_build_artifacts() {
  python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$(codec_library)" "$HB_CHECK_WORK/deps/blaris/cli/blaris"
}
codec_build() (
  local src="$HB_CHECK_WORK/deps/blaris"
  hb_checkout https://github.com/lis05/blaris.git "$BLARIS_PIN" "$src"
  make -C "$src/cli" -j"$HB_JOBS" CC=gcc
  local flags=(
    -O3 -std=gnu11 -Wall -Wextra -Werror -fPIC -shared
    -I"$HB_ROOT/harness" -I"$src/include" -DBLARIS_LEVEL=4 -DBLARIS_SAFE_MODE=1
    "-DBLARIS_PIN=\"$BLARIS_PIN\""
  )
  gcc "${flags[@]}" "$HB_ROOT/codecs/native/blaris.c" "$src/src/blaris-decompress.c" -o "$(codec_library)"
)
codec_compress() { "$HB_CHECK_WORK/deps/blaris/cli/blaris" -4 "$1" "$2"; }
codec_decompress() { "$HB_CHECK_WORK/deps/blaris/cli/blaris" -d -4 "$1" "$2"; }
codec_encode_command() {
  local cli="$HB_CHECK_WORK/deps/blaris/cli/blaris"
  python3 -c 'import json,sys; b,i,o=sys.argv[1:]; print(json.dumps({"argv":[b,"-4",i,o],"produced":o}))' "$cli" "$1" "$2"
}

if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then return 0; fi
hb_entry "$@"
case "${1:-}" in
  supports) codec_supports ;;
  unavailable) codec_unavailable ;;
  *) exit 2 ;;
esac
