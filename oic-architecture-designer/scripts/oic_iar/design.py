"""Requirements -> proposed workflow model.  Deterministic; every proposed element is flagged 'proposed'/'unverified'."""
from __future__ import annotations

import json
import pathlib

from .kb import KnowledgeBase
from .requirements import analyse
from .schemas import require_valid
from .validate import validate_model

REF = pathlib.Path(__file__).resolve().parents[2] / "references"
FUSION = {"erpCloud", "hcmCloud", "scmCloud"}


def _load(name):
    return json.loads((REF / name).read_text(encoding="utf8"))


def facts(req: dict) -> dict:
    proc, vol = req.get("processing", {}), req.get("volume", {})
    tr = req.get("trigger") or {"type": "unknown"}
    return {
        "trigger": tr.get("type", "unknown"), "triggerSystemKind": tr.get("systemKind"),
        "skinds": {s.get("kind", "unknown") for s in req.get("sources", [])},
        "tkinds": {t.get("kind", "unknown") for t in req.get("targets", [])},
        "smech": {s.get("mechanism") for s in req.get("sources", [])} or {None},
        "tmech": {t.get("mechanism") for t in req.get("targets", [])} or {None},
        "iteration": proc.get("iteration", "unknown"), "responseMode": req.get("responseMode", "unknown"),
        "pagination": proc.get("pagination", "unknown"), "fanOut": proc.get("fanOut"), "routing": bool(proc.get("routing")),
        "duplicatePrevention": proc.get("duplicatePrevention", "unknown"),
        "fileMB": vol.get("maxFileSizeMB"), "runMin": vol.get("expectedRunMinutes"), "ntargets": len(req.get("targets", [])),
    }


def _in(value, allowed):
    return value in allowed or (value in (None, "unknown") and (None in allowed or "unknown" in allowed))


def rank_patterns(req: dict, patterns: list[dict]) -> tuple[list[dict], list[dict]]:
    f = facts(req)
    matched, rejected = [], []
    for p in patterns:
        w, why = p["when"], []
        def need(cond, msg):
            if not cond: why.append(msg)
        if "trigger" in w: need(f["trigger"] in w["trigger"], "trigger %r not in %s" % (f["trigger"], w["trigger"]))
        if "triggerSystemKinds" in w: need(f["triggerSystemKind"] in w["triggerSystemKinds"], "trigger system kind %r not in %s" % (f["triggerSystemKind"], w["triggerSystemKinds"]))
        if "sourceKinds" in w: need(f["skinds"] & set(w["sourceKinds"]), "no source of kind %s" % w["sourceKinds"])
        if "targetKinds" in w: need(f["tkinds"] & set(w["targetKinds"]), "no target of kind %s" % w["targetKinds"])
        if "sourceMechanism" in w: need(any(_in(m, w["sourceMechanism"]) for m in f["smech"]), "source mechanism %s not in %s" % (sorted(map(str, f["smech"])), w["sourceMechanism"]))
        if "targetMechanism" in w: need(any(_in(m, w["targetMechanism"]) for m in f["tmech"]), "target mechanism %s not in %s" % (sorted(map(str, f["tmech"])), w["targetMechanism"]))
        if "iteration" in w: need(_in(f["iteration"], w["iteration"]), "iteration %r not in %s" % (f["iteration"], w["iteration"]))
        if "responseMode" in w: need(_in(f["responseMode"], w["responseMode"]), "responseMode %r not in %s" % (f["responseMode"], w["responseMode"]))
        if "pagination" in w: need(_in(f["pagination"], w["pagination"]), "pagination %r not in %s" % (f["pagination"], w["pagination"]))
        if "duplicatePrevention" in w: need(_in(f["duplicatePrevention"], w["duplicatePrevention"]), "duplicatePrevention %r not in %s" % (f["duplicatePrevention"], w["duplicatePrevention"]))
        if "fanOut" in w: need(_in(f["fanOut"], w["fanOut"]), "fanOut %r not in %s" % (f["fanOut"], w["fanOut"]))
        if "routing" in w: need(f["routing"] == w["routing"], "routing rules %s" % ("required" if w["routing"] else "not expected"))
        if "fileSizeMB" in w:
            r, v = w["fileSizeMB"], f["fileMB"]
            if "min" in r: need(v is not None and v >= r["min"], "max file size %s MB below %s" % (v, r["min"]))
            if "max" in r: need(v is None or v < r["max"], "max file size %s MB not below %s" % (v, r["max"]))
        if "runMinutes" in w:
            r, v = w["runMinutes"], f["runMin"]
            if "min" in r: need(v is not None and v >= r["min"], "expected run time %s min below %s" % (v, r["min"]))
            if "max" in r: need(v is None or v <= r["max"], "expected run time %s min above %s" % (v, r["max"]))
        if "targetCount" in w:
            r = w["targetCount"]; need(r.get("min", 0) <= f["ntargets"] <= r.get("max", 10 ** 6), "%d target(s) outside %s" % (f["ntargets"], r))
        bonus = 3 * sum(1 for k in ("sourceMechanism", "targetMechanism", "triggerSystemKinds") if k in w and any(v not in (None, "unknown") for v in w[k]))   # mechanism-specific patterns beat generic ones
        (rejected if why else matched).append({"id": p["id"], "name": p["name"], "authority": p["authority"], "specificity": len(w) + bonus, "why": why})
    matched.sort(key=lambda m: (-m["specificity"], m["id"]))
    return matched, rejected


