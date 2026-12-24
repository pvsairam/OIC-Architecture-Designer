"""Verify a source-to-target mapping specification against field catalogs built from real metadata."""
from __future__ import annotations

from .schemas import require_valid

_COMPAT = {("integer", "number"), ("integer", "string"), ("number", "string"), ("boolean", "string"), ("string", "string")}
_NUM = {"integer", "int", "long", "short", "decimal", "double", "float", "number"}


def _norm(t: str) -> str:
    t = (t or "").lower()
    return "number" if t in _NUM - {"integer", "int", "long", "short"} else ("integer" if t in {"integer", "int", "long", "short"} else ("boolean" if t in ("bool", "boolean") else ("string" if t in ("string", "date", "datetime", "datetime", "time", "normalizedstring", "token") else t)))


def verify(spec: dict) -> dict:
    require_valid(spec, "mapping.schema.json", "mapping specification")
    cats = spec.get("catalogs", {})
    idx = {n: {f["path"]: f for f in c["fields"]} for n, c in cats.items()}
    issues, verified, unverified = [], 0, 0

    def look(ref, side, mid):
        c = idx.get(ref["catalog"])
        if c is None:
            issues.append({"mapping": mid, "severity": "warning", "code": "no-catalog", "message": "%s catalog %r not provided: this mapping is UNVERIFIED" % (side, ref["catalog"])})
            return None
        f = c.get(ref["path"])
        if f is None:
            issues.append({"mapping": mid, "severity": "error", "code": "unknown-field", "message": "%s field %s does not exist in catalog %s" % (side, ref["path"], ref["catalog"])})
        return f

    mapped_targets = set()
    for m in spec["mappings"]:
        s, t = look(m["source"], "source", m["id"]), look(m["target"], "target", m["id"])
        mapped_targets.add((m["target"]["catalog"], m["target"]["path"]))
        if s is None or t is None:
            unverified += 1; continue
        verified += 1
        if s.get("inferred") or t.get("inferred"):
            issues.append({"mapping": m["id"], "severity": "info", "code": "inferred-type", "message": "a field type was inferred from a sample, not a schema"})
        if m.get("rule", "direct") == "direct":
            a, b = _norm(s["type"]), _norm(t["type"])
            if a != b and (a, b) not in _COMPAT and "object" not in (a, b):
                issues.append({"mapping": m["id"], "severity": "warning", "code": "type-mismatch", "message": "direct mapping %s -> %s needs an explicit conversion" % (s["type"], t["type"])})
            if s.get("repeating") != t.get("repeating"):
                issues.append({"mapping": m["id"], "severity": "warning", "code": "cardinality", "message": "repeating mismatch (source repeating=%s, target repeating=%s): a loop or aggregation is needed" % (bool(s.get("repeating")), bool(t.get("repeating")))})
    for c in spec.get("constants", []):
        mapped_targets.add((c["target"]["catalog"], c["target"]["path"]))
        look(c["target"], "target", "constant")
    missing = []
    for name, c in cats.items():
        tgt_names = {m["target"]["catalog"] for m in spec["mappings"]} | {k["target"]["catalog"] for k in spec.get("constants", [])}
        if name not in tgt_names:
            continue
        for f in c["fields"]:
            if f.get("required") and (name, f["path"]) not in mapped_targets:
                missing.append("%s%s" % (name, f["path"]))
    for x in missing:
        issues.append({"mapping": None, "severity": "warning", "code": "required-target-unmapped", "message": "required target field %s has no mapping" % x})
    sev = {i["severity"] for i in issues}
    return {"status": "errors" if "error" in sev else ("warnings" if "warning" in sev else "ok"),
            "counts": {"mappings": len(spec["mappings"]), "verified": verified, "unverified": unverified},
            "issues": issues,
            "note": "Verification checks field existence, type compatibility and cardinality against the supplied catalogs only; it does not check business rules or transformation logic."}
