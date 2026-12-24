#!/usr/bin/env python3
"""Build final_codes.json and the practice table from the two coding passes, the adjudication and the v1 CSVs.

Usage: python3 build_final.py   (run from this folder; needs ../../texts only for --check-quotes <dir>)
"""
import csv, json, os, re, sys, collections
H = os.path.dirname(os.path.abspath(__file__))
P = os.path.dirname(H)
F = ("in_scope read_depth kind boundary if_nvml if_rapl if_bmc if_ext_meter if_other_sw sampling sampling_value_ms "
     "ext_validation energy_method window_stated engine engine_version gpu_driver cuda idle regime metric time_source "
     "repeats gpu_class").split()
adj = json.load(open(f"{H}/adjudication.json"))
src = json.load(open(f"{H}/sources.json"))
ids = sorted(f[:-5] for f in os.listdir(f"{H}/passA"))
final = {}; cells = dis = 0; per = collections.Counter()
for i in ids:
    a = json.load(open(f"{H}/passA/{i}.json"))["fields"]; b = json.load(open(f"{H}/passB/{i}.json"))["fields"]
    row = {}
    for k in F:
        ca, cb = str(a[k]["code"]), str(b[k]["code"]); cells += 1
        if ca == cb:
            row[k] = {"code": ca, "quote": a[k]["quote"] or b[k]["quote"], "agreed": True}
        else:
            dis += 1; per[k] += 1
            code, why = adj[i][k]
            q = a[k]["quote"] if ca == code else b[k]["quote"] if cb == code else (a[k]["quote"] or b[k]["quote"])
            row[k] = {"code": code, "quote": q, "agreed": False, "pass_a": ca, "pass_b": cb, "adjudication": why}
    s = src[i]["arxiv"]  # an arXiv id, or a URL/DOI for items not on arXiv (A7, A16, B12)
    final[i] = {"group": "new" if i.startswith("D") else "old", "source": f"arXiv:{s}{src[i]['ver']}" if re.fullmatch(r"\d{4}\.\d{4,5}", s) else s,
                "evidence": "per_cell", "fields": row}
# old measured items without a re-coding (none since task 0578): keep their codes of 2026-12-01 (codebook v1)
for r in csv.DictReader(open(f"{P}/e1-corpus-codes-2026-12-01.csv")):
    if r["kind"] in ("measured", "mixed") and r["id"] not in final:
        final[r["id"]] = {"group": "old", "source": "not on arXiv", "evidence": "none (codebook v1 codes, re-coding pending)",
                          "fields": {k: {"code": v} for k, v in r.items() if k != "id"}}
for r in csv.DictReader(open(f"{P}/e1-corpus-v1-codes.csv")):
    if r["id"] in final:  # second-group item re-coded with quotations (2026-12-22): keep the re-coding, remember the old codes
        final[r["id"]]["title"] = r["title"]; final[r["id"]]["codes_2026_12_02"] = {k: r[k] for k in F if k in r}; continue
    final[r["id"]] = {"group": "new", "source": r["arxiv_id"] or r["doi"], "title": r["title"],
                      "evidence": "none stored (quotes of the 2026-12-02 passes were lost)",
                      "fields": {k: {"code": r[k]} for k in F if k in r}}
json.dump({"codebook": "v1 + v1.1 + v1.2", "built_by": "corpus-v1.1/build_final.py", "items": final},
          open(f"{H}/final_codes.json", "w"), indent=1, ensure_ascii=False)
c = lambda it, k: it["fields"].get(k, {}).get("code")
def table(items):
    n = len(items); g = lambda f: sum(1 for it in items if f(it))
    return [("n", n),
     ("boundary gpu_only", g(lambda t: c(t, "boundary") == "gpu_only")),
     ("uses NVML", g(lambda t: c(t, "if_nvml") == "yes")),
     ("sampling interval stated", g(lambda t: c(t, "sampling") == "stated")),
     ("cumulative reading at window ends only", g(lambda t: c(t, "sampling") == "counter_diff")),
     ("energy_method not_stated", g(lambda t: c(t, "energy_method") == "not_stated")),
     ("window stated", g(lambda t: c(t, "window_stated") == "yes")),
     ("ext_validation yes_meter", g(lambda t: c(t, "ext_validation") == "yes_meter")),
     ("uses external meter", g(lambda t: c(t, "if_ext_meter") == "yes")),
     ("engine version stated", g(lambda t: c(t, "engine_version") == "stated")),
     ("gpu driver stated", g(lambda t: c(t, "gpu_driver") == "stated")),
     ("cuda stated", g(lambda t: c(t, "cuda") == "stated")),
     ("idle not_stated", g(lambda t: c(t, "idle") == "not_stated")),
     ("time source stated", g(lambda t: c(t, "time_source") == "yes")),
     ("repeats stated", g(lambda t: c(t, "repeats") == "yes"))]
old = [v for v in final.values() if v["evidence"] == "per_cell" and c(v, "in_scope") == "yes" and c(v, "kind") in ("measured", "mixed")]
new = [v for v in final.values() if v["evidence"] != "per_cell" and v["group"] == "new" and c(v, "in_scope") == "yes" and c(v, "read_depth") == "full" and c(v, "kind") in ("measured", "mixed")]
to, tn, ta = table(old), table(new), table(old + new)
L = [f"Agreement of the two passes on the items coded with quotations: {cells - dis}/{cells} cells = {(cells - dis) / cells:.3f}; "
     f"disagreements by field: {dict(per.most_common())}", "",
     "The draft's practice table is the first two columns. Items without quotations are listed, never pooled.", "",
     "| Practice | with quotations | % | without (codes of 2 Dec) |", "|---|---|---|---|"]
for (k, x), (_, y) in zip(to, tn):
    L.append(f"| {k} | {x} | {'' if k == 'n' else round(100 * x / to[0][1])} | {y} |")
xt = collections.Counter((c(v, "energy_method"), c(v, "sampling")) for v in old)
L += ["", "energy_method x sampling (with quotations): " + ", ".join(f"{a}/{b} {n}" for (a, b), n in xt.most_common())]
gc = collections.Counter(c(v, "gpu_class") for v in old)
L += ["", "gpu_class (with quotations): " + ", ".join(f"{k} {v}" for k, v in gc.most_common()),
      "", "yes_meter items: " + ", ".join(k for k, v in final.items() if c(v, "ext_validation") == "yes_meter" and v in old + new),
      "external meter items: " + ", ".join(k for k, v in final.items() if c(v, "if_ext_meter") == "yes" and v in old + new),
      "items re-coded out of the table (kind or scope changed): " + ", ".join(k for k, v in final.items() if v["evidence"] == "per_cell" and v not in old)]
open(f"{H}/table.md", "w").write("\n".join(L) + "\n"); print("\n".join(L))
if len(sys.argv) == 3 and sys.argv[1] == "--check-quotes":
    bad = n = 0; norm = lambda s: re.sub(r"\s+", " ", s)
    have = [i for i in ids if os.path.exists(f"{sys.argv[2]}/{i}.txt")]
    print(f"texts found for {len(have)} of {len(ids)} items; missing: {', '.join(i for i in ids if i not in have) or 'none'}")
    for i in have:
        t = norm(open(f"{sys.argv[2]}/{i}.txt").read())
        for p in ("passA", "passB"):
            for k, v in json.load(open(f"{H}/{p}/{i}.json"))["fields"].items():
                if v["quote"]:
                    n += 1
                    if norm(v["quote"]) not in t: bad += 1; print("BAD", i, p, k)
    print(f"quotes checked: {n}; not found: {bad}")
