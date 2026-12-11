#!/usr/bin/env bash
# Run from an existing NSR Git checkout on the VPS.
set -euo pipefail
umask 077
repo="$(git rev-parse --show-toplevel)"
base="${NSR_STAGE_BASE:-$HOME/nsr-staged}"
runs="${NSR_RUN_BASE:-$HOME/nsr-sessions}"
py="${NSR_PYTHON:-python3}"
workers="${NSR_WORKERS:-2}"
profile="${NSR_PROFILE:-full}"
first_seed="${NSR_FIRST_SEED:-11}"
[[ "$first_seed" =~ ^(0|[1-9][0-9]{0,2})$ ]] && (( first_seed <= 997 )) || { echo "NSR_FIRST_SEED must be 0..997" >&2; exit 2; }
extra=(--first-seed "$first_seed")
if [[ -n "${NSR_REPEAT_REASON:-}" ]]; then extra+=(--repeat-reason "$NSR_REPEAT_REASON"); fi
case "$workers" in 1|2) ;; *) echo "NSR_WORKERS must be 1 or 2" >&2; exit 2;; esac
case "$profile" in smoke|full) ;; *) echo "NSR_PROFILE must be smoke or full" >&2; exit 2;; esac
command -v "$py" >/dev/null
command -v swipl >/dev/null
command -v nice >/dev/null
command -v nohup >/dev/null
py="$(command -v "$py")"
[[ "$py" = /* ]] || py="$(realpath "$py")"
mkdir -p "$base" "$runs"
base="$(cd "$base" && pwd -P)"
runs="$(cd "$runs" && pwd -P)"
if [[ $(id -u) -eq 0 ]]; then echo "Warning: running as root; a non-root research account is preferable." >&2; fi
# Fetch only; do not switch/clean/pull the current checkout or restart services.
git -C "$repo" fetch origin main
rev="$(git -C "$repo" rev-parse 'FETCH_HEAD^{commit}')"
# If supplied, enforce a reviewed immutable release rather than moving main.
if [[ -n "${NSR_EXPECTED_REVISION:-}" && "$rev" != "$NSR_EXPECTED_REVISION" ]]; then
  echo "Fetched main differs from the expected revision; nothing staged." >&2; exit 2
fi
git -C "$repo" cat-file -e "$rev:research/vps_parallel.py"
stamp="$(date -u +%Y%m%dT%H%M%SZ)-$$"
checkout="$base/${rev:0:12}-$stamp"
session="$runs/$stamp"
log="$runs/$stamp-supervisor.log"
git -C "$repo" worktree add --detach "$checkout" "$rev"
cd "$checkout"
"$py" -B -m unittest research.test_vps_parallel -v
echo "Staged revision: $rev"
echo "Checkout: $checkout"
echo "Session: $session"
echo "Log: $log"
echo "Existing services and checkouts were not modified."
nohup nice -n 10 "$py" -B -m research.vps_parallel run "$session" --workers "$workers" --profile "$profile" --hours 8 "${extra[@]}" >"$log" 2>&1 < /dev/null &
echo "Supervisor PID: $!"
printf 'Status: cd %q && %q -m research.vps_parallel status %q\n' "$checkout" "$py" "$session"
printf 'Stop:   cd %q && %q -m research.vps_parallel stop %q\n' "$checkout" "$py" "$session"
printf 'Log:    tail -n 40 %q\n' "$log"
