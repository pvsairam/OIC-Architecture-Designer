#!/usr/bin/env python3
"""Clean-environment tests for the built packages.

  python tools/test_release.py [--dist dist/v0.1.0-beta] [--json results.json]

For every package: extract into an empty temp dir, check structure and that every skill file is byte-identical to the
canonical folder (only the documented wrapper files may differ), validate frontmatter (claude.ai allow-list, Agent Skills
limits), check 3.10 syntax compatibility, then run the skill in a brand-new virtualenv with NO packages, an isolated HOME,
an empty working directory and network access disabled (selftest --no-network + a full pipeline run).
The source package additionally runs the unit-test suite from the extracted copy."""
import argparse, ast, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_release as B  # noqa: E402

NAME = B.NAME
WRAPPERS = {"claude-code": {f"plugins/{NAME}/.claude-plugin/plugin.json", f"plugins/{NAME}/README.md", ".claude-plugin/marketplace.json", "INSTALL.md"},
            "codex": {f".agents/skills/{NAME}/agents/openai.yaml", "INSTALL.md"}, "claude-ai": set(), "chatgpt": set()}
SKILL_PATH = {"claude-ai": NAME, "chatgpt": NAME, "claude-code": f"plugins/{NAME}/skills/{NAME}", "codex": f".agents/skills/{NAME}"}
results = []


def rec(pkg, name, ok, detail=""):
    results.append({"package": pkg, "check": name, "ok": bool(ok), "detail": str(detail)})
    print("%s  [%s] %s%s" % ("PASS" if ok else "FAIL", pkg, name, (" - " + str(detail)) if detail else ""))
    return ok


