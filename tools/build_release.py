#!/usr/bin/env python3
"""Build the v<VERSION> distribution packages from the ONE canonical skill folder.

  python tools/build_release.py [--out dist] [--denylist private/denylist.json]

Packages (deterministic zips):
  claude-ai    skill folder at the zip root (Claude.ai / Claude Desktop upload)
  chatgpt      identical content to claude-ai (ChatGPT Skills upload)
  claude-code  local plugin marketplace  (.claude-plugin/marketplace.json + plugins/<name>/{.claude-plugin/plugin.json, skills/<name>})
  codex        .agents/skills/<name>/ (+ agents/openai.yaml overlay)
  source       repository sources for GitHub (no private/, no dist/)
Every package must contain byte-identical canonical files; only the wrapper files in OVERLAYS differ.
"""
import argparse, datetime, hashlib, json, pathlib, re, shutil, subprocess, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILL = ROOT / "oic-architecture-designer"
NAME = "oic-architecture-designer"
VERSION = (ROOT / "VERSION").read_text().strip()
EXCLUDE_DIRS = {"tests", "__pycache__", ".pytest_cache"}
ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}   # claude.ai / Skills API allowlist
FIXED_TIME = (2026, 12, 24, 0, 0, 0)


def skill_files():
    out = []
    for p in sorted(SKILL.rglob("*")):
        if p.is_file():
            rel = p.relative_to(SKILL)
            if EXCLUDE_DIRS & set(rel.parts) or p.suffix == ".pyc":
                continue
            out.append(rel.as_posix())
    return out


