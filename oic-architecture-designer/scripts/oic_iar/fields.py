"""Field catalogs from real metadata (XSD/WSDL schema, sample JSON/XML, CSV header). Nothing is inferred beyond the input."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET

from .xmlsafe import parse_xml, local

XS = "{http://www.w3.org/2001/XMLSchema}"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def from_json_sample(data: bytes, file: str = "") -> dict:
    doc = json.loads(data.decode("utf8"))
    fields: dict[str, dict] = {}

    def t(v):
        return {bool: "boolean", int: "integer", float: "number", str: "string", type(None): "null"}.get(type(v), "unknown")

    def walk(v, path, rep=False):
        if isinstance(v, dict):
            for k, x in v.items():
                p = path + "/" + k
                if isinstance(x, (dict, list)):
                    fields.setdefault(p, {"path": p, "type": "object" if isinstance(x, dict) else "array", "required": False, "repeating": isinstance(x, list), "inferred": True})
                walk(x, p, rep)
        elif isinstance(v, list):
            for x in v:
                walk(x, path, True)
        else:
            f = fields.setdefault(path, {"path": path, "type": t(v), "required": False, "repeating": rep, "inferred": True})
            if f["type"] == "null" and t(v) != "null": f["type"] = t(v)
    walk(doc, "")
    return {"origin": {"kind": "sampleJson", "file": file, "sha256": _sha(data)}, "fields": sorted(fields.values(), key=lambda f: f["path"])}


def from_csv_header(data: bytes, file: str = "", delimiter: str | None = None) -> dict:
    txt = data.decode("utf-8-sig")
    first = txt.splitlines()[0] if txt.strip() else ""
    delim = delimiter or max(",;|\t", key=first.count)
    cols = next(csv.reader(io.StringIO(first), delimiter=delim), [])
    return {"origin": {"kind": "csvHeader", "file": file, "sha256": _sha(data)},
            "fields": [{"path": "/" + c.strip(), "type": "string", "required": False, "repeating": False, "inferred": True} for c in cols if c.strip()]}


def from_xml_sample(data: bytes, file: str = "") -> dict:
    root = parse_xml(data, file or "sample.xml")
    fields: dict[str, dict] = {}

    def walk(el, path):
        for a in el.attrib: fields.setdefault(path + "/@" + local(a), {"path": path + "/@" + local(a), "type": "string", "required": False, "repeating": False, "inferred": True})
        seen: dict[str, int] = {}
        for c in el:
            seen[local(c.tag)] = seen.get(local(c.tag), 0) + 1
        for c in el:
            p = path + "/" + local(c.tag)
            leaf = len(c) == 0
            f = fields.setdefault(p, {"path": p, "type": "string" if leaf else "object", "required": False, "repeating": False, "inferred": True})
            if seen[local(c.tag)] > 1: f["repeating"] = True
            walk(c, p)
    walk(root, "/" + local(root.tag))
    return {"origin": {"kind": "sampleXml", "file": file, "sha256": _sha(data)}, "fields": sorted(fields.values(), key=lambda f: f["path"])}


def from_xsd(data: bytes, file: str = "", root_element: str | None = None) -> dict:
    """Walk global elements, named complex types and sequences. Unsupported constructs raise (no silent gaps)."""
    root = parse_xml(data, file or "schema.xsd")
    if root.tag != XS + "schema":
        raise ValueError("not an XSD document (root is %s)" % local(root.tag))
    elements = {e.get("name"): e for e in root if e.tag == XS + "element"}
    ctypes = {e.get("name"): e for e in root if e.tag == XS + "complexType"}
    fields: dict[str, dict] = {}
    unsupported = set()

    def tname(t):
        return (t or "").split(":")[-1]

    def visit_type(ct, path, depth):
        if depth > 12: return
        for ch in ct:
            if ch.tag in (XS + "sequence", XS + "all", XS + "choice"):
                visit_type(ch, path, depth)
            elif ch.tag == XS + "element":
                visit_el(ch, path, depth + 1, choice=ct.tag == XS + "choice")
            elif ch.tag == XS + "attribute":
                p = path + "/@" + (ch.get("name") or ch.get("ref", "?"))
                fields[p] = {"path": p, "type": tname(ch.get("type")) or "string", "required": ch.get("use") == "required", "repeating": False}
            elif ch.tag in (XS + "annotation",):
                pass
            else:
                unsupported.add(local(ch.tag))

    def visit_el(el, path, depth, choice=False):
        name = el.get("name") or tname(el.get("ref"))
        ref = el.get("ref")
        if ref and ref.split(":")[-1] in elements and not el.get("name"):
            el2 = elements[ref.split(":")[-1]]
            return visit_el(el2, path, depth, choice) if el2 is not el else None
        p = path + "/" + name
        mx = el.get("maxOccurs", "1")
        t = tname(el.get("type"))
        inline = next((c for c in el if c.tag == XS + "complexType"), None)
        fields[p] = {"path": p, "type": t or ("object" if inline is not None else "string"), "required": el.get("minOccurs", "1") != "0" and not choice,
                     "repeating": mx == "unbounded" or (mx.isdigit() and int(mx) > 1)}
        if inline is not None:
            fields[p]["type"] = "object"; visit_type(inline, p, depth)
        elif t in ctypes:
            fields[p]["type"] = "object"; visit_type(ctypes[t], p, depth)

    targets = [root_element] if root_element else list(elements)
    for n in targets:
        if n not in elements: raise ValueError("root element %r not found in schema" % n)
        visit_el(elements[n], "", 0)
    if unsupported:
        raise ValueError("unsupported XSD constructs (catalog would be incomplete): %s" % ", ".join(sorted(unsupported)))
    return {"origin": {"kind": "xsd", "file": file, "sha256": _sha(data)}, "fields": sorted(fields.values(), key=lambda f: f["path"])}