class _Builder:
    def __init__(self, req, kb, sel):
        self.req, self.kb, self.sel = req, kb, sel
        self.n = 0
        self.conns: list[dict] = []
        self.conn_by: dict[str, str] = {}
        self.diag: list[dict] = []

    def nid(self, p="n"):
        self.n += 1
        return "%s%d" % (p, self.n)

    def note(self, level, msg, ref=None):
        d = {"level": level, "message": msg}
        if ref: d["nodeRef"] = ref
        self.diag.append(d)

    # ---- endpoints / connections ----
    def ep(self, role):
        """role: source | target | target2 | ... | trigger"""
        if role == "trigger":
            return None
        group = "sources" if role == "source" else "targets"
        idx = 0 if role in ("source", "target") else int(role[6:]) - 1
        eps = self.req.get(group, [])
        if role == "source" and len(eps) > 1:
            self.note("warning", "%d sources were given; this proposal models only the first ('%s')." % (len(eps), eps[0]["system"]))
        if role == "target" and len(eps) > 1 and not self.req.get("processing", {}).get("routing") and self.req.get("processing", {}).get("fanOut") != "parallel":
            self.note("warning", "%d targets were given; this proposal models only the first ('%s')." % (len(eps), eps[0]["system"]))
        return eps[idx] if idx < len(eps) else None

    def connection(self, role, force_kind=None, base_role=None):
        if role in self.conn_by:
            return self.conn_by[role]
        trig = self.req.get("trigger") or {}
        if role == "trigger":
            ttype = trig.get("type", "unknown")
            kind = trig.get("systemKind") or self.sel["triggerTypes"].get(ttype) or "unknown"
            name = trig.get("system") or {"rest": "REST trigger", "soap": "SOAP trigger", "event": "Event trigger", "file": "File trigger"}.get(ttype, "Trigger")
            usage, ep = "trigger", {"connectivity": trig.get("connectivity"), "reachable": trig.get("reachable")}
        else:
            ep = self.ep(base_role or role) or {}
            kind, name, usage = ep.get("kind", "unknown"), ep.get("system", role), "invoke"
            if force_kind:
                kind, name = force_kind, "%s (download service)" % name
        info = self.sel["kinds"].get(kind, self.sel["kinds"]["unknown"])
        doc_ok = info["documentation"] == "verified"
        for c in self.conns:                      # one system, one connection: reuse it and widen its role
            if c["displayName"] == name[:120] and c["adapter"]["family"] == info["family"] and c["usage"] != usage:
                c["usage"] = "both"; self.conn_by[role] = c["id"]
                return c["id"]
        cid = "c_" + role
        conn = {"id": cid, "displayName": name[:120], "adapter": {"type": info["archiveType"] or info["adapter"], "family": info["family"]},
                "usage": usage, "status": "proposed" if doc_ok else "unverified",
                "support": {"documentation": info["documentation"] if info["documentation"] in ("verified", "partial", "none") else "none", "archiveTypeObserved": bool(info["archiveObserved"])},
                "provenance": {"origin": "requirements", "ref": role}}
        conn["access"] = {"publicInternet": "publicInternet", "privateEndpoint": "privateEndpoint", "connectivityAgent": "connectivityAgent"}.get(ep.get("connectivity"), "publicInternet" if ep.get("reachable") == "public" else "unknown")
        refs = [r for r in info["roles"].get("trigger" if usage == "trigger" else "invoke", []) if self.kb.get(r)]
        if refs: conn["kbRefs"] = refs
        if not doc_ok:
            self.note("warning", "adapter for %s '%s' (kind %s) is %s in the knowledge base; confirm the adapter, operations and security policy in Oracle's adapter list before building." %
                      (role, name, kind, "only partly covered" if info["documentation"] == "partial" else "not covered"), cid)
        elif not info["archiveObserved"]:
            self.note("info", "adapter for %s '%s' is documentation-verified, but its archive type id was never observed in a real .iar: extraction of existing archives using it is unconfirmed." % (role, name), cid)
        if info.get("note"): self.note("info", info["note"], cid)
        if ep.get("reachable") == "private" and conn["access"] == "unknown":
            self.note("info", "'%s' is private: choose a private endpoint or the connectivity agent (see the knowledge base entries private-endpoint.adapters and agent.adapters)." % name, cid)
        self.conns.append(conn)
        self.conn_by[role] = cid
        return cid

    # ---- nodes ----
    def has_input_file(self):
        return any(s.get("kind") == "ftpServer" for s in self.req.get("sources", [])) or any(t.get("fileUpload") for t in self.req.get("targets", []))

    def lookup(self, dotted):
        cur = self.req
        for part in dotted.split("."):
            cur = cur.get(part, "unknown") if isinstance(cur, dict) else "unknown"
        return cur

    def per_record(self):
        """True when a failed record must not stop the loop, so the scope has to sit INSIDE the loop body."""
        return self.lookup("errorHandling.onRecordFailure") in ("skipAndContinue", "retry")

    def blocks(self, lst, ref):
        out = []
        for b in lst:
            cond = b.get("onlyIf")
            if cond:
                skip = False
                for k, v in cond.items():
                    cur = self.has_input_file() if k == "hasInputFile" else self.lookup(k)
                    if cur not in v: skip = True
                if skip: continue
            if b["kind"] == "autoTrigger":      # the trigger action follows the requirement, not the pattern
                tt = (self.req.get("trigger") or {}).get("type", "unknown")
                b = dict(b, kind={"rest": "trigger", "soap": "trigger", "event": "eventTrigger"}.get(tt, "scheduleTrigger"), endpoint="trigger")
            out.append(self.block(b, ref))
        return out

    def block(self, b, ref):
        kind = b["kind"]
        if kind == "scope" and b.get("perRecord") and self.per_record() and len(b["body"]) == 1 and b["body"][0]["kind"] == "forEach":
            # Oracle documents that when a scope fails and its fault handler succeeds, processing continues AFTER the scope
            # (fault.scope.outcome). A scope around the loop would therefore abandon the remaining records, so for a
            # skip-and-continue or retry policy the scope is placed inside the loop body, around each record.
            loop = dict(b["body"][0])
            loop["body"] = [{"kind": "scope", "label": "Per record", "body": loop["body"], "faultHandler": b.get("faultHandler", [])}]
            self.note("info", "the failure policy is '%s' per record, so the scope (and its fault handler) is placed inside the For each loop: a failed record is handled and the loop continues with the next record." % self.lookup("errorHandling.onRecordFailure"))
            return self.block(loop, ref)
        if kind == "scope" and b.get("perRecord") and not self.per_record() and b["body"] and b["body"][0]["kind"] == "forEach":
            self.note("info", "the scope surrounds the whole For each loop, so a failed record ends the loop and processing continues after the scope. This matches an 'abort the run' policy; for skip-and-continue the scope must be inside the loop.")
        node = {"id": self.nid(), "kind": kind, "provenance": {"origin": "template", "ref": ref}, "status": "proposed", "needs": []}
        lab = b.get("label")
        if b.get("operation") and kind != "stageFile": node["operation"] = b["operation"]
        if b.get("description"): node["description"] = b["description"][:300]
        if kind == "scheduleTrigger":
            f = (self.req.get("trigger") or {}).get("frequency")
            node["label"] = {"text": "Schedule", "from": "kindDefault"}
            if f: node["description"] = "Runs: " + f
            else: node["needs"].append("schedule definition")
        elif kind in ("trigger", "eventTrigger", "invoke"):
            role = "trigger" if kind in ("trigger", "eventTrigger") else b.get("connection") or b["endpoint"]
            cid = self.connection(role, b.get("forceKind"), b["endpoint"] if b.get("forceKind") else None)
            c = next(c for c in self.conns if c["id"] == cid)
            node["connectionRef"] = cid
            if lab: node["label"] = {"text": lab, "from": "kindDefault"}
            elif kind == "invoke": node["label"] = {"text": "Invoke " + c["displayName"], "from": "derived"}
            else: node["label"] = {"text": c["displayName"], "from": "endpointName"}
            if c["status"] == "unverified":
                node["status"] = "unverified"; node["needs"].append("confirm adapter and operation")
            elif not b.get("operation"):
                node["needs"].append("select operation / endpoint configuration")
            else:
                node["needs"].append("confirm operation parameters")
            if c.get("kbRefs"): node["kbRefs"] = list(c["kbRefs"])
        elif kind == "map":
            tgt = lab or "target"
            to_trigger = tgt == "trigger"
            if tgt in ("target", "source", "trigger") or tgt.startswith("target"):
                if tgt == "trigger":
                    tid = self.connection("trigger"); tgt = next(c for c in self.conns if c["id"] == tid)["displayName"]
                else:
                    tgt = (self.ep(tgt) or {}).get("system", tgt)
            node["label"] = {"text": ("Map response to caller" if to_trigger else "Map to " + tgt)[:120], "from": "derived"}; node["mapTarget"] = tgt[:120]
            node["needs"].append("source-to-target mapping (see mapping specification)")
        elif kind == "stageFile":
            node["label"] = {"text": lab or "StageFile1", "from": "kindDefault"}; node["name"] = lab or "StageFile1"
            if b.get("operation"): node["operation"] = b["operation"]
            node["kbRefs"] = ["stagefile.operations", "stagefile.read-entire", "stagefile.read-segments"]
            mb = self.req.get("volume", {}).get("maxFileSizeMB")
            if mb is None: node["needs"].append("expected file size (decides Read Entire File vs Read File in Segments)")
            elif b.get("operation") == "Read File in Segments": node["needs"].append("segment size (documented range 200-2000 records)")
        elif kind == "return":
            node["label"] = {"text": "Return", "from": "kindDefault"}; node["needs"].append("response mapping to the trigger")
        elif kind in ("logger", "assign", "wait", "notification", "callLocalIntegration", "stop"):
            node["label"] = {"text": lab or kind.capitalize(), "from": "kindDefault"}
            if lab: node["name"] = lab
            node["kbRefs"] = [{"logger": "actions.logger", "assign": "actions.assign", "wait": "actions.wait", "notification": "actions.notification", "callLocalIntegration": "actions.call-integration", "stop": "actions.end-actions"}[kind]]
            node["needs"].append({"logger": "message text", "assign": "variables and values", "wait": "wait duration", "notification": "recipients and message", "callLocalIntegration": "child integration to call", "stop": "condition for stopping"}[kind])
        elif kind in ("forEach", "while"):
            node["label"] = {"text": lab or kind, "from": "kindDefault"}; node["name"] = lab or kind
            node["kbRefs"] = ["actions.foreach"] if kind == "forEach" else ["actions.while", "limits.loops"]
            if kind == "forEach": node["needs"].append("repeating element to iterate over")
            else:
                node["condition"] = b.get("condition", "")[:200] or None
                if node["condition"] is None: del node["condition"]
                node["needs"] += ["loop condition (expression builder)", "iteration ceiling (a while loop is limited to 5,000 iterations)"]
            node["nodes"] = self.blocks(b["body"], ref)
        elif kind == "scope":
            node["label"] = {"text": lab or "Scope1", "from": "kindDefault"}; node["name"] = lab or "Scope1"
            node["kbRefs"] = ["actions.scope", "fault.scope.handlers"]
            node["nodes"] = self.blocks(b["body"], ref)
            node["faultHandlers"] = [{"id": self.nid("h"), "match": {"type": "unspecified"}, "nodes": self.blocks(b.get("faultHandler", []), ref), "provenance": {"origin": "template", "ref": ref}}]
            node["needs"].append("choose default or named fault handler (named faults are listed per invoke) and decide how the flow continues")
        elif kind == "switch":
            node["label"] = {"text": lab or "Switch1", "from": "kindDefault"}; node["name"] = lab or "Switch1"
            node["kbRefs"] = ["actions.switch"]
            routes = self.req.get("processing", {}).get("routing", [])
            tnames = [t["system"] for t in self.req.get("targets", [])]
            branches = []
            for i, r in enumerate(routes):
                ti = tnames.index(r["targetSystem"]) if r.get("targetSystem") in tnames else 0
                role = "target" if ti == 0 else "target%d" % (ti + 1)
                branches.append({"id": self.nid("b"), "label": {"text": "Route %d" % (i + 1), "from": "kindDefault"}, "condition": r["when"][:200],
                                 "nodes": self.blocks([{"kind": "map", "label": role}, {"kind": "invoke", "endpoint": role}], ref)})
            routed = {r.get("targetSystem") for r in routes}
            spare = [i for i, n in enumerate(tnames) if n not in routed]
            if spare:
                role = "target" if spare[0] == 0 else "target%d" % (spare[0] + 1)
                other = [{"kind": "map", "label": role}, {"kind": "invoke", "endpoint": role}]
            else:
                other = [{"kind": "logger", "label": "Logger1"}]
            branches.append({"id": self.nid("b"), "label": {"text": "Otherwise", "from": "kindDefault"}, "isOtherwise": True, "nodes": self.blocks(other, ref)})
            node["branches"] = branches
            node["needs"].append("routing expressions and the behaviour of the Otherwise branch")
        elif kind == "parallel":
            node["label"] = {"text": lab or "Parallel1", "from": "kindDefault"}; node["name"] = lab or "Parallel1"
            node["kbRefs"] = ["actions.parallel", "actions.parallel.faults", "limits.parallel"]
            node["branches"] = []
            for i in range(len(self.req.get("targets", []))):
                role = "target" if i == 0 else "target%d" % (i + 1)
                body = [dict(x, endpoint=role) if x["kind"] == "invoke" else dict(x, label=role) if x["kind"] == "map" else x for x in b["branchesPerTarget"]]
                node["branches"].append({"id": self.nid("b"), "label": {"text": "Branch %d" % (i + 1), "from": "kindDefault"}, "nodes": self.blocks(body, ref)})
            node["needs"].append("error strategy per branch (no branch-specific fault handling is available; use a scope inside the branch)")
        else:
            node["label"] = {"text": lab or kind, "from": "kindDefault"}
        if not node["needs"]: del node["needs"]
        return node


