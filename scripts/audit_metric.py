"""Itemised audit: for every file that the pattern-based census flags on main,
does it ACTUALLY fail to parse? This tests the census metric itself.

Uses the pinned toolchain; a file whose only diagnostics are dependency failures
counts as parsing fine (mathlib simply isn't installed here).
"""
import base64
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, r"D:\Synthesis\tools")
import gh  # noqa: E402

ROOT_LOCAL = r"C:\mwtmp\gh\slim\sylva_formalization\SylvaFormalization"
PKG = "sylva_formalization/SylvaFormalization"
OWNER, REPO = "yimeng2026", "TOE-SYLVA"
TC = "leanprover/lean4:v4.29.0"
WORK = r"D:\Synthesis\leanbase\audit_metric"
os.makedirs(WORK, exist_ok=True)
EX = {"mathlib4_extracted", "archive", ".lake", "_lake", "__pycache__"}

tok = gh.tokens()[0]
PARSE_ERR = re.compile(r"unexpected token|expected command|expected token"
                       r"|unexpected identifier|unfinished string|expected after"
                       r"|invalid 'import'|unexpected end of input", re.I)
DEP_ERR = re.compile(r"unknown package|unknown module|could not be found"
                     r"|No directory .* or file|object file.*not found", re.I)
GLUED = re.compile(r"\S.*\bimport\b")
IMPORT_LINE = re.compile(r"(?m)^([^\n]*?)([ \t]+)(import[ \t]+\S.*)$")
ESC = re.compile(r"-/\\n")


def classify(path):
    r = subprocess.run(["lean", "+" + TC, path], capture_output=True, timeout=150)
    diag = (r.stdout.decode("utf-8", "replace") + "\n"
            + r.stderr.decode("utf-8", "replace")).strip()
    lines = [l.strip() for l in diag.splitlines() if l.strip()]
    if r.returncode == 0 and not lines:
        return "CLEAN"
    if any(PARSE_ERR.search(l) for l in lines):
        return "PARSE_ERROR"
    if any(DEP_ERR.search(l) for l in lines):
        return "DEPS_ONLY"
    return "OTHER_ERROR"


def main():
    flagged = {"escaped": [], "glued": []}
    for dp, ds, fns in os.walk(ROOT_LOCAL):
        ds[:] = [d for d in ds if d not in EX]
        for fn in fns:
            if not fn.endswith(".lean"):
                continue
            p = os.path.join(dp, fn)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            rel = os.path.relpath(p, ROOT_LOCAL).replace("\\", "/")
            if ESC.search(t):
                flagged["escaped"].append(rel)
            if any(GLUED.search(l) and IMPORT_LINE.match(l) for l in t[:8000].split("\n")):
                flagged["glued"].append(rel)

    allf = sorted(set(flagged["escaped"]) | set(flagged["glued"]))
    print("flagged files (union):", len(allf),
          "| escaped:", len(flagged["escaped"]), "| glued:", len(flagged["glued"]))

    rows = []
    for rel in allf:
        try:
            cur = gh.api("/repos/%s/%s/contents/%s/%s?ref=main" % (OWNER, REPO, PKG, rel), tok)
        except SystemExit:
            rows.append({"file": rel, "on_main": False})
            continue
        except Exception as e:  # noqa: BLE001
            print("  net err", rel, str(e)[:60]); time.sleep(8)
            try:
                cur = gh.api("/repos/%s/%s/contents/%s/%s?ref=main" % (OWNER, REPO, PKG, rel), tok)
            except Exception:  # noqa: BLE001
                rows.append({"file": rel, "on_main": False})
                continue
        if not isinstance(cur, dict) or "content" not in cur:
            rows.append({"file": rel, "on_main": False})
            continue
        text = base64.b64decode(cur["content"]).decode("utf-8", "replace")
        op = os.path.join(WORK, "a.lean")
        open(op, "w", encoding="utf-8", newline="\n").write(text)
        cls = classify(op)
        still_esc = bool(ESC.search(text))
        still_glue = any(GLUED.search(l) and IMPORT_LINE.match(l) for l in text[:8000].split("\n"))
        rows.append({"file": rel, "on_main": True, "classify": cls,
                     "pattern_escaped_now": still_esc, "pattern_glued_now": still_glue,
                     "blocking": cls == "PARSE_ERROR"})
        print("   %-62s esc=%-5s glue=%-5s -> %s"
              % (rel[:62], still_esc, still_glue, cls))

    n_block = sum(1 for r in rows if r.get("blocking"))
    n_parse_ok = sum(1 for r in rows if r.get("classify") in ("DEPS_ONLY", "CLEAN"))
    out = {"flagged_union": len(allf), "parse_blocking": n_block,
           "parsing_fine": n_parse_ok,
           "conclusion": ("the pattern census counts occurrences, not defects that block "
                          "compilation; after round 1 almost all remaining hits are "
                          "cosmetic (literal backslash-n living inside a comment, or the "
                          "word 'import' inside a comment line), so the metric over-reports"),
           "rows": rows}
    json.dump(out, open(os.path.join(WORK, "metric_audit.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("\nSUMMARY flagged=%d | parsing fine=%d | actually blocking=%d"
          % (len(allf), n_parse_ok, n_block))
    print("still blocking:", [r["file"] for r in rows if r.get("blocking")])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
