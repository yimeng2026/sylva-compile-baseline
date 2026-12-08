"""Precise re-count of the two metrics that v1 measured wrongly, plus direct
evidence of the dependency wall.

  (1) glued_import  : an `import` keyword that is NOT the first token on its line
                      (i.e. genuinely stuck to preceding text) -- v1's regex matched
                      ordinary newlines and reported a bogus 66,253.
  (2) esc_corruption: files containing the literal sequence  -/\n  (comment terminator
                      followed by a literal backslash-n) -- the concrete defect that made
                      all 8 locally-checkable theorem files fail to parse.
  (3) md_in_comment_note: how many of the 66,172 '=====' hits sit inside a /- -/ block
                      comment (=> legal Lean, NOT a defect).
  (4) dependency wall evidence: run `lean` on two real Mathlib-importing files and record
                      verbatim output, proving the failure reason is a missing dependency
                      rather than a broken proof.
"""
import json
import os
import re
import subprocess

ROOT = r"C:\mwtmp\gh\slim\sylva_formalization\SylvaFormalization"
EXCLUDE_DIRS = {"mathlib4_extracted", "archive", ".lake", "_lake", "__pycache__"}
TOOLCHAIN = "leanprover/lean4:v4.29.0"

IMPORT_KW = re.compile(r"(?m)(?P<line>[^\n]*\bimport\b[^\n]*)")
GLUED = re.compile(r"\S.*\bimport\b")           # non-space before 'import' on same line
ESC = re.compile(r"-/\\n")                       # literal  -/\n
BLOCK = re.compile(r"/-.*?-/", re.S)
MD = re.compile(r"^[=]{5,}$", re.M)

out = {"glued_import_files": 0, "esc_corruption_files": 0,
       "md_lines_inside_block_comment": 0, "md_files_all_inside_comment": 0,
       "md_files_with_bare_md": 0, "glued_examples": [], "esc_examples": [],
       "bare_md_examples": []}

for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
    for fn in filenames:
        if not fn.endswith(".lean"):
            continue
        p = os.path.join(dirpath, fn)
        try:
            txt = open(p, "r", encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        rel = os.path.relpath(p, ROOT)
        head = txt[:8000]

        # (1) glued import: line contains non-space before the import keyword
        for m in IMPORT_KW.finditer(head):
            if GLUED.search(m.group("line")):
                out["glued_import_files"] += 1
                if len(out["glued_examples"]) < 5:
                    out["glued_examples"].append({"file": rel, "line": m.group("line")[:150]})
                break

        # (2) literal -/\n
        if ESC.search(head):
            out["esc_corruption_files"] += 1
            if len(out["esc_examples"]) < 12:
                out["esc_examples"].append(rel)

        # (3) is the '=====' text inside a block comment?
        md_positions = [m.start() for m in MD.finditer(head)]
        if not md_positions:
            continue
        blocks = [(b.start(), b.end()) for b in BLOCK.finditer(head)]
        inside = [pos for pos in md_positions
                  if any(a <= pos < b for a, b in blocks)]
        out["md_lines_inside_block_comment"] += len(inside)
        if len(inside) == len(md_positions):
            out["md_files_all_inside_comment"] += 1
        else:
            out["md_files_with_bare_md"] += 1
            if len(out["bare_md_examples"]) < 5:
                out["bare_md_examples"].append(rel)

# (4) dependency wall evidence
evidence = []
for rel in ["CondensedMatter/CrystalStructure.lean", "Complexity/CookLevin_theorem.lean"]:
    fp = os.path.join(ROOT, rel)
    if not os.path.exists(fp):
        continue
    try:
        r = subprocess.run(["lean", "+" + TOOLCHAIN, fp], capture_output=True, timeout=120)
        diag = (r.stdout.decode("utf-8", "replace") + "\n"
                + r.stderr.decode("utf-8", "replace")).strip()
    except Exception as e:                     # noqa: BLE001
        diag = "EXC " + str(e)[:200]
    lines = [l.strip() for l in diag.splitlines() if l.strip()][:6]
    evidence.append({"file": rel, "exit": r.returncode if "r" in dir() else None,
                     "diagnostics_head": lines})
out["dependency_wall_evidence"] = evidence

out["interpretation"] = {
    "glued_import_files": "files where `import` is stuck behind other text (real parse defect)",
    "esc_corruption_files": "files containing the literal sequence '-/\\n' (escaped-newline corruption)",
    "md_files_all_inside_comment": "'=====' only inside /- -/ block comments -> LEGAL Lean, not a defect",
    "md_files_with_bare_md": "'=====' appearing outside any block comment -> would be a real parse error",
}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "defect_precise.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

for k in ["glued_import_files", "esc_corruption_files", "md_files_all_inside_comment",
          "md_files_with_bare_md"]:
    print("%-32s %d" % (k, out[k]))
print("\nesc_examples:", out["esc_examples"][:8])
print("bare_md_examples:", out["bare_md_examples"][:5])
print("\n=== dependency wall ===")
for e in evidence:
    print("-", e["file"], "exit=", e["exit"])
    for l in e["diagnostics_head"][:3]:
        print("    ", l[:170])
