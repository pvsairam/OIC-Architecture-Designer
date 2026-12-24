#!/usr/bin/env python3
"""field_catalog.py FILE [--kind xsd|json|xml|csv] [--root ELEMENT] -> catalog JSON (for the mapping specification)."""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from oic_iar import fields  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("file"); ap.add_argument("--kind", choices=["xsd", "json", "xml", "csv"]); ap.add_argument("--root")
a = ap.parse_args()
p = pathlib.Path(a.file); kind = a.kind or {".xsd": "xsd", ".json": "json", ".xml": "xml", ".csv": "csv"}.get(p.suffix.lower())
if not kind: sys.exit("cannot infer kind; pass --kind")
data = p.read_bytes()
try:
    cat = {"xsd": lambda: fields.from_xsd(data, p.name, a.root), "json": lambda: fields.from_json_sample(data, p.name),
           "xml": lambda: fields.from_xml_sample(data, p.name), "csv": lambda: fields.from_csv_header(data, p.name)}[kind]()
except Exception as e:
    sys.exit("error: %s" % e)
print(json.dumps(cat, indent=2))
