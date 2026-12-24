"""Model validation: JSON Schema (when `jsonschema` is installed) plus structural invariants."""
from __future__ import annotations

import json
import pathlib

from . import jsonschema_lite as _lite

SCHEMA = pathlib.Path(__file__).resolve().parents[2] / "schemas" / "workflow.schema.json"


def _walk(nodes, fn):
    for n in nodes:
        fn(n)
        _walk(n.get("nodes", []), fn)
        for b in n.get("branches", []):
            _walk(b.get("nodes", []), fn)
        for h in n.get("faultHandlers", []):
            _walk(h.get("nodes", []), fn)


def validate_model(model: dict) -> list[str]:
    """Return a list of problems (empty = valid)."""
    errs: list[str] = []
    errs += ["schema: " + e for e in _lite.validate(model, json.loads(SCHEMA.read_text(encoding="utf8")))]
    if "flow" not in model or "nodes" not in model.get("flow", {}):
        return errs + ["model has no flow.nodes"]

    counts: dict[str, int] = {}
    conns = {c["id"] for c in model.get("connections", [])}

    def bump(i):
        counts[i] = counts.get(i, 0) + 1

    def visit(n):
        bump(n["id"])
        ref = n.get("connectionRef")
        if ref and ref not in conns:
            errs.append("node %s references unknown connection %s" % (n["id"], ref))
        for h in n.get("faultHandlers", []):
            bump(h["id"])
        for b in n.get("branches", []):
            bump(b["id"])

    _walk(model["flow"]["nodes"], visit)
    gfh = model.get("integration", {}).get("globalFaultHandler")
    if gfh:
        bump(gfh["id"])
        _walk(gfh.get("nodes", []), visit)
    errs += ["duplicate id: %s" % i for i, c in counts.items() if c > 1]
    return errs
