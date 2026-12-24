#!/usr/bin/env bash
# E1 reader controls (review of draft v0.1; plan: ../roadmap-updates.md section 16; what is what: README.md).
#   run_readers.sh                  the runs on the gaming PC (WSL, queue GPU task; the runner holds the GPU lease)
#   run_readers.sh --smoke          one 10 s window per mode into C:\e1\readers\smoke: the first run on the hardware
#   run_readers.sh --clocklock      optional cell 5: five interleaved pairs unlocked / 2,475 MHz on the batch workload (vLLM)
#                                   (E1_PAIRS=1 runs the first pair only; the full run then skips it)
#   run_readers.sh --setup-tools    no GPU: CodeCarbon and Zeus, pinned in plan.json, into ~/e1-readers-venv; tools.json
#   run_readers.sh --fake [--root DIR]   dry run on any machine: real processes, simulated card, meters and tools
# Safe to stop and start again: finished runs are lines of runs.jsonl and are skipped.
# Exit: 0 complete, 75 runs left or the card is busy (run again), 5 wire current (needs a person), 6 meters,
# 7 thermal, 8 disk, 3 something missing on the PC, 4 nothing to analyse (runs fail in a row, the load dies, no baseline).
# readers.py holds the logic, the safety stop and the pause for games (C:\e1\core\PAUSE, the same pause.bat and
# resume.bat as the core grid). This wrapper finds the pythons, refuses a busy card and pushes the summaries.
# It calls nvidia-smi only before the first and after the last run: nothing here reads the card while a window is open.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
MODE=run; FAKE=; ROOT=; EXTRA=()
while [ $# -gt 0 ]; do case "$1" in
  --smoke) MODE=smoke; shift;; --setup-tools) MODE=tools; shift;; --clocklock) MODE=clocklock; shift;; --fake) FAKE=1; shift;; --root) ROOT=$2; shift 2;;
  --stage) EXTRA+=(--stage "$2"); shift 2;; *) echo "unknown argument $1"; exit 2;; esac; done
log(){ echo "[$(date +%H:%M:%S)] $*"; }

if [ -n "$FAKE" ]; then
  ROOT=${ROOT:-$(mktemp -d)}; log "dry run in $ROOT"
  if [ "$MODE" = clocklock ]; then
    python3 "$HERE/clocklock5.py" run --fake --root "$ROOT" --port "${E1_FAKE_PORT:-8734}"; rc=$?
    [ $rc -eq 0 ] && cat "$ROOT/clocklock5/summary.md"; exit $rc
  fi
  python3 "$HERE/readers.py" run --fake --smoke --root "$ROOT" ${EXTRA[@]+"${EXTRA[@]}"}; rc=$?
  [ $rc -eq 0 ] && cat "$ROOT/smoke/summary.md"; exit $rc
fi

ROOT=${ROOT:-/mnt/c/e1/readers}; CORE_ROOT=/mnt/c/e1/core; NAME=$MODE; [ "$MODE" = clocklock ] && NAME=clocklock5; mkdir -p "$ROOT" "$CORE_ROOT" || { log "cannot make $ROOT"; exit 3; }
SMI=nvidia-smi.exe; command -v $SMI >/dev/null || SMI=/mnt/c/Windows/System32/nvidia-smi.exe
export PYTHONIOENCODING=utf-8 WSLENV=${WSLENV:+$WSLENV:}PYTHONIOENCODING DO_NOT_TRACK=1
if [ "$MODE" != tools ]; then   # before anything touches the card: the python probe below initialises CUDA
  exec 9>"$ROOT/.copy.lock"     # one copy: a second start waits for the first, then goes on from its finished runs
  until flock -n 9 && ! pgrep -f "readers.py run |clocklock5.py run " >/dev/null; do log "another copy is running: waiting for it to end"; sleep 30; done
fi
WINPY=; for c in /mnt/c/e1/venv/Scripts/python.exe /mnt/c/e1/.venv/Scripts/python.exe $(find /mnt/c/e1 -maxdepth 4 -iname python.exe 2>/dev/null); do
  [ -x "$c" ] || continue
  if "$c" -c "import serial, pynvml, torch; assert torch.cuda.is_available()" >/dev/null 2>&1; then WINPY=$c; break; fi; done
