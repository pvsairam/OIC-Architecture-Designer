"""Deterministic pseudonymisation of a workflow model so it can be shared publicly.

Identifiers that come from a customer's archive (project code, connection instance codes, endpoint and action names,
tracking variables, expression text) are replaced by neutral placeholders.  Oracle-generic default action names
(ForEach1, Scope1, Logger1, FTP1, REST2 ...) are kept.
"""
from __future__ import annotations

import copy
import hashlib
import re

_DEFAULT = re.compile(r"^(ForEach|For|Scope|Logger|FTP|REST|SOAP|Switch|While|Parallel|Wait|Notification|Assign|Map|StageFile|Stage)\d+$", re.I)
_GENERIC = {"Return", "Schedule", "Map", "Main", "Otherwise"}


def anonymize(model: dict, project_alias: str = "DEMO_INTEGRATION") -> tuple[dict, dict]:
    """Returns (anonymised copy, mapping original->alias). The mapping must NOT be published."""
    m = copy.deepcopy(model)
    names: dict[str, str] = {}
    counters = {"conn": 0, "ep": 0, "name": 0, "track": 0}

    def alias(orig: str, kind: str) -> str:
        if orig in names:
            return names[orig]
        counters[kind] += 1
        names[orig] = {"conn": "CONNECTION_%s", "ep": "Endpoint%s", "name": "Action%s", "track": "Tracking%s"}[kind] % (chr(64 + counters[kind]) if kind == "conn" and counters[kind] <= 26 else counters[kind])
        return names[orig]

    integ = m["integration"]
    for key in ("identifier", "name"):
        if integ.get(key):
            names[integ[key]] = project_alias
            integ[key] = project_alias
    if m["source"]["type"] == "iar":
        integ.pop("description", None)
    for c in m["connections"]:
        if c.get("instanceCode"): c["instanceCode"] = alias(c["instanceCode"], "conn")
        if c.get("displayName"): c["displayName"] = alias(c["displayName"], "ep")
    for t in integ.get("tracking", []):
        t["name"] = alias(t["name"], "track"); t.pop("expression", None)

    def node(n):
        for f in ("name",):
            if n.get(f) and not _DEFAULT.match(n[f]): n[f] = alias(n[f], "name")
        if n.get("mapTarget"): n["mapTarget"] = alias(n["mapTarget"], "ep")
        lab = n["label"]["text"]
        if lab not in _GENERIC and not _DEFAULT.match(lab):
            n["label"]["text"] = names.get(lab) or alias(lab, "ep" if n["label"]["from"] in ("endpointName", "derived") else "name")
        if n.get("iterator"): n["iterator"] = "$Variable/Path/Record"
        if n.get("description"): del n["description"]
        for k in ("nodes",):
            for c in n.get(k, []): node(c)
        for b in n.get("branches", []):
            b["label"]["text"] = alias(b["label"]["text"], "name") if b["label"]["text"] not in _GENERIC else b["label"]["text"]
            for c in b["nodes"]: node(c)
        for h in n.get("faultHandlers", []):
            for c in h["nodes"]: node(c)
        if "ref" in n.get("provenance", {}): n["provenance"]["ref"] = n["id"]
        n["provenance"].pop("file", None)

    for n in m["flow"]["nodes"]: node(n)
    for c in m["connections"]:
        c.get("provenance", {}).pop("file", None)
    def strip_files(o):                       # archive-internal paths embed the project code
        if isinstance(o, dict):
            o.pop("file", None) if "origin" in o else None
            for v in o.values(): strip_files(v)
        elif isinstance(o, list):
            for v in o: strip_files(v)
    strip_files(m["flow"]); strip_files(m["connections"])
    m["source"].pop("fileName", None); m["source"].pop("sha256", None)
    m["source"]["fileName"] = "example.iar"
    m["source"]["sha256"] = hashlib.sha256(b"example").hexdigest()
    # second pass: replace any remaining original identifier inside free text (diagnostics, tags)
    import json
    blob = json.dumps(m, ensure_ascii=False)
    for orig in sorted(names, key=len, reverse=True):
        if len(orig) >= 3:
            blob = re.sub(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(orig), names[orig], blob)
    m = json.loads(blob)
    m["integration"]["tags"] = [t for t in m["integration"].get("tags", []) if t.lower().startswith(("app:", "style:"))]
    return m, names
