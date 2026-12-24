#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

variant=$1
revision=$2
jobs=$3
[[ "$variant" == baseline || "$variant" == optimized ]]
GB="$PWD/GraphBLAS"
BUILD="$PWD/build/graphblas"
# This directory is owned by the benchmark, not by an existing GraphBLAS installation.
rm -rf -- "$BUILD"
git -C "$GB" switch --detach "$revision"
cmake -S "$GB" -B "$BUILD" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DGRAPHBLAS_USE_JIT=ON \
    -DBUILD_SHARED_LIBS=ON \
    -DBUILD_STATIC_LIBS=OFF
cmake --build "$BUILD" --parallel "$jobs"

gcc -std=c11 -O3 -Wall -Wextra \
    -I"$GB/Include" "src/$variant.c" src/common.c \
    -L"$BUILD" -lgraphblas -lm -Wl,-rpath,'$ORIGIN' \
    -o "$BUILD/bench"