def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def run(cmd, cwd, env, timeout=600):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dist", default=str(ROOT / "dist" / ("v" + B.VERSION))); ap.add_argument("--json")
    a = ap.parse_args()
    dist = pathlib.Path(a.dist)
    canon = {f: sha(B.SKILL / f) for f in B.skill_files()}
    for pkg in ("claude-ai", "chatgpt", "claude-code", "codex", "source"):
        z = dist / f"{NAME}-v{B.VERSION}-{pkg}.zip"
        if not rec(pkg, "package exists", z.exists(), z.name): continue
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td); ex = td / "extracted"; ex.mkdir()
            with zipfile.ZipFile(z) as zf:
                bad = zf.testzip(); zf.extractall(ex); names = zf.namelist()
            rec(pkg, "zip integrity", bad is None)
            tops = {n.split("/")[0] for n in names}
            if pkg in ("claude-ai", "chatgpt"):
                rec(pkg, "skill folder is the only zip root entry (Anthropic upload rule)", tops == {NAME}, sorted(tops))
            if pkg == "source":
                root = ex / f"{NAME}-v{B.VERSION}"
                rec(pkg, "no private/dist/archives in source package", not any(p in n for n in names for p in ("private/", "dist/", ".iar", "denylist.json")))
                env = {"PATH": os.environ["PATH"], "HOME": str(td / "home"), "USERPROFILE": str(td / "home"), "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "TEMP": str(td), "TMP": str(td)}
                (td / "home").mkdir()
                venv = td / "venv"; subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
                py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
                r = run([str(py), "-I", "-m", "unittest", "discover", "-s", "oic-architecture-designer/tests"], str(root), env)
                tail = (r.stderr.strip().splitlines() or [""])[-2:]
                rec(pkg, "unit tests pass in a package-free virtualenv", r.returncode == 0, " | ".join(tail))
                continue
            skill = ex / SKILL_PATH[pkg]
            rec(pkg, "SKILL.md at the documented location", (skill / "SKILL.md").exists(), SKILL_PATH[pkg] + "/SKILL.md")
            got = {p.relative_to(skill).as_posix(): sha(p) for p in skill.rglob("*") if p.is_file()}
            extra = set(got) - set(canon) - {w.split(SKILL_PATH[pkg] + "/")[1] for w in WRAPPERS[pkg] if w.startswith(SKILL_PATH[pkg])}
            missing = set(canon) - set(got)
            diff = [f for f in canon if f in got and got[f] != canon[f]]
            rec(pkg, "byte-identical to the canonical skill (one implementation)", not extra and not missing and not diff, "extra=%s missing=%s diff=%s" % (sorted(extra), sorted(missing)[:3], diff[:3]))
            outside = {n for n in names if not n.startswith(SKILL_PATH[pkg] + "/") and n not in WRAPPERS[pkg] and not n.endswith("/")}
            outside = {n for n in outside if not any(n == w or n.startswith(w) for w in WRAPPERS[pkg])}
            rec(pkg, "only documented wrapper files outside the skill folder", not outside, sorted(outside))
            rec(pkg, "no tests/caches/private material shipped", not any(re.search(r"(^|/)(tests|__pycache__|private)(/|$)|\.pyc$|\.iar$|denylist\.json", n) for n in names))
            lock = json.loads((ROOT / "packaging" / "design-lock.json").read_text())["files"]
            drift = [f for f, h in lock.items() if sha(skill / f) != h]
            rec(pkg, "approved visual design is unchanged (design lock)", not drift, drift)
            # frontmatter + syntax
            txt = (skill / "SKILL.md").read_text(encoding="utf8")
            rec(pkg, "SKILL.md <= 500 lines", len(txt.splitlines()) <= 500, len(txt.splitlines()))
            errs = B.validate_skill()
            rec(pkg, "frontmatter valid (claude.ai allow-list, spec limits, version match)", not errs, errs)
            syn = []
            for p in skill.rglob("*.py"):
                try: ast.parse(p.read_text(encoding="utf8"), feature_version=(3, 10))
                except SyntaxError as e: syn.append("%s: %s" % (p.name, e))
            rec(pkg, "all scripts parse with Python 3.10 grammar", not syn, syn)
            # clean-environment execution
            home = td / "home"; home.mkdir(); work = td / "work"; work.mkdir()
            env = {"PATH": os.environ["PATH"], "HOME": str(home), "USERPROFILE": str(home), "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "TEMP": str(td), "TMP": str(td), "PYTHONDONTWRITEBYTECODE": "1"}
            venv = td / "venv"; subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
            py = str(venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
            pk = run([py, "-m", "pip", "list"], str(work), env)
            rec(pkg, "environment has no third-party packages", pk.returncode != 0 or len([l for l in pk.stdout.splitlines()[2:] if l.strip()]) == 0, "fresh venv without pip")
            r = run([py, "-I", str(skill / "scripts" / "selftest.py"), "--no-network"], str(work), env)
            rec(pkg, "selftest passes offline", r.returncode == 0 and "ALL PASSED" in r.stdout, r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:])
            outd = work / "out"
            r = run([py, "-I", str(skill / "scripts" / "oic_pipeline.py"), "requirements", str(skill / "assets/samples/sample-requirements.json"), "-o", str(outd)], str(work), env)
            files = sorted(p.name for p in outd.glob("*")) if outd.exists() else []
            rec(pkg, "pipeline run from an empty working directory", r.returncode == 0 and {"workflow.json", "diagram.html", "guide.md", "review.json", "test-scenarios.json"} <= set(files), r.stderr.strip()[-160:])
            r = run([py, "-I", str(skill / "scripts" / "kb_query.py"), "--id", "adapter.ftp.size"], str(work), env)
            rec(pkg, "knowledge-base query works", r.returncode == 0 and "docs.oracle.com" in r.stdout)
            r = run([py, "-I", str(skill / "scripts" / "oic_review.py"), str(outd / "workflow.json")], str(work), env)
            rec(pkg, "review tool works on generated model", r.returncode == 0 and '"disclaimer"' in r.stdout)
            leaked = [p.name for p in skill.rglob("*") if p.is_file() and p.suffix in {".py", ".md", ".json", ".html", ".yaml"} and re.search(r"[A-Za-z]:\\Users\\|/Users/|/home/[a-z]", p.read_text(encoding="utf8", errors="ignore"))]
            rec(pkg, "no absolute user paths in shipped files", not leaked, leaked)
    if a.json: pathlib.Path(a.json).write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
    bad = [r for r in results if not r["ok"]]
    print("\n%d checks, %d failed" % (len(results), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
