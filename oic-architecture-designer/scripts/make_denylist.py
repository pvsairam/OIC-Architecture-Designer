#!/usr/bin/env python3
"""make_denylist.py ARCHIVE.iar ... -o private/denylist.json

Builds a hashed list of identifiers found in customer archives (so the list itself reveals nothing readable).
Keep the output PRIVATE; check_public_release.py uses it to prove the public tree is clean."""
import argparse, hashlib, json, pathlib, re, sys, zipfile
ap = argparse.ArgumentParser(); ap.add_argument("archives", nargs="+"); ap.add_argument("-o", "--output", required=True)
a = ap.parse_args()
DEFAULT = re.compile(r"^(ForEach|For|Scope|Logger|FTP|REST|SOAP|Switch|While|Parallel|Wait|Notification|Assign|Map|StageFile|Stage)\d+$", re.I)
FIELDS = re.compile(r"<(?:\w+:)?(instanceCode|displayName|projectCode|projectName|code|name|processorName)>([^<]{4,120})</(?:\w+:)?\1>")
toks = set()
for p in a.archives:
    toks.add(hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest())
    stem = re.sub(r"\s*\(\d+\)$", "", pathlib.Path(p).stem).lower()   # file name without the "(1)" suffix
    toks.add(stem); toks.add(re.sub(r"_\d+\.\d+\.\d+$", "", stem))     # ... and without the version suffix
    with zipfile.ZipFile(p) as z:
        for n in z.namelist():
            if n.endswith(".xml") and ("appinstances/" in n or n.endswith("PROJECT-INF/project.xml")):
                t = re.sub(r"<connectionProperties>.*?</connectionProperties>", "", z.read(n).decode("utf8", "replace"), flags=re.S)
                for _, v in FIELDS.findall(t):
                    v = v.strip()
                    if v.lower().startswith(("tracking_var", "application_", "processor_")) or DEFAULT.match(v) or " " in v: continue
                    # keep only distinctive identifiers (underscore, digit or inner capital); plain words are not client-specific
                    if not (re.search(r"[_0-9]", v) or re.search(r"[a-z][A-Z]", v) or (v.isupper() and len(v) > 6)): continue
                    toks.add(v.lower())
out = sorted(hashlib.sha256(t.encode()).hexdigest() for t in toks)
pathlib.Path(a.output).parent.mkdir(parents=True, exist_ok=True)
pathlib.Path(a.output).write_text(json.dumps({"algorithm": "sha256(lowercase token)", "count": len(out), "hashes": out}) + "\n")
print("wrote %d hashes" % len(out), file=sys.stderr)
