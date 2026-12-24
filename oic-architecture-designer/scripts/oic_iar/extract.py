# release-scan: allow-secret-markers
"""Extract a tool-neutral workflow model (schemas/workflow.schema.json) from an .iar.

Generic by construction: nothing here names a specific integration, adapter,
connection or action. Element semantics come from references/element-registry.json;
resource linkage (application/processor/message-context) is resolved from the
archive itself.  Only identity/structure fields are read - connection
properties in appinstances/*.xml are never accessed.
"""
from __future__ import annotations

import datetime as _dt
import json
import pathlib
import re
from typing import Any

from .archive import IarArchive, open_archive, ArchiveError, Limits
from .xmlsafe import parse_xml, local, children, child, text, descendants, XmlError

REGISTRY_PATH = pathlib.Path(__file__).resolve().parents[2] / "references" / "element-registry.json"
_PROJECT_RE = re.compile(r"^icspackage/project/([^/]+)/PROJECT-INF/project\.xml$")
_SAFE = re.compile(r"[\x00-\x1f\x7f]")
# Defence in depth: abort if anything resembling connection secrets reaches the output.
_SECRET_RE = re.compile(r"csfkey|csfMap|WalletPassword|PGP\w*KEY|-----BEGIN|password\s*[=:]", re.I)


class ExtractError(Exception):
    pass


def load_registry(path: pathlib.Path | None = None) -> dict:
    return json.loads((path or REGISTRY_PATH).read_text(encoding="utf8"))


def clean(s: str | None, limit: int = 200) -> str | None:
    if s is None:
        return None
    s = _SAFE.sub("", s).strip()
    return s[:limit] if s else None


