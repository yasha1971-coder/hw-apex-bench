#!/usr/bin/env bash
set -euo pipefail
# Run inside an isolated working directory, outside any timing interval.
root=$(pwd -P)
mkdir -p "$root/rust-download" "$root/rust-toolchain"
cd "$root/rust-download"
base=https://static.rust-lang.org/dist/2026-11-27
target=x86_64-unknown-linux-gnu
version=1.100.1
cat > SHA256SUMS <<'EOF'
f0a81f7ea2e3238e85fadb3b9f5bc03111ed368697a04dd350567f6ed836d638  cargo-1.100.1-x86_64-unknown-linux-gnu.tar.xz
e8e8f0a79da23a7526aea34f2da59e96ea8f51e4ef5e5a3831f71f41e63a495e  rustc-1.100.1-x86_64-unknown-linux-gnu.tar.xz
27c6ff8ce7d6a968dc98c74e0c214a92a1e7b61d7c2b027189040bc649a4bdc1  rust-std-1.100.1-x86_64-unknown-linux-gnu.tar.xz
EOF
for component in cargo rustc rust-std; do
    name="$component-$version-$target.tar.xz"
    if [[ ! -f $name ]]; then
        curl --fail --silent --show-error --location --retry 2 "$base/$name" -o "$name.part"
        mv "$name.part" "$name"
    fi
done
sha256sum -c SHA256SUMS
for component in rustc rust-std cargo; do
    name="$component-$version-$target"
    tar -xf "$name.tar.xz"
    bash "$name/install.sh" --prefix="$root/rust-toolchain" --disable-ldconfig
done
"$root/rust-toolchain/bin/rustc" -Vv
"$root/rust-toolchain/bin/cargo" -Vv
