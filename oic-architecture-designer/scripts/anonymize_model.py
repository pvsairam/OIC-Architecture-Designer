#!/usr/bin/env python3
"""anonymize_model.py MODEL.json -o public.json   (pseudonymises customer identifiers; the alias map is never written)"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from oic_iar.anonymize import anonymize  # noqa: E402
from oic_iar.schemas import require_valid  # noqa: E402
ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("model"); ap.add_argument("-o", "--output", required=True); ap.add_argument("--alias", default="DEMO_INTEGRATION")
a = ap.parse_args()
m, _ = anonymize(json.loads(pathlib.Path(a.model).read_text(encoding="utf8")), a.alias)
require_valid(m, "workflow.schema.json", "anonymised model")
pathlib.Path(a.output).write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