[ -n "$WINPY" ] || { log "no Windows python with pyserial, pynvml and torch under C:\\e1 (the load and PMD2X on COM3 need it)"; exit 3; }
VENV=$HOME/e1-readers-venv

if [ "$MODE" = tools ]; then
  ver(){ python3 -c "import json,sys; print(json.load(open('$HERE/plan.json'))['tool_versions'][sys.argv[1]])" "$1"; }
  PK=("codecarbon==$(ver codecarbon)" "zeus==$(ver zeus)")
  UV=$(command -v uv || ls ~/home-agent-research/uv/uv ~/.local/bin/uv 2>/dev/null | head -1)
  if [ ! -x "$VENV/bin/python" ]; then
    if [ -n "$UV" ]; then "$UV" venv "$VENV" || exit 3; else python3 -m venv "$VENV" || exit 3; fi
  fi
  if [ -n "$UV" ]; then "$UV" pip install --python "$VENV/bin/python" "${PK[@]}"; else "$VENV/bin/python" -m pip install "${PK[@]}"; fi
  log "install rc=$? (a tool that did not install is written to tools.json as unavailable, with the reason)"
  { [ -n "$UV" ] && "$UV" pip freeze --python "$VENV/bin/python" || "$VENV/bin/python" -m pip freeze; } > "$ROOT/tools-freeze.txt" 2>/dev/null
  rm -f "$ROOT/tools.json"
  python3 -I "$HERE/readers.py" tools --root "$ROOT" --win-python "$WINPY" --tools-python "$VENV/bin/python"; exit $?
fi

used=$($SMI --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' \r')
[ "${used:-99999}" -lt 3000 ] || { log "the card has ${used:-?} MiB in use by something else: not touching it"; exit 75; }
log "GPU free ($used MiB); Windows python $WINPY; $($SMI --query-gpu=name,driver_version,power.limit,power.default_limit,clocks.max.sm --format=csv,noheader | tr -d '\r')"
[ -f "$CORE_ROOT/pause.bat" ] || printf '@echo off\r\necho pause > C:\\e1\\core\\PAUSE\r\necho E1: pause asked, the card is free in about a minute\r\npause\r\n' > "$CORE_ROOT/pause.bat"
[ -f "$CORE_ROOT/resume.bat" ] || printf '@echo off\r\ndel C:\\e1\\core\\PAUSE 2>nul\r\necho E1: measurements go on\r\npause\r\n' > "$CORE_ROOT/resume.bat"

