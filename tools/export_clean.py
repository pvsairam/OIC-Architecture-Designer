#!/usr/bin/env python3
"""export_clean.py TARGET_DIR [--commit] [--remote URL]

Creates a clean, publishable copy of the project (no private/, dist/, caches, archives) and, with --commit, a brand-new git
repository with ONE commit (history can therefore never contain private material) and a local annotated tag.
Nothing is pushed."""
import argparse, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {"private", "dist", "dist-second", ".git", "__pycache__", ".pytest_cache"}
SKIP_SUFFIX = {".pyc", ".iar", ".par"}
IDENTITY = ("pvsairam", "pvsairam@users.noreply.github.com")
TRAILER = "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("target"); ap.add_argument("--commit", action="store_true"); ap.add_argument("--remote")
    a = ap.parse_args(); t = pathlib.Path(a.target)
    if t.exists() and any(t.iterdir()): sys.exit("target must be empty or absent: %s" % t)
    version = (ROOT / "VERSION").read_text().strip()
    n = 0
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if p.is_file() and not (SKIP_DIRS & set(rel.parts)) and not rel.parts[0].startswith("dist") and p.suffix not in SKIP_SUFFIX:
            (t / rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, t / rel); n += 1
    print("exported %d files to %s" % (n, t))
    if a.commit:
        g = lambda *x: subprocess.run(["git", "-C", str(t), *x], check=True, capture_output=True, text=True).stdout
        g("init", "-b", "main"); g("config", "user.name", IDENTITY[0]); g("config", "user.email", IDENTITY[1]); g("config", "core.autocrlf", "false")
        g("add", "-A")
        msg = ("Initial beta release: OIC Architecture Designer v%s\n\n"
               "Agent Skill that turns business requirements (and, as a secondary mode, existing Oracle Integration .iar archives) into\n"
               "architecture diagrams, implementation guides, test scenarios and a cited review. One canonical skill folder packaged for\n"
               "Claude, Claude Code, Codex and ChatGPT. See README.md and docs/VALIDATION_REPORT.md.\n\n%s\n" % (version, TRAILER))
        g("commit", "-q", "-m", msg)
        g("tag", "-a", "v" + version, "-m", "v%s (pre-release)" % version)
        if a.remote: g("remote", "add", "origin", a.remote)
        print(g("log", "--stat", "--oneline", "-1").splitlines()[0])
        print("tag v%s created locally; NOT pushed" % version)


if __name__ == "__main__":
    main()