INCOMPLETE = "Incomplete implementation item: "


def incomplete_items(req: dict, model: dict) -> list[str]:
    """Things the requirements demand that the proposed diagram does NOT contain.  The diagram is never silently
    treated as complete: each gap is reported here, written to the model diagnostics, the guide and the consistency check."""
    from .review import walk                      # local import: review imports this package's helpers
    nodes = [n for n, _ in walk(model["flow"]["nodes"])]
    kinds = {n["kind"] for n in nodes}
    err = req.get("errorHandling", {})
    out = []
    if err.get("notify") and "notification" not in kinds:
        out.append(INCOMPLETE + "a failure notification is required, but the diagram has no Notification action. Add one in the fault path and decide the recipients.")
    if req.get("processing", {}).get("duplicatePrevention") == "required":
        out.append(INCOMPLETE + "duplicate prevention is required, but the diagram contains no duplicate check. The documentation read describes no built-in duplicate prevention, so design an idempotency key or a processed-key store.")
    if err.get("recovery") in ("reprocessFile", "manual", "resubmitFailedInstances"):
        out.append(INCOMPLETE + "the recovery approach '%s' is required, but the diagram does not draw a recovery path. Describe and test it separately." % err["recovery"])
    if err.get("onTransientFailure") == "retry" and not any(n["kind"] == "while" and "retry" in n["label"]["text"].lower() for n in nodes):
        out.append(INCOMPLETE + "retry on transient failures is required, but the diagram has no retry logic. Configure retry on the invoke (see the retry recommendation).")
    if err.get("onRecordFailure") in ("skipAndContinue", "retry") and not any(n.get("faultHandlers") for n in nodes):
        out.append(INCOMPLETE + "a per-record failure policy is required, but the diagram has no scope with a fault handler.")
    if err.get("onRecordFailure") == "skipAndContinue":
        for n in nodes:
            if n["kind"] == "forEach" and not any(c["kind"] == "scope" and c.get("faultHandlers") for c in n.get("nodes", [])):
                out.append(INCOMPLETE + "skip-and-continue is required, but the For each loop '%s' has no scope with a fault handler inside it, so one failed record would end the loop." % n["label"]["text"])
    return out


