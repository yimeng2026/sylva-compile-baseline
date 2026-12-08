"""Compile baseline v2 for the SYLVA formalization corpus.

v1 produced a flattering number (252 files "COMPILE") that was an artefact: many of
those files are 0 bytes or auto-generated placeholders that say so in comments, and the
declaration regex missed `protected theorem`. v2 fixes both and refuses to credit
empty/placeholder files.

Verdicts:
  EMPTY_FILE        0 bytes or whitespace only        -> no content, not a success
  PLACEHOLDER       self-declares 占位/自动生成/原文件为空 -> no content, not a success
  COMPILES          has >=1 theorem/lemma/example and lean exits 0 with no sorry
  COMPILES_WITH_SORRY  elaborates but a declaration uses sorry (stub, not a proof)
  COMPILE_ERROR     real errors
  DEPS_MISSING      only unresolvable imports
  TIMEOUT

Population also reports the decisive dependency split: how many files import Mathlib
(mathlib is NOT installed/built here, so those files cannot be verified on this machine).
"""
import json
import os
import re
import subprocess
import sys

ROOT = r"C:\mwtmp\gh\slim\sylva_formalization\SylvaFormalization"
TOOLCHAIN = "leanprover/lean4:v4.29.0"
TIMEOUT = 150
MAX_RUNS = 220

IMPORT_RE = re.compile(r"^import\s+(.+)$", re.M)
# includes optional visibility modifiers - v1 missed these
DECL_RE = re.compile(r"^\s*(?:protected\s+|private\s+)?(theorem|lemma|example)\b", re.M)
ANYDECL_RE = re.compile(r"\b(?:protected\s+|private\s+)?(?:theorem|lemma|example)\b")
DEF_RE = re.compile(r"^\s*(?:protected\s+|private\s+)?(def|abbrev|structure|class|instance)\b", re.M)
SORRY_RE = re.compile(r"\bsorry\b")
PLACEHOLDER_RE = re.compile(r"占位|自动生成|原文件为空|待补充形式化|TODO: 添加")
DEP_MARK = re.compile(
    r"unknown package|unknown module|object file.*not found|module .* could not be found"
    r"|import problem|unknown import", re.I)

EXCLUDE_DIRS = {"mathlib4_extracted", "archive", ".lake", "_lake", "__pycache__"}


def imports_of(txt):
    mods = []
    for m in IMPORT_RE.finditer(txt):
        for tok in m.group(1).split():
            if tok and not tok.startswith("--"):
                mods.append(tok)
    return mods


def main():
    if not os.path.isdir(ROOT):
        print("ROOT MISSING:", ROOT)
        return 1

    pop = {"total_lean": 0, "needs_mathlib": 0, "needs_other_external": 0,
           "standalone": 0, "standalone_empty": 0, "standalone_placeholder": 0,
           "standalone_defs_only": 0, "standalone_with_theorems": 0,
           "sorry_tokens_all_standalone": 0, "decls_all_standalone": 0}
    candidates = []          # standalone files that actually contain theorem/lemma/example

    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for fn in filenames:
            if not fn.endswith(".lean"):
                continue
            pop["total_lean"] += 1
            p = os.path.join(dirpath, fn)
            try:
                txt = open(p, "r", encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            top = set(m.split(".")[0] for m in imports_of(txt))
            if "Mathlib" in top:
                pop["needs_mathlib"] += 1
                continue
            ext = top - {"SylvaFormalization", "Init", "Lean", "Mathlib", ""}
            if ext:
                pop["needs_other_external"] += 1
                continue
            pop["standalone"] += 1
            pop["sorry_tokens_all_standalone"] += len(SORRY_RE.findall(txt))
            nd = len(ANYDECL_RE.findall(txt))
            pop["decls_all_standalone"] += nd
            if not txt.strip():
                pop["standalone_empty"] += 1
                continue
            if PLACEHOLDER_RE.search(txt):
                pop["standalone_placeholder"] += 1
                continue
            if nd == 0:
                pop["standalone_defs_only"] += 1
                continue
            pop["standalone_with_theorems"] += 1
            candidates.append((p, txt, nd))

    candidates.sort(key=lambda t: -t[2])
    to_run = candidates[:MAX_RUNS]

    results = []
    for p, txt, ndecl in to_run:
        try:
            r = subprocess.run(["lean", "+" + TOOLCHAIN, p],
                               capture_output=True, timeout=TIMEOUT)
            diag = (r.stdout.decode("utf-8", "replace")
                    + "\n" + r.stderr.decode("utf-8", "replace")).strip()
            rc = r.returncode
        except subprocess.TimeoutExpired:
            results.append({"file": os.path.relpath(p, ROOT), "decls": ndecl,
                            "verdict": "TIMEOUT"})
            continue
        except FileNotFoundError:
            print("lean not found"); return 2

        if rc == 0 and not diag:
            verdict = "COMPILES"
        elif diag and all(DEP_MARK.search(l) for l in diag.splitlines() if l.strip()):
            verdict = "DEPS_MISSING"
        elif rc == 0 and ("declaration uses" in diag.lower() or "sorry" in diag.lower()):
            verdict = "COMPILES_WITH_SORRY"
        else:
            verdict = "COMPILE_ERROR"
        first = next((l.strip()[:200] for l in diag.splitlines() if l.strip()), "")
        results.append({"file": os.path.relpath(p, ROOT), "decls": ndecl,
                        "defs": len(DEF_RE.findall(txt)),
                        "sorry": len(SORRY_RE.findall(txt)),
                        "verdict": verdict, "exit": rc, "first_diag": first})

    tally, declsum = {}, {}
    for x in results:
        tally[x["verdict"]] = tally.get(x["verdict"], 0) + 1
        declsum[x["verdict"]] = declsum.get(x["verdict"], 0) + x["decls"]

    out = {"scope_root": ROOT, "toolchain": TOOLCHAIN,
           "excluded_dirs": sorted(EXCLUDE_DIRS), "population": pop,
           "candidates_with_theorems": len(candidates), "ran": len(results),
           "verdict_tally": tally, "decls_by_verdict": declsum,
           "results": results,
           "caveats": [
               "Files importing Mathlib are counted but NOT compiled: mathlib is not "
               "installed and no .olean build artefacts exist on this machine.",
               "EMPTY_FILE / PLACEHOLDER are reported separately and are NOT credited "
               "as verified content.",
               "COMPILES_WITH_SORRY = elaborates as a stub; it is not a proof.",
               "The worktree scanned is the pre-split state; the bulk SYLVA_Proven* "
               "corpus was later externalised to sylva-proven-corpus.",
           ]}
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     "compile_baseline.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    print("POPULATION:", json.dumps(pop, ensure_ascii=False))
    print("candidates_with_theorems:", len(candidates), "| ran:", len(results))
    print("VERDICTS:", json.dumps(tally))
    print("decls_by_verdict:", json.dumps(declsum))
    print("--- first 20 ---")
    for x in results[:20]:
        print("  %-56s decls=%-5d %s" % (x["file"][:56], x["decls"], x["verdict"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