def _props(data: bytes) -> dict[str, str]:
    """Parse a java .properties payload into a dict (keys we ask for only are used)."""
    out: dict[str, str] = {}
    for line in data.decode("utf8", "replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.replace("\\:", ":").replace("\\=", "=").strip()
    return out


class Extractor:
    def __init__(self, arc: IarArchive, registry: dict):
        self.arc, self.reg = arc, registry
        self.diag: list[dict] = []
        self.seen_ids: set[str] = set()      # orchestration ids encountered
        self.emitted_ids: set[str] = set()   # ids accounted for in the model
        self.unknown_tags: dict[str, int] = {}

    # ---------------- diagnostics ----------------
    def note(self, level: str, msg: str, ref: str | None = None) -> None:
        d = {"level": level, "message": msg}
        if ref:
            d["nodeRef"] = ref
        self.diag.append(d)

    # ---------------- locate project ----------------
    def find_project(self) -> tuple[str, str]:
        hits = [(n, m.group(1)) for n in self.arc.names if (m := _PROJECT_RE.match(n))]
        if not hits:
            raise ExtractError("no icspackage/project/<code>/PROJECT-INF/project.xml in archive (not an OIC integration .iar?)")
        if len(hits) > 1:
            raise ExtractError("archive contains several projects (%s); only single-integration .iar files are supported" % ", ".join(h[1] for h in hits))
        return hits[0]

    # ---------------- main ----------------
    def run(self) -> dict:
        proj_path, folder = self.find_project()
        base = proj_path.rsplit("/PROJECT-INF/", 1)[0]
        root = parse_xml(self.arc.read(proj_path, self.arc.limits.max_xml_bytes), proj_path)
        if local(root.tag) != "icsproject":
            raise ExtractError("project.xml root is not <icsproject>: %s" % local(root.tag))

        attrs = self._attrs(base)
        analysis = self._analysis(base)
        flow_el = next((c for c in root if local(c.tag) == "icsflow"), None)
        if flow_el is None:
            raise ExtractError("project.xml has no <icsflow>")

        self.apps = {a.get("name"): a for a in children(flow_el, "application")}
        self.procs = {p.get("name"): p for p in children(flow_el, "processor")}
        self.mctx = {m.get("name"): m for m in descendants(root, "messageContext")}
        self.instances = self._app_instances()

        # connections
        self.conn_ids: dict[str, str] = {}
        connections = [self._connection(a, proj_path) for a in self.apps.values()]

        orch = next((c for c in flow_el if local(c.tag) == "orchestration"), None)
        if orch is None:
            raise ExtractError("project.xml has no <orchestration>")
        self.meta_processor = None
        nodes = self._nodes(list(orch), proj_path)

        self._coverage(orch)
        integration = self._integration(root, attrs, flow_el)
        self._status(root, analysis)

        model: dict[str, Any] = {
            "schemaVersion": "1.0.0",
            "source": {"type": "iar", "fileName": pathlib.Path(self.arc.path).name, "sha256": self.arc.sha256, "redactionApplied": True},
            "integration": integration,
            "connections": connections,
            "flow": {"nodes": nodes},
            "diagnostics": self.diag,
        }
        ver = attrs.get("lastUpdatedICSVersion") or attrs.get("version")
        if ver:
            model["source"]["oicVersion"] = re.sub(r"-.*$", "", ver)
        if not model["diagnostics"]:
            del model["diagnostics"]
        return model

    # ---------------- project-level facts ----------------
    def _attrs(self, base: str) -> dict[str, str]:
        n = base + "/ics_project_attributes.properties"
        return _props(self.arc.read(n, 1 << 20)) if self.arc.has(n) else {}

    def _analysis(self, base: str) -> dict:
        n = base + "/PROJECT-INF/analysis.json"
        if not self.arc.has(n):
            return {}
        try:
            return json.loads(self.arc.read(n, 1 << 20))
        except ValueError:
            return {}

    def _app_instances(self) -> dict[str, dict]:
        out = {}
        for n in self.arc.names:
            if n.startswith("icspackage/appinstances/") and n.endswith(".xml"):
                try:
                    el = parse_xml(self.arc.read(n, 4 << 20), n)
                except XmlError as e:
                    self.note("warning", "skipped unreadable app instance: %s" % e)
                    continue
                # Identity fields ONLY. <connectionProperties> is never touched.
                code = text(el, "instanceCode")
                if code:
                    out[code] = {"type": text(el, "applicationTypeRef"), "display": text(el, "displayName")}
        return out

    def _integration(self, root, attrs, flow_el) -> dict:
        P = lambda n: next((text(c) for c in root if local(c.tag) == n), None)
        code = clean(P("projectCode"))
        name = clean(P("projectName")) or code
        if not name:
            raise ExtractError("project has neither projectName nor projectCode")
        tags = [t.strip() for t in re.split(r",\s*", attrs.get("smartTags", "")) if t.strip()]
        tags = [t.replace("\\:", ":") for t in tags]
        style = "unknown"
        for t in tags:
            if t.lower().startswith("style:"):
                style = self.reg["styleTags"].get(t[6:].strip().lower(), "unknown")
                if style == "unknown":
                    self.note("info", "integration style tag %r is not in the registry; style set to 'unknown'" % t)
        if not any(t.lower().startswith("style:") for t in tags):
            self.note("info", "no style tag found in project attributes; style set to 'unknown'")
        integ: dict[str, Any] = {"name": name, "style": style}
        if code:
            integ["identifier"] = code
        ver = clean(P("projectVersion"))
        if ver and re.fullmatch(r"[0-9]+(\.[0-9]+)*", ver):
            integ["version"] = ver
        if tags:
            integ["tags"] = tags
        mep = "unknown"
        for a in self.apps.values():
            if text(a, "role") == "source":
                mep = self.reg["mepMap"].get(text(a, "mep") or "", "unknown")
                break
        integ["messageExchangePattern"] = mep
        tracking = []
        for p in self.procs.values():
            if text(p, "type") == "messageTracker":
                for tv in descendants(p, "trackingVariable"):
                    nm = clean(text(tv, "name"))
                    # unnamed slots in the archive are placeholders (name == role); skip them
                    if nm and nm != text(tv, "role"):
                        t = {"name": nm, "primary": text(tv, "primary") == "true"}
                        if text(tv, "xpath"):
                            t["expression"] = clean(text(tv, "xpath"), 500)
                        tracking.append(t)
        if tracking:
            integ["tracking"] = tracking
        return integ

    def _status(self, root, analysis) -> None:
        pc = next((text(c) for c in root if local(c.tag) == "percentComplete"), None)
        if pc and pc != "100":
            self.note("warning", "integration is only %s%% complete in the archive" % pc)
        for flag, lvl in (("projectHasErrors", "error"), ("projectHasWarnings", "warning")):
            v = next((text(c) for c in root if local(c.tag) == flag), None)
            if v == "true":
                self.note(lvl, "archive reports %s" % flag)

    # ---------------- connections ----------------
    def _connection(self, app, proj_path: str) -> dict:
        aid = app.get("name")
        ad = child(app, "adapter")
        code = clean(text(ad, "code"))
        role = text(app, "role")
        usage = {"source": "trigger", "target": "invoke"}.get(role)
        if usage is None:
            usage = "both"
            self.note("warning", "application %s has unrecognised role %r; usage set to 'both'" % (aid, role), aid)
        typ = (self.instances.get(code) or {}).get("type")
        c: dict[str, Any] = {"id": aid, "adapter": {"type": typ or "unknown"}, "usage": usage,
                             "provenance": {"origin": "iar", "file": proj_path, "ref": aid}}
        if code:
            c["instanceCode"] = code
        nm = clean(text(ad, "name"))
        if nm:
            c["displayName"] = nm
        fam = typ if typ in self.reg["adapterFamilies"] else "unknown"
        c["adapter"]["family"] = fam
        if not typ:
            self.note("warning", "no appinstances entry for connection %r; adapter type unknown" % code, aid)
        self.conn_ids[aid] = aid
        return c

    # ---------------- orchestration ----------------
    def _app_of(self, ref: str | None) -> str | None:
        seg = (ref or "").split("/")[0]
        return seg if seg in self.apps else None

    def _proc(self, el) -> Any:
        ref = el.get("refUri")
        return self.procs.get(ref) if ref else None

    def _nodes(self, elements, proj_path: str) -> list[dict]:
        out = []
        for el in elements:
            n = self._node(el, proj_path)
            if n is not None:
                out.append(n)
        return out

    def _mark(self, el) -> str | None:
        i = el.get("id")
        if i:
            self.seen_ids.add(i)
            self.emitted_ids.add(i)
        return i

    def _node(self, el, proj_path: str):
        tag = local(el.tag)
        spec = self.reg["elements"].get(tag)
        eid = el.get("id")
        if eid:
            self.seen_ids.add(eid)
        prov = {"origin": "iar", "file": proj_path, "ref": eid or tag, "rawType": tag}
        if spec is None:
            self.unknown_tags[tag] = self.unknown_tags.get(tag, 0) + 1
            kids = [local(c.tag) for c in el if c.get("id")]
            self.note("warning", "unsupported orchestration element <%s>%s; drawn as an 'unknown' action" %
                      (tag, (" with children %s that cannot be drawn" % kids) if kids else ""), eid)
            for c in el.iter():
                if c.get("id"):
                    self.seen_ids.add(c.get("id"))
                    self.emitted_ids.add(c.get("id"))
            return {"id": eid or ("unknown_%d" % len(self.seen_ids)), "kind": "unknown",
                    "label": {"text": tag, "from": "derived"}, "provenance": prov}
        if spec.get("meta"):
            self.emitted_ids.add(eid or "")
            return None

        self.emitted_ids.add(eid or "")
        kind = spec["kind"]
        proc = self._proc(el) if spec.get("ref") == "processor" else None
        node: dict[str, Any] = {"id": eid, "kind": kind, "provenance": prov}
        name_attr = clean(el.get("name"))
        pname = clean(text(proc, "processorName")) if proc is not None else None

        if spec.get("ref") == "application":
            app_id = self._app_of(el.get("refUri"))
            if app_id is None:
                self.note("error", "<%s> %s references unknown application %r" % (tag, eid, el.get("refUri")), eid)
            else:
                node["connectionRef"] = app_id
                ep = clean(text(child(self.apps[app_id], "adapter"), "name"))
                node["label"] = {"text": ep or app_id, "from": "endpointName" if ep else "derived"}
            if kind == "return":
                node["label"] = {"text": "Return", "from": "kindDefault"}
            if name_attr:
                node["name"] = name_attr
            if "label" not in node:
                node["label"] = {"text": name_attr or tag, "from": "derived"}
        elif kind == "map":
            tgt = self._map_target(proc)
            if tgt:
                node["mapTarget"] = tgt
                node["label"] = {"text": tgt, "from": "derived"}
            else:
                node["label"] = {"text": "Map", "from": "kindDefault"}
                self.note("warning", "could not derive the mapping target for %s; generic label used" % eid, eid)
        else:
            nm = pname or name_attr
            if nm:
                node["name"] = nm
            node["label"] = {"text": nm or tag, "from": "userName" if nm else "derived"}
            if name_attr and not pname:
                node["name"] = name_attr
        if kind == "stageFile" and proc is not None:
            op = self._prop(proc, "operation")
            if op:
                node["operation"] = op
        if kind == "forEach":
            it = self._iterator(proc)
            if it:
                node["iterator"] = it
            par = self._prop(proc, "parallel")
            if par:
                node["x"] = {"parallel": par == "true"}
        if spec.get("body"):
            fault_tags = set(spec.get("faultChildren", []))
            body = [c for c in el if local(c.tag) not in fault_tags]
            node["nodes"] = self._nodes(body, proj_path)
            handlers = [self._fault(c, proj_path) for c in el if local(c.tag) in fault_tags]
            if kind == "scope":
                node["faultHandlers"] = handlers
        return node

    def _fault(self, el, proj_path: str) -> dict:
        tag = local(el.tag)
        fid = self._mark(el)
        proc = self._proc(el)
        match: dict[str, Any] = {"type": "unspecified"}
        # The catch processor carries a resourceRef to the message context of the fault it handles.
        for rr in (children(proc, "resourceRef") if proc is not None else []):
            fault = self._fault_name(rr.get("refUri"))
            if fault:
                match = {"type": "namedFault", "faultName": fault}
                break
        if match["type"] == "unspecified":
            self.note("info", "catch %s records no fault type; match left 'unspecified'" % fid, fid)
        return {"id": fid, "match": match, "nodes": self._nodes(list(el), proj_path),
                "provenance": {"origin": "iar", "file": proj_path, "ref": fid or tag, "rawType": tag}}

    # ---------------- resolution helpers ----------------
    def _fault_name(self, mc_ref: str | None) -> str | None:
        mc = self.mctx.get(mc_ref or "")
        wf = child(mc, "wsdlFault") if mc is not None else None
        return clean(wf.get("faultName")) if wf is not None else None

    def _map_target(self, proc) -> str | None:
        """Name of the endpoint/action a transformer produces, resolved via its output message context."""
        if proc is None:
            return None
        out = child(proc, "output")
        ref = child(out, "messageContextRef") if out is not None else None
        mc = self.mctx.get(ref.get("refUri") if ref is not None else "")
        rr = child(mc, "resourceRef") if mc is not None else None
        seg = (rr.get("refUri") if rr is not None else "").split("/")[0]
        if seg in self.apps:
            return clean(text(child(self.apps[seg], "adapter"), "name"))
        if seg in self.procs:
            return clean(text(self.procs[seg], "processorName"))
        return None

    def _prop(self, proc, name: str) -> str | None:
        for p in children(proc, "property") if proc is not None else []:
            if p.get("name") == name:
                return clean(p.get("value"))
        return None

    def _iterator(self, proc) -> str | None:
        """First XPath expression stored for a for-each (exprBuilderProperties resource)."""
        if proc is None:
            return None
        for rg in children(proc, "resourceGroup"):
            if text(rg, "role") != "exprBuilderProperties":
                continue
            for r in children(rg, "resource"):
                loc = r.get("location") or ""
                # resolve "../resources/..." relative to the project folder
                m = re.search(r"resources/.+", loc)
                if not m:
                    continue
                for n in self.arc.names:
                    if n.endswith(m.group(0)):
                        for line in self.arc.read(n, 1 << 20).decode("utf8", "replace").splitlines():
                            if line.startswith("XpathExpression"):
                                return clean(line.split(":", 1)[1], 500)
        return None

    # ---------------- completeness ----------------
    def _coverage(self, orch) -> None:
        ids = {e.get("id") for e in orch.iter() if e.get("id")}
        missing = ids - self.emitted_ids
        if missing:
            self.note("error", "orchestration ids not accounted for in the model: %s" % ", ".join(sorted(missing)))
        # forward-compat: a registry gap must be visible, not silent
        for tag, n in sorted(self.unknown_tags.items()):
            self.note("info", "unsupported element <%s> occurred %d time(s); add it to references/element-registry.json after verifying against a real archive" % (tag, n))


def extract(path: str, registry_path: str | None = None, limits: Limits | None = None, timestamp: bool = False) -> dict:
    reg = load_registry(pathlib.Path(registry_path) if registry_path else None)
    with open_archive(path, limits) as arc:
        try:
            model = Extractor(arc, reg).run()
        except XmlError as e:
            raise ExtractError(str(e)) from e
    if timestamp:
        model["source"]["extractedAt"] = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    blob = json.dumps(model, ensure_ascii=False)
    m = _SECRET_RE.search(blob)
    if m:
        raise ExtractError("refusing to emit model: secret-like content %r found" % m.group(0))
    return model
