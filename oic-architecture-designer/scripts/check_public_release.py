#!/usr/bin/env python3
# release-scan: allow-secret-markers
"""check_public_release.py [ROOT] [--denylist private/denylist.json]

Fails (exit 1) if the tree that would be published contains customer identifiers, archives or secrets.
Scans text files for: denylisted identifiers (by hash), user-home paths, e-mail addresses, IP addresses, OCIDs,
private keys, connection-secret markers; and rejects binary artefacts (.iar/.par/.zip, reference images).
Directories listed in .distignore (default: private/, .git/) are skipped."""
import argparse, fnmatch, hashlib, json, pathlib, re, sys

ap = argparse.ArgumentParser(); ap.add_argument("root", nargs="?", default="."); ap.add_argument("--denylist")
a = ap.parse_args(); root = pathlib.Path(a.root).resolve()
ign = [".git/", "private/", "__pycache__/"]
di = root / ".distignore"
if di.exists(): ign += [l.strip() for l in di.read_text(encoding="utf8").splitlines() if l.strip() and not l.startswith("#")]
BIN = {".iar", ".par", ".zip", ".webp"}
PATTERNS = {
    "user-home path": re.compile(r"(?i)(?:[a-z]:[\\/]+users[\\/]+|/home/|/users/)[a-z0-9._-]+[\\/]"),
    "email address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.(?!png|jpg|jpeg|svg|webp|gif)[A-Za-z]{2,}\b"),
    "ip address": re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?![\d.])"),
    "OCID": re.compile(r"ocid1\.[a-z0-9_]+\.oc\d\.[a-z0-9-]*\.[a-z0-9]{20,}"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "connection secret marker": re.compile(r"csfkey|csfMap|WalletPassword|PGPPRIVATEKEY", re.I),
}
ALLOW_EMAIL = {"noreply@anthropic.com"}          # plus GitHub noreply identities (user@users.noreply.github.com), see below
deny = set()
if a.denylist: deny = set(json.loads(pathlib.Path(a.denylist).read_text())["hashes"])
problems = []
def skipped(rel): return any(rel.startswith(i) or ("/" + i) in ("/" + rel) for i in ign if i.endswith("/")) or any(fnmatch.fnmatch(rel, i) for i in ign if not i.endswith("/"))
for f in sorted(root.rglob("*")):
    if not f.is_file(): continue
    rel = f.relative_to(root).as_posix()
    if skipped(rel): continue
    if f.suffix.lower() in BIN: problems.append((rel, "binary artefact not allowed in public tree")); continue
    try: txt = f.read_text(encoding="utf8")
    except UnicodeDecodeError:
        if f.suffix.lower() in {".woff2", ".png"}: continue
        problems.append((rel, "unreadable binary file")); continue
    if f.name.endswith(".html") and "base64," in txt:   # strip embedded font payloads before scanning
        txt = re.sub(r"base64,[A-Za-z0-9+/=]{200,}", "base64,<data>", txt)
    allow_markers = "release-scan: allow-secret-markers" in txt[:600]      # files that implement/test the secret guards
    for label, rx in PATTERNS.items():
        if allow_markers and label == "connection secret marker": continue
        for m in rx.finditer(txt):
            if label == "email address" and (m.group(0) in ALLOW_EMAIL or m.group(0).endswith("@users.noreply")): continue
            problems.append((rel, "%s: %s" % (label, m.group(0)[:60])))
    if deny:
        cand = {t.strip("_") for rx in (r"[A-Za-z0-9_]{5,}", r"[A-Za-z0-9]{5,}", r"[A-Za-z_]{5,}") for t in re.findall(rx, txt)}
        for w in cand:
            if hashlib.sha256(w.lower().encode()).hexdigest() in deny:
                problems.append((rel, "denylisted identifier (hash match): %s..." % w[:3]))
        for w in set(re.findall(r"[0-9a-f]{64}", txt)):
            if w in deny: problems.append((rel, "denylisted archive hash"))
for rel, why in problems: print("%s: %s" % (rel, why))
print("%d problem(s)" % len(problems), file=sys.stderr)
sys.exit(1 if problems else 0)
