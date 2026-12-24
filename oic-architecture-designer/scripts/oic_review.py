#!/usr/bin/env python3
"""oic_review.py MODEL.json [--requirements R.json] [-o review.json]  -> checks + recommendations (schema validation is mandatory)."""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from oic_iar.review import check, recommend  # noqa: E402
from oic_iar.schemas import ValidationFailed  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("model"); ap.add_argument("--requirements"); ap.add_argument("-o", "--output"); ap.add_argument("--fail-on", choices=["error", "warning", "never"], default="error")
a = ap.parse_args()
try:
    model = json.loads(pathlib.Path(a.model).read_text(encoding="utf8"))
    req = json.loads(pathlib.Path(a.requirements).read_text(encoding="utf8")) if a.requirements else None
    rep = check(model, req); rep["recommendations"] = recommend(model, req)
except ValidationFailed as e:
    print("error:", e, file=sys.stderr); [print("  ", m, file=sys.stderr) for m in e.errors[:15]]; sys.exit(2)
txt = json.dumps(rep, indent=2, ensure_ascii=False) + "\n"
(pathlib.Path(a.output).write_text(txt, encoding="utf8", newline="\n") if a.output else sys.stdout.write(txt))
sev = {f["severity"] for f in rep["findings"]}
sys.exit(1 if (a.fail_on == "error" and "error" in sev) or (a.fail_on == "warning" and sev & {"error", "warning"}) else 0)
