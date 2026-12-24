#!/usr/bin/env python3
"""scan_git_history.py [--repo .] [--denylist private/denylist.json]

Scans the WHOLE git history (every commit of every branch and tag): file contents, file names, author/committer
identities and commit messages. Fails (exit 1) on archives, binaries other than allowed images/fonts, user-home paths,
e-mail addresses (other than noreply addresses), IP addresses, OCIDs, private keys, connection-secret markers and
denylisted identifiers. Reuses the patterns of check_public_release.py."""
import argparse, hashlib, json, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "oic-architecture-designer" / "scripts"))
import importlib.util
spec = importlib.util.spec_from_file_location("cpr", ROOT / "oic-architecture-designer" / "scripts" / "check_public_release.py")
src = (ROOT / "oic-architecture-designer" / "scripts" / "check_public_release.py").read_text(encoding="utf8")
PAT_SRC = src[src.index("PATTERNS = {"): src.index("ALLOW_EMAIL")]
ns = {"re": re}; exec(PAT_SRC, ns); PATTERNS = ns["PATTERNS"]
ALLOW_EMAIL = lambda e: e.endswith("@users.noreply.github.com") or e == "noreply@anthropic.com"
BIN_OK = {".png", ".woff2"}
BIN_BAD = {".iar", ".par", ".zip", ".webp", ".jar", ".p12", ".jks", ".pem", ".key"}


def git(repo, *args, text=True):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=text, encoding="utf8" if text else None, errors="replace" if text else None).stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--repo", default=str(ROOT)); ap.add_argument("--denylist")
    a = ap.parse_args(); repo = pathlib.Path(a.repo)
    deny = set(json.loads(pathlib.Path(a.denylist).read_text())["hashes"]) if a.denylist else set()
    problems, seen = [], set()
    commits = git(repo, "rev-list", "--all").split()
    if not commits:
        print("no commits"); return 1
    for c in commits:
        meta = git(repo, "show", "-s", "--format=%an|%ae|%cn|%ce|%B", c)
        for e in re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z.]{2,}", meta):
            if not ALLOW_EMAIL(e): problems.append((c[:8], "commit metadata", "email " + e))
        for label, rx in PATTERNS.items():
            if label != "email address" and rx.search(meta): problems.append((c[:8], "commit metadata", label))
        for line in git(repo, "ls-tree", "-r", "-z", "--format=%(objectname) %(path)", c).split("\0"):
            if not line: continue
            oid, path = line.split(" ", 1)
            if (oid, path) in seen: continue
            seen.add((oid, path)); suf = pathlib.PurePosixPath(path).suffix.lower()
            if suf in BIN_BAD: problems.append((c[:8], path, "forbidden binary type")); continue
            if re.search(r"(^|/)(private|dist)/", path): problems.append((c[:8], path, "private/dist path in history")); continue
            if suf in BIN_OK: continue
            blob = git(repo, "cat-file", "-p", oid, text=False)
            try: txt = blob.decode("utf8")
            except UnicodeDecodeError: problems.append((c[:8], path, "unreadable binary")); continue
            if "release-scan: allow-secret-markers" in txt[:600]: allow = True
            else: allow = False
            if path.endswith(".html") and "base64," in txt: txt = re.sub(r"base64,[A-Za-z0-9+/=]{200,}", "base64,<data>", txt)
            for label, rx in PATTERNS.items():
                if allow and label == "connection secret marker": continue
                for m in rx.finditer(txt):
                    if label == "email address" and (ALLOW_EMAIL(m.group(0)) or m.group(0).endswith("@users.noreply")): continue
                    problems.append((c[:8], path, "%s: %s" % (label, m.group(0)[:50])))
            if deny:
                cand = {t.strip("_") for rx in (r"[A-Za-z0-9_]{5,}", r"[A-Za-z0-9]{5,}", r"[A-Za-z_]{5,}") for t in re.findall(rx, txt)}
                if any(hashlib.sha256(w.lower().encode()).hexdigest() in deny for w in cand): problems.append((c[:8], path, "denylisted identifier"))
    for p in sorted(set(problems)): print("%s  %s: %s" % p)
    print("%d commit(s), %d unique file version(s) scanned, %d problem(s)" % (len(commits), len(seen), len(set(problems))), file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
