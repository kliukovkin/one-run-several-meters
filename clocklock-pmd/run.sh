#!/usr/bin/env bash
# E1 NEXT 13(a,b) night run from Windows (2026-12-21): does the NVML counter hold against PMD2X at locked SM clocks?
# Gaming PC, WSL, queue night task (paper run). Each cell = ladder_env.py (idle 20 s, 25/50/100% bf16 matmul 45 s each,
# idle 20 s; safety kill on wire current > 9 A or PMD2X silence) at one SM clock lock. Order: 5 alternating pairs
# unlocked/2475 MHz, then 2300, 2100, 1920 twice. Clocks reset on every exit. Raw per cell in C:\e1\pmd\clockladder\.
# Matmul load, not the vLLM workload of 0255: this checks the counter, not J/token.
set -uo pipefail
SRC=$(cd "$(dirname "$0")" && pwd)
WIN=/mnt/c/e1/pmd; RUN=$WIN/clockladder; OUTREPO=$SRC/results
SMI=nvidia-smi.exe; command -v $SMI >/dev/null || SMI=/mnt/c/Windows/System32/nvidia-smi.exe
log(){ echo "[$(date +%H:%M:%S)] $*" | tee -a "$RUN/run.log"; }
mkdir -p "$RUN" "$OUTREPO"
reset(){ $SMI -rgc >/dev/null 2>&1; log "clocks reset: $($SMI --query-gpu=clocks.sm,clocks.max.sm --format=csv,noheader)"; }
CLK=
trap 'kill $CLK 2>/dev/null; reset' EXIT INT TERM
used=$($SMI --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' \r')
[ "${used:-99999}" -lt 3000 ] || { log "GPU busy ($used MiB): not touching it"; exit 75; }
[ -f "$WIN/load_duty.py" ] || { log "missing C:\\e1\\pmd\\load_duty.py"; exit 3; }
cp "$SRC/../repo/scripts/pc/windows/pmd/ladder_env.py" "$WIN/ladder_env.py"
PY=
for c in /mnt/c/e1/venv/Scripts/python.exe /mnt/c/e1/.venv/Scripts/python.exe $(find /mnt/c/e1 -maxdepth 4 -iname python.exe 2>/dev/null); do
  [ -x "$c" ] || continue
  if "$c" -c "import serial, pynvml, torch; assert torch.cuda.is_available()" >/dev/null 2>&1; then PY=$c; break; fi
done
[ -n "$PY" ] || { log "no Windows python with serial+pynvml+torch under C:\\e1"; exit 3; }
log "python: $PY; GPU: $($SMI --query-gpu=name,driver_version,clocks.max.sm,pcie.link.gen.max --format=csv,noheader)"
CELLS="none 2475 none 2475 none 2475 none 2475 none 2475 2300 2100 1920 1920 2100 2300"
i=0
for clk in $CELLS; do
  i=$((i+1)); name=$(printf "%02d-%s" $i $clk); d="$RUN/$name"; [ -f "$d/ladder.md" ] && { log "$name done, skip"; continue; }
  mkdir -p "$d"
  if [ "$clk" = none ]; then $SMI -rgc >/dev/null; else $SMI -lgc $clk,$clk >/dev/null || { log "-lgc $clk refused"; continue; }; fi
  ( while true; do echo "$(date +%s.%N),$($SMI --query-gpu=clocks.sm,power.draw,temperature.gpu,pcie.link.gen.current --format=csv,noheader,nounits)"; sleep 1; done ) > "$d/clocks.csv" & CLK=$!
  log "cell $name start"
  E1_LADDER_DIR="C:\\e1\\pmd\\clockladder\\$name" PYTHONIOENCODING=utf-8 WSLENV=E1_LADDER_DIR:PYTHONIOENCODING timeout 600 "$PY" "C:\\e1\\pmd\\ladder_env.py" >> "$RUN/run.log" 2>&1
  log "cell $name rc=$?"; kill $CLK 2>/dev/null
  $SMI -rgc >/dev/null; sleep 20   # cool-down between cells
done
reset
for d in "$RUN"/[0-9]*; do n=$(basename "$d"); mkdir -p "$OUTREPO/$n"; cp "$d"/ladder.md "$d"/stages.csv "$d"/clocks.csv "$OUTREPO/$n/" 2>/dev/null; done
cp "$RUN/run.log" "$OUTREPO/" 2>/dev/null
cd ~/atlas && git add work/papers/e1-energy/clocklock-pmd/results && git -c user.name="Ultron runner" -c user.email=noreply@anthropic.com commit -qm "e1: clock-lock x PMD2X night run (Windows) summaries" && for k in 1 2 3; do git pull -q --rebase origin main && git push -q origin HEAD:main && break; sleep 10; done
log "done; raw stays in C:\\e1\\pmd\\clockladder"
