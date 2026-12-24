#!/usr/bin/env bash
# E1 core grid, one replicate per call (protocol v1 section 5; plan and deviations: ../roadmap-updates.md section 15).
#   run_core.sh --night N       replicate N on the gaming PC (WSL, queue GPU task; the runner holds the GPU lease)
#   run_core.sh --night N --only KEY [--only KEY]   named cells again, N a night number not used before: no engine,
#                               the reference cell, the cells' model with them and its idle cell, no engine (~26 min)
#   run_core.sh --calibrate     fit test of every model and the saturation of the two open-loop models, ~20 min
#   run_core.sh --fake [--night N] [--root DIR]   dry run on any machine: simulated GPU, server and meters
# Safe to stop and start again: finished cells are lines in C:\e1\core\night<N>\cells.jsonl and are skipped.
# Exit: 0 complete, 75 cells left or the card is busy (run again), 5 wire current (needs a person), 6 meters,
# 7 thermal, 8 disk, 3 something missing on the PC, 2 a wrong call (unknown argument or cell key, --only in a
# replicate's folder or the reverse: REFUSED in the log, nothing measured).
# core.py holds the logic and the safety stop; this wrapper finds the pythons, refuses a busy card, keeps a second,
# independent watchdog (the engine dies if core.py dies or a TRIP file appears), resets the SM clocks and pushes the
# summaries. Raw PMD2X frames stay on the PC (C:\e1\core), too large for git.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
MODE=night; NIGHT=1; FAKE=; ROOT=; ONLY=()
while [ $# -gt 0 ]; do case "$1" in
  --night) NIGHT=$2; shift 2;; --calibrate) MODE=calib; shift;; --fake) FAKE=1; shift;; --root) ROOT=$2; shift 2;;
  --only) [ $# -ge 2 ] || { echo "--only needs a cell key"; exit 2; }; ONLY+=(--only "$2"); shift 2;;
  *) echo "unknown argument $1"; exit 2;; esac; done