DRV=; export GIT_TERMINAL_PROMPT=0
push_results(){
  local R=$HOME/e1core-repo D=work/papers/e1-energy/readers/results/$NAME URL O=$ROOT/$NAME
  [ -f "$O/runs.jsonl" ] || [ -f "$O/run.log" ] || return 0
  URL=$(git -C "$HERE" remote get-url origin 2>/dev/null) || return 0
  [ -d "$R/.git" ] || timeout 300 git clone -q --depth 20 "$URL" "$R" || return 0
  timeout 120 git -C "$R" fetch -q origin main && git -C "$R" checkout -q -B main origin/main || return 0
  mkdir -p "$R/$D"
  for f in runs.jsonl cells.jsonl plan.json summary.md meters.log pauses.log TRIP; do [ -f "$O/$f" ] && cp "$O/$f" "$R/$D/"; done
  for f in tools.json tools-freeze.txt TRIP_WIRE; do [ -f "$ROOT/$f" ] && cp "$ROOT/$f" "$R/$D/../"; done
  [ -f "$O/run.log" ] && tail -3000 "$O/run.log" > "$R/$D/run.log.txt"
  [ -f "$O/nvml_1hz.csv" ] && gzip -c "$O/nvml_1hz.csv" > "$R/$D/nvml_1hz.csv.gz"
  for f in "$O"/shelly_*.csv; do [ -f "$f" ] && gzip -c "$f" > "$R/$D/$(basename "$f").gz"; done
  # every read of every second reader, the victims' own files and the tools' reports: small, and the tables are
  # recomputed from them. Raw PMD2X frames (pmd_*.csv, 20 a second, 16 channels) stay on the PC.
  ( cd "$O/raw" 2>/dev/null && tar czf "$R/$D/raw.tar.gz" --exclude='*.ready' --exclude='*.stop' --exclude='*.part' . ) 2>/dev/null
  [ -f "$R/$D/raw.tar.gz" ] && [ "$(stat -c %s "$R/$D/raw.tar.gz")" -gt 30000000 ] && { rm -f "$R/$D/raw.tar.gz"; log "raw.tar.gz is over 30 MB: left on the PC"; }
  git -C "$R" add "$D" "$D/.." && git -C "$R" -c user.name="Ultron runner" -c user.email="noreply@anthropic.com" \
    commit -qm "e1 readers: $NAME summaries ($1)" || return 0
  for i in 1 2 3; do timeout 120 git -C "$R" pull -q --rebase origin main && timeout 120 git -C "$R" push -q origin HEAD:main && break; sleep 10; done
}
finish(){
  rc=$?; trap '' INT TERM
  [ -n "${DOG:-}" ] && kill "$DOG" 2>/dev/null
  if [ -n "$DRV" ] && kill -0 "$DRV" 2>/dev/null; then kill -TERM "$DRV" 2>/dev/null; for i in $(seq 1 40); do kill -0 "$DRV" 2>/dev/null || break; sleep 1; done; kill -9 "$DRV" 2>/dev/null; fi
  [ "$MODE" = clocklock ] && pkill -9 -f 'VLLM::|vllm serve|vllm.entrypoints' 2>/dev/null
  touch "$ROOT/$NAME/STOP" 2>/dev/null      # ends meters.py if the driver could not; the load ends by its dead-man switch
  $SMI -rgc >/dev/null 2>&1; log "clocks and limit now: $($SMI --query-gpu=clocks.sm,clocks.max.sm,power.limit,power.default_limit --format=csv,noheader | tr -d '\r')"
  n=$(cat "$ROOT/$NAME/runs.jsonl" "$ROOT/$NAME/cells.jsonl" 2>/dev/null | grep -c '"r_a"') || n=${n:-0}
  push_results "rc=$rc, $n runs"
  log "finished rc=$rc"
}
trap finish EXIT; trap 'exit 75' INT TERM
if [ "$MODE" = clocklock ]; then
  export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface} HF_HUB_OFFLINE=1 HF_TOKEN= HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1
  export VLLM_NO_USAGE_STATS=1 TOKENIZERS_PARALLELISM=false
  PY=; for c in ~/e1-vllm/bin/python ~/e1-vllm/venv/bin/python ~/adapterscan-vllm/venv/bin/python; do
    if [ -x "$c" ] && "$c" -c 'import vllm, pynvml' 2>/dev/null; then PY=$c; break; fi; done
  [ -n "$PY" ] || { log "no python with vLLM and pynvml on this PC"; exit 3; }
  "$PY" -I "$HERE/clocklock5.py" run --root "$ROOT" --win-python "$WINPY" --core-root "$CORE_ROOT" --deadline-min "${E1_DEADLINE_MIN:-100}" --pairs "${E1_PAIRS:-5}" & DRV=$!
  ( while sleep 1; do      # second watchdog, as run_core.sh: a TRIP file or a dead driver means no engine may stay alive
      if [ -f "$ROOT/$NAME/TRIP" ] || ! kill -0 "$DRV" 2>/dev/null; then
        pkill -9 -f 'VLLM::|vllm serve|vllm.entrypoints' 2>/dev/null; kill -0 "$DRV" 2>/dev/null || exit 0
      fi
    done ) & DOG=$!
  wait "$DRV"; rc=$?; DRV=; kill "$DOG" 2>/dev/null; exit "$rc"
fi
ARGS=(run --root "$ROOT" --win-python "$WINPY" --tools-python "$VENV/bin/python" --core-root "$CORE_ROOT" --deadline-min "${E1_DEADLINE_MIN:-330}")
[ "$MODE" = smoke ] && ARGS+=(--smoke)
python3 -I "$HERE/readers.py" "${ARGS[@]}" ${EXTRA[@]+"${EXTRA[@]}"} & DRV=$!
wait "$DRV"; rc=$?; DRV=
exit "$rc"
