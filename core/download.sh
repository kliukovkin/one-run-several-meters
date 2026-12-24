#!/usr/bin/env bash
# E1 core: fetch every model of grid.json at its pinned revision into the Hugging Face cache of the gaming PC (WSL).
# No GPU. No token is used or asked for: a model that needs one (gated) or is not there is written to
# C:\e1\core\dropped.json with the reason, and the runs leave it out with a log line. Exit 1 only when the reference
# model is missing (then nothing can run).
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=${E1_ROOT:-/mnt/c/e1/core}; mkdir -p "$ROOT"
export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface} HF_TOKEN= HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_ENABLE_HF_TRANSFER=0
PY=; for c in ~/e1-vllm/bin/python ~/e1-vllm/venv/bin/python ~/adapterscan-vllm/venv/bin/python; do
  if [ -x "$c" ] && "$c" -c 'import huggingface_hub' 2>/dev/null; then PY=$c; break; fi; done
[ -n "$PY" ] || { echo "no python with huggingface_hub"; exit 3; }
free=$(df -BG --output=avail "$HOME" | tail -1 | tr -dc 0-9); echo "free disk: ${free} GB; cache: $HF_HOME"
[ "${free:-0}" -ge 60 ] || { echo "less than 60 GB free: not downloading"; exit 8; }
"$PY" -I - "$HERE/grid.json" "$ROOT/dropped.json" <<'PY'
import json, os, sys, time
from huggingface_hub import snapshot_download
grid = json.load(open(sys.argv[1])); dropped = {}
for m in grid["models"]:
    if m.get("dropped"):
        print(f"{m['id']}: out of the grid ({m['dropped']})", flush=True); continue
    t = time.time()
    for attempt in (1, 2, 3):
        try:
            p = snapshot_download(m["repo"], revision=m["revision"], token=False)
            gb = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(p) for f in fs) / 2 ** 30
            print(f"{m['id']}: {m['repo']}@{m['revision'][:10]} ready, {gb:.1f} GB, {time.time() - t:.0f} s", flush=True); break
        except Exception as e:
            name = type(e).__name__; gated = "Gated" in name or "401" in str(e) or "403" in str(e)
            if gated or "NotFound" in name or attempt == 3:
                why = ("gated repository and no Hugging Face token on this PC" if gated else f"download failed: {name}: {str(e)[:200]}")
                dropped[m["id"]] = why; print(f"{m['id']}: DROPPED, {why}", flush=True); break
            print(f"{m['id']}: attempt {attempt} failed ({name}), again in 30 s", flush=True); time.sleep(30)
json.dump(dropped, open(sys.argv[2], "w"), indent=1)
ref = grid["reference"]["model"]
sys.exit(1 if ref in dropped else 0)
PY
rc=$?; echo "dropped: $(cat "$ROOT/dropped.json" 2>/dev/null | tr -d '\n')"; du -sh "$HF_HOME/hub" 2>/dev/null; exit $rc
