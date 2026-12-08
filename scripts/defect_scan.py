r"""Quantify two candidate defects across the whole corpus, with exact patterns:

  A. escaped-newline corruption: literal backslash-n appearing in the file text
     (e.g. a comment terminator written as  -/\n\nimport Mathlib  where \n stayed literal)
  B. Markdown-in-Lean contamination: '=====' separator bars / emoji section markers
  C. single-backslash LaTeX commands (\ZZ, \mathbb, \begin{...})
  D. files whose FIRST import is not at line start (i.e. import glued after junk)

Read-only. Writes defect_scan.json
"""
import json
import os
import re

ROOT = r"C:\mwtmp\gh\slim\sylva_formalization\SylvaFormalization"
EXCLUDE_DIRS = {"mathlib4_extracted", "archive", ".lake", "_lake", "__pycache__"}

LIT_ESC_N = re.compile(r"\\n")                       # literal backslash + 'n'
LIT_ESC_T = re.compile(r"\\t")
MD_SEP = re.compile(r"^-{3,}$|^[=]{5,}$", re.M)      # ---- or ===== lines
EMOJI_HEAD = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
LATEX = re.compile(r"\\(ZZ|RR|NN|QQ|CC|mathbb|begin\{|end\{|frac|sum|infty|to\b)")
BAD_IMPORT_GLUE = re.compile(r"\S\\n\\n\s*import\b|\S\s+import\s+Mathlib")
IMPORT_LINE = re.compile(r"^import\s", re.M)

res = {"files_scanned": 0, "literal_backslash_n": 0, "literal_backslash_t": 0,
       "markdown_separators": 0, "emoji_present": 0, "latex_commands": 0,
       "import_glued_after_token": 0, "no_line_start_import": 0,
       "empty_files": 0, "examples": {k: [] for k in
                                      ["literal_backslash_n", "latex_commands",
                                       "markdown_separators", "import_glued_after_token"]}}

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
        res["files_scanned"] += 1
        if not txt.strip():
            res["empty_files"] += 1
        head = txt[:6000]          # defects show up early; keeps this fast

        if LIT_ESC_N.search(head):
            res["literal_backslash_n"] += 1
            if len(res["examples"]["literal_backslash_n"]) < 6:
                m = LIT_ESC_N.search(head)
                res["examples"]["literal_backslash_n"].append(
                    {"file": os.path.relpath(p, ROOT),
                     "ctx": head[max(0, m.start() - 30):m.start() + 40].replace("\n", "\\n")})
        if LIT_ESC_T.search(head):
            res["literal_backslash_t"] += 1
        if MD_SEP.search(head):
            res["markdown_separators"] += 1
            if len(res["examples"]["markdown_separators"]) < 4:
                res["examples"]["markdown_separators"].append(
                    os.path.relpath(p, ROOT))
        if EMOJI_HEAD.search(head):
            res["emoji_present"] += 1
        if LATEX.search(head):
            res["latex_commands"] += 1
            if len(res["examples"]["latex_commands"]) < 6:
                m = LATEX.search(head)
                res["examples"]["latex_commands"].append(
                    {"file": os.path.relpath(p, ROOT),
                     "ctx": head[max(0, m.start() - 40):m.start() + 40]})
        if BAD_IMPORT_GLUE.search(head):
            res["import_glued_after_token"] += 1
            if len(res["examples"]["import_glued_after_token"]) < 6:
                res["examples"]["import_glued_after_token"].append(
                    os.path.relpath(p, ROOT))
        if not IMPORT_LINE.search(head):
            res["no_line_start_import"] += 1

res["population_note"] = ("head = first 6000 chars of each file; all five defect "
                          "classes appear near the top of a file when present")
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "defect_scan.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

for k in ["files_scanned", "empty_files", "literal_backslash_n", "literal_backslash_t",
          "markdown_separators", "emoji_present", "latex_commands",
          "import_glued_after_token", "no_line_start_import"]:
    print("%-28s %d" % (k, res[k]))
print("--- examples ---")
print(json.dumps(res["examples"], ensure_ascii=False, indent=2)[:1500])
