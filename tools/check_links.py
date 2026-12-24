#!/usr/bin/env python3
"""Check the links in the repository's Markdown files.

  python tools/check_links.py            relative links, images and #anchors (offline, used by the tests)
  python tools/check_links.py --external also request every http(s) link once (needs network)

Release download URLs for the version in VERSION are reported as 'pending' when that release is not published yet.
Standard library only."""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKIP_DIRS = {"dist", ".git", "node_modules", "__pycache__"}
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_SRC = re.compile(r"""(?:src|href)=["']([^"']+)["']""")


def md_files():
    for p in sorted(ROOT.rglob("*.md")):
        if not (set(p.relative_to(ROOT).parts) & SKIP_DIRS):
            yield p


def slug(h: str) -> str:
    h = re.sub(r"`|\*|\[|\]|\(.*?\)", "", h.strip().lower())
    h = re.sub(r"[^\w\- ]", "", h)
    return h.replace(" ", "-")


def anchors(p: pathlib.Path) -> set[str]:
    out, seen = set(), {}
    in_code = False
    for line in p.read_text(encoding="utf8").splitlines():
        if line.startswith("```"):
            in_code = not in_code
        if in_code:
            continue
        m = re.match(r"#{1,6}\s+(.*)", line)
        if m:
            s = slug(m.group(1)); n = seen.get(s, 0); seen[s] = n + 1
            out.add(s if n == 0 else "%s-%d" % (s, n))
    return out


def links(p: pathlib.Path):
    text = p.read_text(encoding="utf8")
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", "", text)
    for m in LINK.finditer(text):
        yield m.group(1)
    for m in HTML_SRC.finditer(text):
        yield m.group(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--external", action="store_true")
    a = ap.parse_args()
    version = (ROOT / "VERSION").read_text().strip()
    bad, pending, external, n = [], [], {}, 0
    cache = {}
    for p in md_files():
        for target in links(p):
            n += 1
            if target.startswith(("mailto:", "data:")):
                continue
            if target.startswith(("http://", "https://")):
                external.setdefault(target.split("#")[0], p)
                continue
            path, _, frag = target.partition("#")
            dest = p if not path else (p.parent / path.split("?")[0]).resolve()
            if not dest.exists():
                bad.append((p.relative_to(ROOT), target, "missing file"))
                continue
            if frag and dest.suffix == ".md":
                if dest not in cache:
                    cache[dest] = anchors(dest)
                if frag.lower() not in cache[dest]:
                    bad.append((p.relative_to(ROOT), target, "missing anchor"))
    if a.external:
        for url, src in sorted(external.items()):
            if "/releases/download/v%s/" % version in url:
                pending.append(url); continue
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "link-check"}, method="GET")
                with urllib.request.urlopen(req, timeout=20) as r:
                    code = r.status
            except urllib.error.HTTPError as e:
                code = e.code
            except Exception as e:  # noqa: BLE001
                code = str(e)[:60]
            if code != 200:
                if "/releases/tag/v%s" % version in url or "/releases/download/" in url and code == 404:
                    pending.append(url)
                else:
                    bad.append((src.relative_to(ROOT), url, "HTTP %s" % code))
            time.sleep(0.3)
    print("checked %d links in %d files (%d external URLs%s)" % (n, len(list(md_files())), len(external), ", requested" if a.external else ", not requested"))
    for u in sorted(set(pending)):
        print("pending until the release is published:", u)
    for f, t, why in bad:
        print("BROKEN: %s -> %s (%s)" % (f, t, why))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