def validate_skill():
    """Checks derived from the Agent Skills spec and Anthropic/OpenAI documentation (see docs/VALIDATION_REPORT.md)."""
    errs = []
    text = (SKILL / "SKILL.md").read_text(encoding="utf8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m: return ["SKILL.md has no frontmatter on line 1"]
    fm = m.group(1)
    keys = re.findall(r"^([A-Za-z_-]+):", fm, re.M)
    top = [k for k in keys if not re.match(r"\s", k)]
    bad = [k for k in set(top) if k not in ALLOWED_KEYS | {"version", "product"}]      # version/product are nested under metadata
    for k in ("name", "description"):
        if k not in keys: errs.append("missing %s" % k)
    name = re.search(r"^name: (.+)$", fm, re.M).group(1).strip()
    desc = re.search(r"^description: (.+)$", fm, re.M).group(1).strip()
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64: errs.append("invalid name %r" % name)
    if "anthropic" in name or "claude" in name: errs.append("name contains a reserved word")
    if name != SKILL.name: errs.append("name %r does not match folder %r" % (name, SKILL.name))
    if not 1 <= len(desc) <= 1024: errs.append("description length %d" % len(desc))
    if re.search(r"<[^>]+>", desc) or re.search(r"<[^>]+>", name): errs.append("XML tags in name/description")
    comp = re.search(r"^compatibility: (.+)$", fm, re.M)
    if comp and len(comp.group(1)) > 500: errs.append("compatibility > 500 chars")
    for k in set(re.findall(r"^([a-z-]+):", fm, re.M)):
        if k not in ALLOWED_KEYS and k not in ("version", "product"): errs.append("frontmatter key %r not accepted by claude.ai uploads" % k)
    ver = re.search(r'^\s+version: "?([^"\n]+)"?$', fm, re.M)
    if not ver or ver.group(1) != VERSION: errs.append("metadata.version %r != VERSION %r" % (ver and ver.group(1), VERSION))
    n = len(text.splitlines())
    if n > 500: errs.append("SKILL.md has %d lines (>500)" % n)
    for ref in set(re.findall(r"`((?:references|scripts|schemas|assets)/[A-Za-z0-9_./*-]+)`", text)):
        if "*" in ref: continue
        if not (SKILL / ref).exists(): errs.append("SKILL.md references missing file %s" % ref)
    return errs


def write_zip(path, entries):
    """entries: list of (arcname, bytes or Path, executable?)"""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for arc, data, exe in sorted(entries, key=lambda e: e[0]):
            zi = zipfile.ZipInfo(arc, FIXED_TIME)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = (0o755 if exe else 0o644) << 16
            z.writestr(zi, data.read_bytes() if isinstance(data, pathlib.Path) else data)


def section(md, heading):
    m = re.search(r"^## %s\n(.*?)(?=^## |\Z)" % re.escape(heading), md, re.S | re.M)
    return m.group(0) if m else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "dist")); ap.add_argument("--denylist")
    a = ap.parse_args()
    errs = validate_skill()
    lock = json.loads((ROOT / "packaging" / "design-lock.json").read_text())["files"]
    for f, h in lock.items():
        if hashlib.sha256((SKILL / f).read_bytes()).hexdigest() != h: errs.append("approved visual design changed: %s" % f)
    if errs:
        print("skill validation failed:\n  " + "\n  ".join(errs)); return 1
    out = pathlib.Path(a.out) / ("v" + VERSION)
    if out.exists(): shutil.rmtree(out)
    out.mkdir(parents=True)
    files = skill_files()
    canon = [(f"{NAME}/{f}", SKILL / f, f.startswith("scripts/") and f.endswith(".py")) for f in files]
    install = (ROOT / "docs" / "INSTALL.md").read_text(encoding="utf8")
    head = install.split("## Claude (claude.ai")[0]
    pk = {}
    # claude-ai / chatgpt: skill folder is the zip root
    for plat in ("claude-ai", "chatgpt"):
        pk[plat] = canon
    # claude-code: local marketplace + plugin
    cc = [(f"plugins/{NAME}/skills/{c[0]}", c[1], c[2]) for c in canon]
    cc.append((f"plugins/{NAME}/.claude-plugin/plugin.json", ROOT / "packaging/claude-code/plugin.json", False))
    cc.append((f"plugins/{NAME}/README.md", ROOT / "packaging/claude-code/README.md", False))
    cc.append((".claude-plugin/marketplace.json", ROOT / "packaging/claude-code/marketplace.json", False))
    cc.append(("INSTALL.md", (head + section(install, "Claude Code") + section(install, "Checksums")).encode(), False))
    pk["claude-code"] = cc
    # codex
    cx = [(f".agents/skills/{c[0]}", c[1], c[2]) for c in canon]
    cx.append((f".agents/skills/{NAME}/agents/openai.yaml", ROOT / "packaging/codex/openai.yaml", False))
    cx.append(("INSTALL.md", (head + section(install, "Codex (CLI, IDE, ChatGPT desktop app)") + section(install, "Checksums")).encode(), False))
    pk["codex"] = cx
    names = {}
    for plat, entries in pk.items():
        arc = f"{NAME}-v{VERSION}-{plat}.zip"
        write_zip(out / arc, entries); names[plat] = arc
    # source
    src = []
    skip = {"private", "dist", ".git", "__pycache__"}
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if p.is_file() and not (skip & set(rel.parts)) and not rel.parts[0].startswith("dist") and p.suffix != ".pyc" and not p.name.endswith(".iar"):
            src.append((f"{NAME}-v{VERSION}/{rel.as_posix()}", p, rel.suffix == ".py"))
    write_zip(out / f"{NAME}-v{VERSION}-source.zip", src); names["source"] = f"{NAME}-v{VERSION}-source.zip"
    # loose docs
    for f in ("INSTALL.md", "USAGE.md", "TROUBLESHOOTING.md"):
        shutil.copy(ROOT / "docs" / f, out / f)
    for f in ("CHANGELOG.md", "LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy(ROOT / f, out / f)
    shutil.copy(SKILL / "references" / "limitations.md", out / "LIMITATIONS.md")
    if (ROOT / "docs" / "VALIDATION_REPORT.md").exists(): shutil.copy(ROOT / "docs" / "VALIDATION_REPORT.md", out / "VALIDATION_REPORT.md")
    # manifest + checksums
    sums, manifest = [], {"name": NAME, "version": VERSION, "built": datetime.date(2026, 12, 24).isoformat(), "packages": {}, "canonicalFiles": len(files)}
    for z in sorted(out.glob("*.zip")):
        h = hashlib.sha256(z.read_bytes()).hexdigest(); sums.append("%s  %s" % (h, z.name))
        with zipfile.ZipFile(z) as zf: manifest["packages"][z.name] = {"sha256": h, "bytes": z.stat().st_size, "files": len(zf.namelist())}
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    (out / "release-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("built", out)
    for n, v in manifest["packages"].items(): print("  %-52s %8d bytes  %4d files" % (n, v["bytes"], v["files"]))
    # public-release scan of every package (extracted)
    bad = 0
    for z in sorted(out.glob("*.zip")):
        with tempfile.TemporaryDirectory() as d:
            zipfile.ZipFile(z).extractall(d)
            cmd = [sys.executable, "-I", str(SKILL / "scripts" / "check_public_release.py"), d] + (["--denylist", a.denylist] if a.denylist else [])
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            print("  scan %-52s %s" % (z.name, r.stderr.strip()))
            if r.returncode: bad += 1; print(r.stdout)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
