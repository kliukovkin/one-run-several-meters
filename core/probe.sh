#!/usr/bin/env bash
# Read-only look at Ultron (WSL) before the E1 core runs: pythons, model cache, HF token presence (never its value),
# Shelly address file (never the address), disk, memory. Prints facts only; changes nothing.
set -u
echo "== wsl"; uname -r; nproc; free -g | sed -n 2p; df -h ~ /mnt/c 2>/dev/null | sed 1d; hostname -I
echo "== pythons with vllm"
for c in ~/e1-vllm/bin/python ~/e1-vllm/venv/bin/python ~/adapterscan-vllm/venv/bin/python ~/powercap/venv/bin/python; do
  [ -x "$c" ] && echo "$c: $("$c" -c 'import vllm, torch, pynvml; print(vllm.__version__, torch.__version__)' 2>&1 | tail -1)"
done
echo "== hf caches"
for h in ~/multi-lora-bench/.cache ~/.cache/huggingface ~/e1/hf; do
  [ -d "$h/hub" ] && { echo "$h: $(du -sh "$h/hub" 2>/dev/null | cut -f1)"; ls "$h/hub" | grep '^models--' | sed 's/^/   /'; }
done
echo "== hf token: env $([ -n "${HF_TOKEN:-}${HUGGING_FACE_HUB_TOKEN:-}" ] && echo yes || echo no), file $(for f in ~/.cache/huggingface/token ~/.huggingface/token ~/multi-lora-bench/.cache/token; do [ -s "$f" ] && echo "yes"; done | head -1)"
echo "== windows python"
for c in /mnt/c/e1/venv/Scripts/python.exe /mnt/c/e1/.venv/Scripts/python.exe $(find /mnt/c/e1 -maxdepth 4 -iname python.exe 2>/dev/null); do
  [ -x "$c" ] && echo "$c: $("$c" -c 'import sys, serial, pynvml; print(sys.version.split()[0], "serial", serial.__version__)' 2>&1 | tail -1 | tr -d '\r')"
done
echo "== C:/e1"; ls /mnt/c/e1 2>/dev/null | tr '\n' ' '; echo; ls /mnt/c/e1/shelly 2>/dev/null | tr '\n' ' '; echo
ip=$(python3 - <<'PY'
import json, glob, re
for f in ("/mnt/c/e1/shelly/find.json", "/mnt/c/e1/shelly/config.json"):
    try:
        d = json.load(open(f))
        k = [x for x in d if re.match(r"\d+\.\d+\.\d+\.\d+$", x)]
        if k: print(k[0]); break
        s = json.dumps(d); m = re.search(r'"(?:ip|sta_ip)": "(\d+\.\d+\.\d+\.\d+)"', s)
        if m: print(m[1]); break
    except Exception: pass
PY
)
if [ -n "$ip" ]; then echo "shelly address: found in C:/e1/shelly"; curl -s -m 3 "http://$ip/rpc/Switch.GetStatus?id=0" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("shelly from WSL: apower", d.get("apower"), "aenergy", d.get("aenergy",{}).get("total"))' 2>&1 | tail -1
else echo "shelly address: NOT found in find.json/config.json"; grep -rlE 'Switch.GetStatus' /mnt/c/e1 --include=*.py 2>/dev/null | head -5; fi
echo "== gpu"; nvidia-smi --query-gpu=name,driver_version,memory.used,memory.total,power.limit,clocks.max.sm,temperature.gpu --format=csv,noheader
echo "== com ports"; powershell.exe -NoProfile -Command "[System.IO.Ports.SerialPort]::GetPortNames() -join ' '" 2>/dev/null | tr -d '\r'
echo "== wslconfig"; cat /mnt/c~/.wslconfig 2>/dev/null | tr -d '\r'
echo "== uv"; command -v uv || ls ~/home-agent-research/uv/uv 2>/dev/null
