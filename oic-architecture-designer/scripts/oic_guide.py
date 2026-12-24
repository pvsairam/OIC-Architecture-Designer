#!/usr/bin/env python3
"""oic_guide.py MODEL.json -o guide.md [--requirements R.json] [--mapping SPEC.json] [--diagram diagram.html] [--json bundle.json]"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from oic_iar.guide import generate  # noqa: E402
from oic_iar.mapping import verify  # noqa: E402
from oic_iar.schemas import ValidationFailed  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("model"); ap.add_argument("-o", "--output", required=True)
ap.add_argument("--requirements"); ap.add_argument("--mapping"); ap.add_argument("--diagram"); ap.add_argument("--json")
a = ap.parse_args()
L = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf8"))
try:
    spec = L(a.mapping) if a.mapping else None
    md, bundle = generate(L(a.model), L(a.requirements) if a.requirements else None, spec, verify(spec) if spec else None, diagram=a.diagram)
except ValidationFailed as e:
    print("error:", e, file=sys.stderr); [print("  ", m, file=sys.stderr) for m in e.errors[:15]]; sys.exit(2)
pathlib.Path(a.output).write_text(md, encoding="utf8", newline="\n")
if a.json: pathlib.Path(a.json).write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
print("wrote", a.output, "(review status: %s)" % bundle["review"]["status"], file=sys.stderr)
