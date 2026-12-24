#!/usr/bin/env python3
"""Agreement of a third coding pass (passC/, another vendor's model) with final_codes.json, per field.

Usage: python3 third_pass_agreement.py [--check-quotes <dir with <id>.txt>]   -> prints a table, writes third-pass.md
"""
import json, math, os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
final = json.load(open(f"{H}/final_codes.json"))["items"]
ids = sorted(f[:-5] for f in os.listdir(f"{H}/passC") if f.endswith(".json"))
def wilson(k, n, z=1.96):
    if not n: return (0.0, 0.0)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)
fields = list(next(iter(final.values()))["fields"]) if not ids else list(final[ids[0]]["fields"])
rows = []; K = N = 0; diff = []
for k in fields:
    a = n = 0
    for i in ids:
        c = str(json.load(open(f"{H}/passC/{i}.json"))["fields"][k]["code"]); f = final[i]["fields"][k]["code"]
        n += 1; a += c == f
        if c != f: diff.append((i, k, f, c))
    K += a; N += n; lo, hi = wilson(a, n); rows.append((k, a, n, lo, hi))
lo, hi = wilson(K, N)
L = [f"# Third pass against the final codes ({len(ids)} items: {', '.join(ids)})", "",
     f"All fields: {K}/{N} = {K / max(N, 1):.3f} (Wilson 95% interval {lo:.3f}-{hi:.3f}; cells of one paper are not independent,",
     "so the interval is optimistic).", "", "| Field | agree | n | share | 95% interval |", "|---|---|---|---|---|"]
L += [f"| {k} | {a} | {n} | {a / max(n, 1):.2f} | {lo:.2f}-{hi:.2f} |" for k, a, n, lo, hi in rows]
L += ["", "Cells where the third pass differs (item, field, final code, third-pass code):"] + [f"- {i} {k}: {f} | {c}" for i, k, f, c in diff]
if len(sys.argv) == 3 and sys.argv[1] == "--check-quotes":
    norm = lambda s: re.sub(r"\s+", " ", s); bad = n = 0
    for i in ids:
        t = norm(open(f"{sys.argv[2]}/{i}.txt").read())
        for k, v in json.load(open(f"{H}/passC/{i}.json"))["fields"].items():
            if v.get("quote"):
                n += 1
                if norm(v["quote"]) not in t: bad += 1; L.append(f"- quote not found: {i} {k}")
    L.append(f"\nQuotations of the third pass checked: {n}; not found: {bad}")
open(f"{H}/third-pass.md", "w").write("\n".join(L) + "\n"); print("\n".join(L))
