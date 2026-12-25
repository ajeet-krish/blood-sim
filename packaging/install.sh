#!/bin/sh
set -eu

PREFIX="${PREFIX:-$HOME/.local}"
BIN_DIR="$PREFIX/bin"
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

mkdir -p "$BIN_DIR"

for bin in crucible bloodcfd anvil blood-sim blood_gpu_lbm_metal; do
    if [ -f "$ROOT_DIR/build/$bin" ]; then
        cp "$ROOT_DIR/build/$bin" "$BIN_DIR/$bin"
        chmod 755 "$BIN_DIR/$bin"
        echo "installed $BIN_DIR/$bin"
    fi
done

if [ -f "$ROOT_DIR/build/lbm_d3q19.metallib" ]; then
    mkdir -p "$PREFIX/share/blood-sim"
    cp "$ROOT_DIR/build/lbm_d3q19.metallib" "$PREFIX/share/blood-sim/lbm_d3q19.metallib"
    echo "installed $PREFIX/share/blood-sim/lbm_d3q19.metallib"
fi

echo "Done. Ensure $BIN_DIR is in your PATH."
