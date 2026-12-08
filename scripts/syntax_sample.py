"""Stratified sample of Mathlib-importing files, classified by the FIRST wall they hit.

Lean only reports "unknown package 'Mathlib'" AFTER a successful parse. So:

  NEEDS_MATHLIB   diagnostics are all dependency-resolution failures -> file parses;
                  would still need a mathlib build to be verified
  SYNTAX_ERROR    real parse errors -> mathlib will NOT rescue it
  COMPILES        (unexpected: means it doesn't really need mathlib)

Gives the corpus-level answer to: "how much of the formalization could never have
been machine-checked, regardless of dependencies?"
"""
import json
import os
import random
import re
import subprocess

ROOT = r"C:\mwtmp\gh\slim\sylva_formalization\SylvaFormalization"
EXCLUDE_DIRS = {"mathlib4_extracted", "archive", ".lake", "_lake", "__pycache__"}
TOOLCHAIN = "leanprover/lean4:v4.29.0"
N = 100

IMPORT_RE = re.compile(r"^import\s+(.+)$", re.M)
DEP_MARK = re.compile(r"unknown package|unknown module|object file.*not found"
                      r"|module .* could not be found", re.I)
SYNTAX_MARK = re.compile(r"unexpected token|expected command|invalid 'import'"
                         r"|expected|unknown identifier|error:", re.I)


def mathlib_files_by_dir(limit_per_dir=400):
    buckets = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        got = 0
        for fn in filenames:
            if not fn.endswith(".lean"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                head = open(p, "r", encoding="utf-8", errors="replace").read()  # full read: header comments push imports past 3000 chars
            except OSError:
                continue
            mods = []
            for m in IMPORT_RE.finditer(head):
                mods += [t for t in m.group(1).split() if not t.startswith("--")]
            if any(x.split(".")[0] == "Mathlib" for x in mods):
                buckets.setdefault(os.path.relpath(dirpath, ROOT), []).append(p)
                got += 1
                if got >= limit_per_dir:
                    break
    return buckets


random.seed(20261208)
buckets = mathlib_files_by_dir()
dirs = sorted(buckets)
print("directories containing Mathlib-importing files:", len(dirs))
print("total Mathlib-importing files enumerated:", sum(len(v) for v in buckets.values()))

# stratified pick: round-robin over directories, random within each
pool = {d: random.sample(v, min(len(v), 12)) for d, v in buckets.items()}
flat = [p for d in sorted(pool) for p in pool[d]]
random.shuffle(flat)
sample = flat[:N]

res = []
for p in sample:
    try:
        r = subprocess.run(["lean", "+" + TOOLCHAIN, p], capture_output=True, timeout=120)
        diag = (r.stdout.decode("utf-8", "replace") + "\n"
                + r.stderr.decode("utf-8", "replace")).strip()
        rc = r.returncode
    except subprocess.TimeoutExpired:
        res.append({"file": os.path.relpath(p, ROOT), "cls": "TIMEOUT"})
        continue
    if rc == 0 and not diag:
        cls = "COMPILES"
    else:
        lines = [l for l in diag.splitlines() if l.strip()]
        dep = sum(1 for l in lines if DEP_MARK.search(l))
        has_syntax = bool(re.search(r"unexpected token|expected command|invalid 'import'", diag, re.I))
        if dep and not has_syntax:
            cls = "NEEDS_MATHLIB"
        elif has_syntax:
            cls = "SYNTAX_ERROR"
        elif dep:
            cls = "NEEDS_MATHLIB_AND_SYNTAX"
        else:
            cls = "OTHER_ERROR"
    first = next((l.strip()[:200] for l in diag.splitlines() if l.strip()), "")
    res.append({"file": os.path.relpath(p, ROOT), "cls": cls, "exit": rc, "first": first})

tally = {}
for x in res:
    tally[x["cls"]] = tally.get(x["cls"], 0) + 1

out = {"sampled": len(res), "tally": tally,
        "rate_syntax_broken": round((tally.get("SYNTAX_ERROR", 0)
                                     + tally.get("NEEDS_MATHLIB_AND_SYNTAX", 0)) / max(1, len(res)), 4),
        "results": res,
        "method": "round-robin over directories, random within directory, seed=20261208"}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "syntax_sample.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

print("TALLY:", json.dumps(tally))
print("syntax-broken rate:", out["rate_syntax_broken"])
print("--- examples per class ---")
seen = set()
for x in res:
    if x["cls"] not in seen:
        seen.add(x["cls"])
        print("  [%s] %s\n      %s" % (x["cls"], x["file"][:70], x.get("first", "")[:160]))
