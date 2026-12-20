#!/usr/bin/env bash
set -euo pipefail
# Portable toolchain and Cargo cache are scoped to this workdir.
root=$(pwd -P)
export PATH="$root/rust-toolchain/bin:$PATH"
export CARGO_HOME="$root/cargo-home"
export RUSTFLAGS='-C target-cpu=generic'
export CARGO_BUILD_JOBS=2
rustc -Vv
cargo -Vv
cc --version | head -1
if [[ ! -f Cargo.lock ]]; then cargo generate-lockfile; fi
cargo build --locked --release
sha256sum Cargo.lock target/release/arrow-zstd-pages
cargo tree --locked -i zstd
cargo tree --locked -i zstd-sys
cargo tree --locked -i ruzstd
