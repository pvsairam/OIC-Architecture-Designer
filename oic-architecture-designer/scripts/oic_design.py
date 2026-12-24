#!/usr/bin/env python3
"""Requirements-first workflow.

  oic_design.py check   REQUIREMENTS.json                 -> completeness report + clarification questions
  oic_design.py design  REQUIREMENTS.json -o model.json [--report r.json] [--html d.html]
"""
import argparse, json, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from oic_iar.requirements import analyse  # noqa: E402
from oic_iar.design import design  # noqa: E402
from oic_iar.schemas import ValidationFailed  # noqa: E402


def load(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("requirements")
    d = sub.add_parser("design"); d.add_argument("requirements"); d.add_argument("-o", "--output", required=True)
    d.add_argument("--report"); d.add_argument("--html")
    a = ap.parse_args()
    try:
        req = load(a.requirements)
        if a.cmd == "check":
            print(json.dumps(analyse(req), indent=2, ensure_ascii=False)); return 0
        model, report = design(req)
    except ValidationFailed as e:
        print("error:", e, file=sys.stderr); [print("  ", m, file=sys.stderr) for m in e.errors[:15]]; return 2
    if a.report:
        pathlib.Path(a.report).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    print("status:", report["status"], file=sys.stderr)
    if model is None:
        print(report["message"], file=sys.stderr); return 3
    pathlib.Path(a.output).write_text(json.dumps(model, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    if a.html:
        subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("build_html.py")), a.output, a.html], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
