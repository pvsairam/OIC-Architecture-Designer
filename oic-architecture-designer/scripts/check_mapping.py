#!/usr/bin/env python3
"""check_mapping.py MAPPING_SPEC.json  -> verification report (schema validation is mandatory)."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from oic_iar.mapping import verify  # noqa: E402
from oic_iar.schemas import ValidationFailed  # noqa: E402
try:
    r = verify(json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf8")))
except ValidationFailed as e:
    print("error:", e, file=sys.stderr); [print("  ", m, file=sys.stderr) for m in e.errors[:15]]; sys.exit(2)
print(json.dumps(r, indent=2)); sys.exit(1 if r["status"] == "errors" else 0)
