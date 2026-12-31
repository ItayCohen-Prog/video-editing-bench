#!/bin/sh
# Usage: uv run --frozen sh scripts/benchmark.sh runs/experiment
set -eu
root=${1:?choose a fresh experiment directory}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
veb build "$root/clean"
veb rescue "$root/clean" "$root/rescue"
for track in clean rescue; do
  out="$root/runs/$track"
  for editor in assembly greedy matching signal oracle; do
    veb run "$root/$track" "$out/$editor" --editor "$editor"
  done
  veb board "$out/assembly/run.json" "$out/greedy/run.json" "$out/matching/run.json" "$out/signal/run.json"
done
