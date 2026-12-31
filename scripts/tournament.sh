#!/bin/sh
# Uses a signed-in Claude Code subscription. This is separate from the offline sweep.
set -eu
root=${1:?pass the experiment root created by scripts/benchmark.sh}
for track in clean rescue; do
  out="$root/runs/$track"
  for model in haiku sonnet; do
    veb run "$root/$track" "$out/$model" --driver "examples/$model.json"
    veb replay "$root/$track" "$out/$model"
  done
  veb board "$out/haiku/run.json" "$out/sonnet/run.json" "$out/signal/run.json"
done