[ "$MODE" = calib ] && [ ${#ONLY[@]} -gt 0 ] && { echo "--only does not go with --calibrate"; exit 2; }
ARGS=(--night "$NIGHT" ${ONLY[@]+"${ONLY[@]}"}); [ "$MODE" = calib ] && ARGS=(--calibrate)   # the + form: bash 3.2 with set -u
NAME=night$NIGHT; [ "$MODE" = calib ] && NAME=calib
log(){ echo "[$(date +%H:%M:%S)] $*"; }

if [ -n "$FAKE" ]; then
  ROOT=${ROOT:-$(mktemp -d)}; log "dry run in $ROOT"
  python3 "$HERE/core.py" run --fake --root "$ROOT" --port "${E1_FAKE_PORT:-8733}" "${ARGS[@]}"; exit $?
fi

ROOT=${ROOT:-/mnt/c/e1/core}; mkdir -p "$ROOT/$NAME" || { log "cannot make $ROOT"; exit 3; }
SMI=nvidia-smi.exe; command -v $SMI >/dev/null || SMI=/mnt/c/Windows/System32/nvidia-smi.exe
export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface} HF_HUB_OFFLINE=1 HF_TOKEN= HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1
export VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1 TOKENIZERS_PARALLELISM=false PYTHONIOENCODING=utf-8 WSLENV=${WSLENV:+$WSLENV:}PYTHONIOENCODING
PY=; for c in ~/e1-vllm/bin/python ~/e1-vllm/venv/bin/python ~/adapterscan-vllm/venv/bin/python; do
  if [ -x "$c" ] && "$c" -c 'import vllm, pynvml' 2>/dev/null; then PY=$c; break; fi; done
[ -n "$PY" ] || { log "no python with vLLM and pynvml on this PC"; exit 3; }
WINPY=; for c in /mnt/c/e1/venv/Scripts/python.exe /mnt/c/e1/.venv/Scripts/python.exe; do
  if [ -x "$c" ] && "$c" -c "import serial" >/dev/null 2>&1; then WINPY=$c; break; fi; done
[ -n "$WINPY" ] || { log "no Windows python with pyserial under C:\\e1 (PMD2X is on COM3, not visible in WSL)"; exit 3; }
# One copy per replicate: a second start of the same task (a runner that lost sight of the first, 2026-12-22) waits
# for the first to end instead of measuring next to it, then goes on from its finished cells.
exec 9>"$ROOT/$NAME/.copy.lock"
until flock -n 9 && ! pgrep -f "core.py run .*${ARGS[*]}" >/dev/null; do
  log "another copy of $NAME is running: waiting for it to end"; sleep 30; done
used=$($SMI --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' \r')
[ "${used:-99999}" -lt 3000 ] || { log "the card has ${used:-?} MiB in use by something else: not touching it"; exit 75; }
log "GPU free ($used MiB); vLLM python $PY; Windows python $WINPY; $($SMI --query-gpu=name,driver_version,power.limit,power.default_limit,clocks.max.sm --format=csv,noheader | tr -d '\r')"

CORE=; DOG=; export GIT_TERMINAL_PROMPT=0
push_results(){
  local R=$HOME/e1core-repo D=work/papers/e1-energy/core/results/$NAME URL O=$ROOT/$NAME
  [ -f "$O/cells.jsonl" ] || [ -f "$O/run.log" ] || return 0
  URL=$(git -C "$HERE" remote get-url origin 2>/dev/null) || return 0
  [ -d "$R/.git" ] || timeout 300 git clone -q --depth 20 "$URL" "$R" || return 0
  timeout 120 git -C "$R" fetch -q origin main && git -C "$R" checkout -q -B main origin/main || return 0
  mkdir -p "$R/$D"
  for f in cells.jsonl plan.json meters.log TRIP; do [ -f "$O/$f" ] && cp "$O/$f" "$R/$D/"; done
  for f in calib.json dropped.json TRIP_WIRE; do [ -f "$ROOT/$f" ] && cp "$ROOT/$f" "$R/$D/../"; done
  [ -f "$O/run.log" ] && tail -2000 "$O/run.log" > "$R/$D/run.log.txt"
  [ -f "$O/nvml_1hz.csv" ] && gzip -c "$O/nvml_1hz.csv" > "$R/$D/nvml_1hz.csv.gz"
  for f in "$O"/shelly_*.csv; do [ -f "$f" ] && gzip -c "$f" > "$R/$D/$(basename "$f").gz"; done
  for f in "$O"/vllm_*.log; do [ -f "$f" ] && tr '\r' '\n' < "$f" | grep -v 'it/s\]\|^$' | tail -150 > "$R/$D/$(basename "$f").txt"; done
  git -C "$R" add "$D" "$D/.." && git -C "$R" -c user.name="Ultron runner" -c user.email="noreply@anthropic.com" \
    commit -qm "e1 core: $NAME summaries ($1)" || return 0
  for i in 1 2 3; do timeout 120 git -C "$R" pull -q --rebase origin main && timeout 120 git -C "$R" push -q origin HEAD:main && break; sleep 10; done
}
finish(){
  rc=$?; trap '' INT TERM
  [ -n "$DOG" ] && kill "$DOG" 2>/dev/null
  if [ -n "$CORE" ] && kill -0 "$CORE" 2>/dev/null; then kill -TERM "$CORE" 2>/dev/null; for i in $(seq 1 40); do kill -0 "$CORE" 2>/dev/null || break; sleep 1; done; kill -9 "$CORE" 2>/dev/null; fi
  pkill -9 -f 'VLLM::|vllm serve|vllm.entrypoints' 2>/dev/null
  touch "$ROOT/$NAME/STOP"
  $SMI -rgc >/dev/null 2>&1; log "clocks and limit now: $($SMI --query-gpu=clocks.sm,clocks.max.sm,power.limit,power.default_limit --format=csv,noheader | tr -d '\r')"
  n=$(grep -vc '"failed"' "$ROOT/$NAME/cells.jsonl" 2>/dev/null) || n=${n:-0}
  push_results "rc=$rc, $n cells"
  log "finished rc=$rc"
}
trap finish EXIT; trap 'exit 75' INT TERM    # stopped from outside = cells left, the same command goes on

# Pause for the owner's games (owner 2026-12-22: «я вечером поиграю, я тебе скажу заранее").
#   C:\e1\core\pause.bat creates PAUSE; resume.bat deletes it. While PAUSE exists, or while a GPU process that was
#   not on the card at the start appears (a game started without warning), the driver stops core.py and the engine
#   (the unfinished cell is not written, so it is shot again), frees the card and waits. It goes on from the last
#   finished cell when PAUSE is gone, or when PAUSE is older than 30 min and no foreign process was seen for 10 min.
#   Every pause is logged with its reason in pauses.log; cells that ended within 10 s of a detected foreign process
#   are listed there for the analysis to drop and re-shoot.
P=$ROOT/PAUSE; PL=$ROOT/$NAME/pauses.log
printf '@echo off\r\necho pause > C:\\e1\\core\\PAUSE\r\necho E1: pause asked, the card is free in about a minute\r\npause\r\n' > "$ROOT/pause.bat"
printf '@echo off\r\ndel C:\\e1\\core\\PAUSE 2>nul\r\necho E1: measurements go on\r\npause\r\n' > "$ROOT/resume.bat"
gpu_apps(){ $SMI 2>/dev/null | tr -d '\r' | grep -oiE '[^\\ ]+\.exe' | tr 'A-Z' 'a-z' | sort -u; }
BASE=$(gpu_apps)
foreign(){ comm -13 <(echo "$BASE") <(gpu_apps) | grep -viE '^(python|python3|nvidia|nvcontainer|dwm|explorer|searchhost|textinputhost|shellexperiencehost|startmenuexperiencehost|widgets|msedgewebview2|chrome|msedge|claude|code|windowsterminal|wsl|wslhost|vmmem.*)\.exe$' | head -3 | tr '\n' ' '; }
why_pause(){ [ -f "$P" ] && { echo "PAUSE file"; return; }; f=$(foreign); [ -n "$f" ] && echo "foreign GPU process: $f"; }
while :; do
  w=$(why_pause); if [ -n "$w" ]; then
    log "paused before start: $w"; echo "$(date -Is) pause $w (before start)" >> "$PL"; last=$(date +%s)
    while :; do sleep 15; f=$(foreign); [ -n "$f" ] && last=$(date +%s)
      if [ ! -f "$P" ] && [ -z "$f" ]; then break; fi
      if [ -f "$P" ] && [ $(( $(date +%s) - $(stat -c %Y "$P") )) -gt 1800 ] && [ $(( $(date +%s) - last )) -gt 600 ]; then rm -f "$P"; log "PAUSE expired, no game for 10 min"; break; fi
    done; echo "$(date -Is) resume" >> "$PL"; log "resumed"
  fi
  rm -f "$ROOT/$NAME/STOP"
  "$PY" -I "$HERE/core.py" run --root "$ROOT" --win-python "$WINPY" --deadline-min "${E1_DEADLINE_MIN:-500}" "${ARGS[@]}" & CORE=$!
  # Second watchdog, independent of core.py: a TRIP file or a dead core.py means no engine may stay alive.
  ( while sleep 1; do
      if [ -f "$ROOT/$NAME/TRIP" ] || ! kill -0 "$CORE" 2>/dev/null; then
        pkill -9 -f 'VLLM::|vllm serve|vllm.entrypoints' 2>/dev/null; kill -0 "$CORE" 2>/dev/null || exit 0
      fi
    done ) & DOG=$!
  paused=
  while kill -0 "$CORE" 2>/dev/null; do
    sleep 5; w=$(why_pause); [ -z "$w" ] && continue
    paused=$w; log "PAUSE: $w; stopping the engine, the unfinished cell is dropped"
    echo "$(date -Is) pause $w; cells ended in the last 10 s: $(tail -2 "$ROOT/$NAME/cells.jsonl" 2>/dev/null | grep -o '"cell"[^,]*' | tr '\n' ' ')" >> "$PL"
    kill -TERM "$CORE" 2>/dev/null; for i in $(seq 1 40); do kill -0 "$CORE" 2>/dev/null || break; sleep 1; done
    kill -9 "$CORE" 2>/dev/null; pkill -9 -f 'VLLM::|vllm serve|vllm.entrypoints' 2>/dev/null; $SMI -rgc >/dev/null 2>&1
    log "card free"; break
  done
  wait "$CORE"; rc=$?; CORE=; kill "$DOG" 2>/dev/null; DOG=
  [ -n "$paused" ] && continue
  exit "$rc"
done
