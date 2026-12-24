#!/usr/bin/env python3
"""Extract a workflow model JSON from an Oracle Integration .iar archive.

Usage:
  python extract_iar.py ARCHIVE.iar [-o workflow.json] [--html out.html] [--strict] [--timestamp]

Exit codes: 0 ok, 1 usage/extraction failure, 2 model failed validation, 3 --strict and warnings/errors present.
"""
import argparse
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from oic_iar.archive import ArchiveError  # noqa: E402
from oic_iar.extract import extract, ExtractError  # noqa: E402
from oic_iar.validate import validate_model  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("archive")
    ap.add_argument("-o", "--output", help="write model JSON here (default: stdout)")
    ap.add_argument("--html", help="also render the offline HTML diagram to this path")
    ap.add_argument("--strict", action="store_true", help="exit 3 if any warning/error diagnostics exist")
    ap.add_argument("--timestamp", action="store_true", help="add source.extractedAt (makes output non-deterministic)")
    ap.add_argument("--registry", help="alternative element registry JSON")
    a = ap.parse_args()
    try:
        model = extract(a.archive, a.registry, timestamp=a.timestamp)
    except (ArchiveError, ExtractError) as e:
        print("error:", e, file=sys.stderr)
        return 1
    problems = validate_model(model)
    for p in problems:
        print("validation:", p, file=sys.stderr)
    if problems:
        return 2
    text = json.dumps(model, ensure_ascii=False, indent=2) + "\n"
    if a.output:
        pathlib.Path(a.output).write_text(text, encoding="utf8", newline="\n")
        print("wrote", a.output, file=sys.stderr)
    else:
        sys.stdout.write(text)
    if a.html:
        tmp = a.output or (a.html + ".json")
        if not a.output:
            pathlib.Path(tmp).write_text(text, encoding="utf8", newline="\n")
        subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("build_html.py")), tmp, a.html], check=True)
        if not a.output:
            pathlib.Path(tmp).unlink()
    warn = [d for d in model.get("diagnostics", []) if d["level"] in ("warning", "error")]
    for d in warn:
        print("%s: %s" % (d["level"], d["message"]), file=sys.stderr)
    return 3 if (a.strict and warn) else 0


if __name__ == "__main__":
    sys.exit(main())
