#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build
clang -ObjC -fobjc-arc -Wall -Wextra -O2 -c packages/gpu/shim/blood_gpu_metal.m -o build/blood_gpu_metal.o
ar rcs build/libblood_gpu_metal.a build/blood_gpu_metal.o
xcrun -sdk macosx metal -c packages/gpu/shim/lbm_d3q19.metal -o build/lbm_d3q19.air
xcrun -sdk macosx metallib build/lbm_d3q19.air -o build/lbm_d3q19.metallib
echo "built build/libblood_gpu_metal.a and build/lbm_d3q19.metallib"