def design(req: dict, kb: KnowledgeBase | None = None) -> tuple[dict | None, dict]:
    """Returns (model or None, report).  The model is always schema-validated before being returned."""
    kb = kb or KnowledgeBase()
    analysis = analyse(req)
    patterns = _load("patterns.json")["patterns"]
    sel = _load("adapter-selection.json")
    matched, rejected = rank_patterns(req, patterns)
    report = {"analysis": analysis, "patternsConsidered": {"matched": matched, "rejected": rejected}}
    if not matched:
        report["status"] = "no-pattern"
        report["message"] = ("No documented pattern matches these requirements (see 'rejected' for the reason each failed). "
                             "No architecture was generated; resolve the open questions or design the flow manually.")
        return None, report
    chosen = next(p for p in patterns if p["id"] == matched[0]["id"])
    b = _Builder(req, kb, sel)
    nodes = b.blocks(chosen["blocks"], chosen["id"])
    for c in analysis["questions"]:
        if c["priority"] == "blocking":
            b.note("warning", "open blocking question: " + c["question"])
    for need in chosen.get("patternNeeds", []):
        b.note("info", "open item for pattern '%s': %s" % (chosen["id"], need))
    modelled = {c["displayName"] for c in b.conns}
    inside = json.dumps(nodes)
    for e in req.get("sources", []) + req.get("targets", []):
        if e["system"] not in modelled and e["system"] not in inside:
            b.note("info", "endpoint '%s' is not used by the proposed flow itself (pattern '%s'); it belongs to a separate integration (for example a child, callback or dispatcher flow) that is not modelled here." % (e["system"], chosen["id"]))
    if len(matched) > 1:
        b.note("info", "other patterns also matched: %s" % ", ".join(m["id"] for m in matched[1:]))
    trig = (req.get("trigger") or {}).get("type", "unknown")
    resp = req.get("responseMode", "unknown")
    model = {
        "schemaVersion": "1.0.0",
        "source": {"type": "requirements", "redactionApplied": True},
        "integration": {
            "name": req["name"][:120], "description": req["goal"][:500],
            "style": {"schedule": "scheduledOrchestration", "rest": "appDrivenOrchestration", "soap": "appDrivenOrchestration", "event": "appDrivenOrchestration"}.get(trig, "unknown"),
            "messageExchangePattern": {"synchronous": "sync", "asynchronous": "async", "none": "fireAndForget"}.get(resp, "unknown"),
        },
        "connections": b.conns,
        "flow": {"nodes": nodes},
    }
    if req.get("oicVersion"): model["source"]["oicVersion"] = req["oicVersion"]
    for msg in incomplete_items(req, {"flow": {"nodes": nodes}}):
        b.note("warning", msg)
    b.diag.insert(0, {"level": "info", "message": "Proposed design from pattern '%s' (authority: %s). Not validated against an Oracle Integration instance." % (chosen["id"], chosen["authority"])})
    model["diagnostics"] = b.diag
    require_valid(model, "workflow.schema.json", "generated workflow model")
    probs = validate_model(model)
    if probs:
        raise AssertionError("generated model failed validation: %s" % probs)
    report.update({"status": "designed" if analysis["status"] != "needs-clarification" else "designed-with-open-blocking-questions",
                   "pattern": {"id": chosen["id"], "name": chosen["name"], "authority": chosen["authority"], "constraints": chosen["constraints"], "kbRefs": chosen["kbRefs"]},
                   "adapters": [{"connection": c["id"], "name": c["displayName"], "adapter": c["adapter"], "status": c["status"], "support": c["support"], "kbRefs": c.get("kbRefs", [])} for c in b.conns]})
    return model, report
