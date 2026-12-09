#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
    echo 'Usage: build.sh WORK_DIRECTORY PYTHON_3_12' >&2
    exit 2
fi
work=$(realpath "$1")
python=$(realpath "$2")
src=$work/numcodecs
revision=444a5429f430a99c7a866581969bcc7a748edd70
blosc2=d77f4b9167c72ac97bc3f4c0644bf46f77c8d71f
[[ $(git -C "$src" rev-parse HEAD) == "$revision" ]]
git -C "$src" diff --quiet HEAD
grep -Fx "revision = $blosc2" "$src/subprojects/c-blosc2.wrap"
git -C "$src" submodule update --init --depth=1 -- c-blosc

export PIP_DISABLE_PIP_VERSION_CHECK=1
export GIT_TERMINAL_PROMPT=0
mkdir -p "$work/logs"

build_backend() {
    local backend=$1
    local venv=$work/$backend
    "$python" -m venv "$venv"
    "$venv/bin/python" -m pip install \
        'numpy==2.3.5' 'meson==1.8.2' 'meson-python==0.18.0' 'ninja==1.11.1.4' \
        'Cython==3.1.4' 'setuptools-scm==8.2.0' 'setuptools==80.9.0' \
        'packaging==25.0' 'typing_extensions==4.15.0' 'pyproject-metadata==0.9.1' 'patchelf==0.17.2.4'
    PATH="$venv/bin:$PATH" "$venv/bin/python" -m pip install -v --no-build-isolation --no-deps \
        --config-settings="build-dir=$work/build-$backend" \
        --config-settings="setup-args=-Dblosc_backend=$backend" \
        --config-settings=compile-args=-j4 \
        "$src"
    "$venv/bin/python" -m pip freeze
    "$venv/bin/python" -c 'import numcodecs.blosc as b; print(b.LIBRARY, b.VERSION_STRING, b.__file__)'
}

export -f build_backend
export work python src
for backend in blosc1 blosc2; do
    start=$(date -u +%FT%TZ)
    printf '%s build %s started\n' "$start" "$backend"
    timeout 7200 bash -c 'set -euo pipefail; build_backend "$1"' _ "$backend" >"$work/logs/$backend-build.log" 2>&1
    tail -n 5 "$work/logs/$backend-build.log"
done
expected=$(git -C "$src" ls-tree HEAD -- c-blosc | awk '{print $3}')
[[ $(git -C "$src/c-blosc" rev-parse HEAD) == "$expected" ]]
[[ $(git -C "$src/subprojects/c-blosc2" rev-parse HEAD) == "$blosc2" ]]
printf 'numcodecs %s\nc-blosc %s\nc-blosc2 %s\n' "$revision" "$expected" "$blosc2" >"$work/logs/revisions.txt"
