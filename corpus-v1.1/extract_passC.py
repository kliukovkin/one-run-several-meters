#!/usr/bin/env python3
"""Write the third pass (passC/) from a read-only coder's answer, byte for byte its codes.

The third coder (codex, read-only sandbox, task 0885) cannot write files; it answers with one fenced ```json block
per paper. This script only parses and copies: it never changes a code or a quote. It refuses the whole answer if a
block does not parse, an item is missing, repeated or unknown, or a paper does not have exactly the 24 fields.

Usage: python3 extract_passC.py <answer.md>    (writes passC/<item>.json, prints one line per item)
"""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
final = json.load(open(f"{H}/final_codes.json"))["items"]
WANT = "D11 C5 D77 C6 A8 B13 B10 C10 C2 D80 B5 A2 D5 D15 D112 D9 A14 D89 A4 D6".split()
FIELDS = list(next(iter(final.values()))["fields"])
text = open(sys.argv[1], encoding="utf-8").read()
blocks = re.findall(r"```json\s*\n(.*?)\n```", text, re.S)
got = {}
for b in blocks:
    d = json.loads(b)
    i = d.get("id")
    assert i in WANT, f"unknown item {i!r}"
    assert i not in got, f"item {i} given twice"
    f = d.get("fields")
    assert isinstance(f, dict) and sorted(f) == sorted(FIELDS), f"{i}: fields must be exactly the {len(FIELDS)} of the brief"
    for k, v in f.items():
        assert isinstance(v, dict) and "code" in v, f"{i} {k}: needs {{code, quote}}"
    assert d.get("coder"), f"{i}: no coder"
    got[i] = d
missing = [i for i in WANT if i not in got]
assert not missing, f"missing items: {missing}"
os.makedirs(f"{H}/passC", exist_ok=True)
for i in WANT:
    with open(f"{H}/passC/{i}.json", "w", encoding="utf-8") as fh:
        json.dump(got[i], fh, ensure_ascii=False, indent=1); fh.write("\n")
    print("wrote", i)
