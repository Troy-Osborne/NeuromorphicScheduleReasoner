#!/usr/bin/env bash
# Explicit finite run. No service changes, package installation or secrets.
set -euo pipefail
umask 077
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
for tool in git python3 timeout nice; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
LUA="$(command -v lua5.4 || command -v lua || true)"
if [[ -z "$LUA" ]]; then
  echo "Lua is missing. On Debian run: apt-get install -y lua5.4" >&2
  exit 1
fi
if [[ -n "$(git status --porcelain --untracked-files=all)" ]]; then
  echo "Use a clean dedicated NSR checkout." >&2
  exit 1
fi
BASE="${EMBODIMENT_HOME:-$HOME/embodiment-lab}"
mkdir -p "$BASE"
RUN="$(mktemp -d "$BASE/run-XXXXXXXX")"
echo "Run directory: $RUN"
peer() {
  local name="$1" sha="$2" cache="$3" dest="$4"
  git init -q "$dest"
  if [[ -d "$cache/.git" ]] && git -C "$cache" cat-file -e "$sha^{commit}" 2>/dev/null; then
    git -C "$dest" fetch -q --depth 1 "$cache" "$sha"
  else
    git -C "$dest" fetch --depth 1 "https://github.com/Troy-Osborne/$name.git" "$sha"
  fi
  git -C "$dest" checkout -q --detach FETCH_HEAD
  [[ "$(git -C "$dest" rev-parse HEAD)" == "$sha" ]]
}
peer Luanti_IDE_Composites e1f0118c1f292b0784563ffa8b2f56cfe083ba7a "$HOME/luanti-src" "$RUN/luanti"
peer VTuber-Animation-Engine 5ecbd107e2c16a823bfe8c1380ffa74ea811ca06 "$HOME/prismpulse-src" "$RUN/prism"
python3 -B -m unittest research.test_embodiment_bench -v
# Resource ceiling applies only to this shell's finite bench and descendants.
(
  ulimit -v 262144
  timeout --kill-after=5s 200s nice -n 10 python3 -B -m research.embodiment_bench \
    --luanti "$RUN/luanti" --prism "$RUN/prism" --lua "$LUA" --out "$RUN/evidence"
)
echo "Evidence: $RUN/evidence/report.json"
echo "Existing services were not changed."
