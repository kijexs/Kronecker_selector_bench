#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

DATA_DIR=${DATA_DIR:-kron_mat}
if [[ -z ${RUN_DIR:-} ]]; then
    i=1; while [[ -e results/run_$i ]]; do i=$((i+1)); done
    RUN_DIR=results/run_$i
fi
GRAPHS=${GRAPHS:-graphs.txt}
WARMUPS=${WARMUPS:-2}
RUNS=${RUNS:-40}
THREADS=${THREADS:-0}
JOBS=${JOBS:-4}
JIT_MODES=${JIT_MODES:-on off}
PYTHON=${PYTHON:-python3}
BASELINE_REV=1fd54756ca57cae44e8cf91137ba5107824e8e7b
# The optimized revision is the submodule gitlink recorded in this repository.
OPTIMIZED_REV=$(git ls-files --stage GraphBLAS | awk '$1 == "160000" {print $2}')

for value in "$WARMUPS" "$RUNS" "$THREADS" "$JOBS"; do
    [[ "$value" =~ ^[0-9]+$ ]] || { echo "Expected nonnegative integers" >&2; exit 1; }
done
[[ $RUNS -gt 0 && $JOBS -gt 0 ]] || exit 1
case "$JIT_MODES" in
    on|off|"on off"|"off on") ;;
    *) echo "JIT_MODES must be 'on', 'off' or 'on off'" >&2; exit 1 ;;
esac
if [[ "$JIT_MODES" == *on* && $WARMUPS -eq 0 ]]; then
    echo "JIT-on measurements require at least one warmup" >&2; exit 1
fi

mkdir -p build
exec 9>build/benchmark.lock
flock -n 9 || { echo "Another benchmark is running in this checkout" >&2; exit 1; }
mkdir -p "$(dirname "$RUN_DIR")"
mkdir "$RUN_DIR"  # never overwrite an old run
RUN_DIR=$(realpath "$RUN_DIR")
"$PYTHON" scripts/run_cases.py prepare --data "$DATA_DIR" --graphs "$GRAPHS" --run-dir "$RUN_DIR"

if [[ ! -e GraphBLAS/.git ]]; then
    git submodule update --init GraphBLAS
fi
GB="$PWD/GraphBLAS"
[[ -z $(git -C "$GB" status --porcelain --untracked-files=no) ]] || {
    echPDFo "GraphBLAS contains tracked local changes; commit or stash them first" >&2; exit 1;
}
INITIAL_REV=$(git -C "$GB" rev-parse HEAD)
INITIAL_BRANCH=$(git -C "$GB" symbolic-ref --quiet --short HEAD || true)
restore_graphblas() {
    if [[ -n "$INITIAL_BRANCH" ]]; then
        git -C "$GB" switch "$INITIAL_BRANCH"
    else
        git -C "$GB" switch --detach "$INITIAL_REV"
    fi
}
trap restore_graphblas EXIT
for rev in "$BASELINE_REV" "$OPTIMIZED_REV"; do
    if ! git -C "$GB" cat-file -e "$rev^{commit}" 2>/dev/null; then
        git -C "$GB" fetch origin "$rev"
    fi
done

cat > "$RUN_DIR/experiment.txt" <<META
baseline_revision=$BASELINE_REV
optimized_revision=$OPTIMIZED_REV
benchmark_revision=$(git rev-parse HEAD)
warmups=$WARMUPS
runs=$RUNS
threads=$THREADS
jit_modes=$JIT_MODES
architecture=$(uname -m)
META
failed=0
for variant in baseline optimized; do
    if [[ "$variant" == baseline ]]; then revision=$BASELINE_REV; else revision=$OPTIMIZED_REV; fi
    export GRAPHBLAS_CACHE_PATH="$PWD/build/jit-cache/$variant"
    # Only the benchmark's private cache is cleared, never ~/.SuiteSparse.
    rm -rf -- "$GRAPHBLAS_CACHE_PATH"
    mkdir -p "$GRAPHBLAS_CACHE_PATH"
    echo "=== Building $variant ($revision) ==="
    if ! bash scripts/build.sh "$variant" "$revision" "$JOBS"; then
        echo "Build failed" >&2
        failed=1
        continue
    fi
    LD_LIBRARY_PATH="$PWD/build/graphblas${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
        "$PYTHON" scripts/run_cases.py run --run-dir "$RUN_DIR" --variant "$variant" \
        --binary build/graphblas/bench --warmups "$WARMUPS" --runs "$RUNS" \
        --threads "$THREADS" --jit-modes "$JIT_MODES" || failed=1
done
rm -f "$RUN_DIR/cases.csv"
printf 'Results: %s\n' "$RUN_DIR"
exit "$failed"
