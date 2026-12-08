"""Read-only inventory of the local TOE-SYLVA clones.

Answers, with evidence:
  1. Is there a Lake project (lakefile / lean-toolchain) anywhere, and where?
  2. Is mathlib (or any dependency build) available on this machine?
  3. What do the .lean files actually import? (Mathlib vs Init vs project-local)
  4. Declaration density and trust-leak markers (sorry/admit/axiom/opaque/native_decide).

Nothing is modified. Output: leanbase_scan.json
"""
import json
import os
import re
import sys

# read_content=False -> structural scan only (the full clone has ~146k .lean files;
# reading every one is not needed to answer the project-layout question).
ROOTS = [
    (r"C:\mwtmp\gh\slim", True),      # slim worktree: curated corpus (Proven bulk removed)
    (r"D:\TOE-SYLVA-pull", False),    # full clone (includes bulk Proven modules)
    (r"D:\toe-sylva-final", True),    # other local copy
]

DECL_RE = re.compile(r"^\s*(theorem|lemma|example|def|abbrev|structure|class|instance)\b", re.M)
SORRY_RE = re.compile(r"\bsorry\b")
ADMIT_RE = re.compile(r"\badmit\b")
AXIOM_RE = re.compile(r"^\s*(axiom|opaque)\b", re.M)
NATIVE_RE = re.compile(r"native_decide")
IMPORT_RE = re.compile(r"^import\s+(.+)$", re.M)
SELFDECL_RE = re.compile(r"hollow|amputat|截肢|待证明|TODO|unverified", re.I)

out = {"roots": {}, "mathlib": {}, "summary": {}}

# ---- 2. mathlib / dependency availability -----------------------------------
def find_mathlib():
    """Targeted existence checks only (never walk the whole user profile)."""
    probe = [
        r"C:\Users\一梦\.elan\toolchains",
        r"C:\Users\一梦\mathlib4",
        r"D:\mathlib4",
        r"C:\Users\一梦\AppData\Local\Mathlib",
        r"C:\Users\一梦\.mathlib4",
    ]
    name_hits = []
    for c in probe:
        if os.path.isdir(c):
            try:
                for name in os.listdir(c):
                    if "mathlib" in name.lower():
                        name_hits.append(os.path.join(c, name))
            except OSError:
                pass
        elif os.path.exists(c):
            name_hits.append(c + " [exists but not a dir]")

    # toolchains that are actually installed (mathlib ships inside one of these)
    toolchains = []
    troot = r"C:\Users\一梦\.elan\toolchains"
    if os.path.isdir(troot):
        for name in os.listdir(troot):
            lib = os.path.join(troot, name, "lib")
            has_mathlib = os.path.isdir(os.path.join(lib, "Mathlib")) if os.path.isdir(lib) else False
            toolchains.append({"toolchain": name, "has_Mathlib_lib": has_mathlib})

    # any prebuilt lake artefacts inside our own roots?
    olean_dirs = []
    for root, dirs, files in os.walk(r"C:\mwtmp\gh\slim"):
        if os.path.basename(root) == "Mathlib" and "Mathlib.olean" in files:
            olean_dirs.append(root)
            break
        if root[len(r"C:\mwtmp\gh\slim"):].count(os.sep) > 3:
            dirs[:] = []

    return {"name_hits": name_hits, "installed_toolchains": toolchains,
            "prebuilt_mathlib_oleans": olean_dirs[:3]}

out["mathlib"] = find_mathlib()

# ---- 1 & 3 & 4. per-root scan ----------------------------------------------
for root, read_content in ROOTS:
    if not os.path.isdir(root):
        out["roots"][root] = {"exists": False}
        continue

    lakefiles = []
    toolchains = []
    lean_files = 0
    import_counter = {}
    stats = {"decls": 0, "sorry": 0, "admit": 0, "axiom_or_opaque": 0,
             "native_decide": 0, "selflabel_flag": 0}
    files_with_decl = 0
    samples = []

    for dirpath, dirnames, filenames in os.walk(root):
        # don't descend into build artefacts / vcs
        dirnames[:] = [d for d in dirnames
                       if d not in (".git", "_lake", ".lake", "node_modules", "__pycache__", ".venv")]
        for fn in filenames:
            low = fn.lower()
            if low.startswith("lakefile"):
                lakefiles.append(os.path.join(dirpath, fn))
            elif low == "lean-toolchain":
                toolchains.append(os.path.join(dirpath, fn))
            elif fn.endswith(".lean"):
                lean_files += 1
                if not read_content:
                    continue
                p = os.path.join(dirpath, fn)
                try:
                    with open(p, "r", encoding="utf-8", errors="replace") as fh:
                        txt = fh.read()
                except OSError:
                    continue
                for m in IMPORT_RE.finditer(txt):
                    for mod in m.group(1).split():
                        if mod.startswith(("Lean", "Init")):
                            key = mod.split(".")[0] + ".*"
                        else:
                            key = mod.split(".")[0]
                        import_counter[key] = import_counter.get(key, 0) + 1
                nd = len(DECL_RE.findall(txt))
                stats["decls"] += nd
                if nd:
                    files_with_decl += 1
                stats["sorry"] += len(SORRY_RE.findall(txt))
                stats["admit"] += len(ADMIT_RE.findall(txt))
                stats["axiom_or_opaque"] += len(AXIOM_RE.findall(txt))
                stats["native_decide"] += len(NATIVE_RE.findall(txt))
                if SELFDECL_RE.search(txt):
                    stats["selflabel_flag"] += 1
                # keep a deterministic-ish small sample of large files
                if len(samples) < 60 and nd >= 5:
                    samples.append({"path": p.replace(root + os.sep, ""),
                                    "decls": nd,
                                    "sorry": len(SORRY_RE.findall(txt)),
                                    "bytes": len(txt)})

    out["roots"][root] = {
        "exists": True,
        "read_content": read_content,
        "lakefiles": lakefiles[:12],
        "lakefile_count": len(lakefiles),
        "lean_toolchain_files": toolchains[:12],
        "lean_toolchain_count": len(toolchains),
        "lean_files": lean_files,
        "files_with_declarations": files_with_decl if read_content else None,
        "imports_top": sorted(import_counter.items(), key=lambda kv: -kv[1])[:15] if read_content else None,
        "markers": stats if read_content else None,
        "sample_files": samples[:15],
    }

json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "leanbase_scan.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

# console digest
for root, d in out["roots"].items():
    if not d.get("exists"):
        print("MISSING", root)
        continue
    print("==", root)
    print("   lakefiles=%d  toolchains=%d  .lean=%d  read_content=%s"
          % (d["lakefile_count"], d["lean_toolchain_count"], d["lean_files"], d["read_content"]))
    if d["read_content"]:
        print("   markers:", d["markers"])
        print("   imports:", d["imports_top"][:8])
print("mathlib:", out["mathlib"])
