#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p deps out
pin() {
  local name="$1" url="$2" sha="$3"
  if [ ! -d "deps/$name/.git" ]; then
    git init -q "deps/$name"
    git -C "deps/$name" fetch --depth=1 "$url" "$sha"
    git -C "deps/$name" checkout -q --detach FETCH_HEAD
  fi
  test "$(git -C "deps/$name" rev-parse HEAD)" = "$sha"
}
pin hermes https://github.com/facebook/hermes.git 563b73fc868409b3b59ca77278b9fad963e507aa
pin quickjs https://github.com/quickjs-ng/quickjs.git d7215b0ad3fc2c562e8317fd9bca058fd4863804
pin workloads https://github.com/longbridge/quickjs-jit.git 9f2a4c5026e27764e2020461f4012c3792ad2f4f
cat deps/workloads/benchmarks/scripts/numeric.js > out/numeric.js
cat >> out/numeric.js <<'JS'
let total = 0;
for (let i = 0; i < 32; ++i) total += workload(2000, 0);
total;
JS
shasum -a 256 out/numeric.js
