"""Recommendations and architecture checks over a workflow model.

Every item states its authority:
  oracle-documented  - backed by knowledge-base entries (with source links)
  design-heuristic   - engineering judgement, NOT an Oracle statement
Nothing here claims a design is correct or defect-free.
"""
from __future__ import annotations

from .kb import KnowledgeBase
from .schemas import require_valid
from .validate import validate_model

TRIGGER_KINDS = {"trigger", "scheduleTrigger", "eventTrigger"}
CONTAINER = {"forEach", "while", "scope", "switch", "parallel"}


def walk(nodes, ctx=()):
    """Yield (node, ancestors) with ancestors as a tuple of container nodes (scope handlers included as 'scope')."""
    for n in nodes:
        yield n, ctx
        inner = ctx + (n,)
        yield from walk(n.get("nodes", []), inner)
        for b in n.get("branches", []):
            yield from walk(b.get("nodes", []), inner)
        for h in n.get("faultHandlers", []):
            yield from walk(h.get("nodes", []), inner + ({"kind": "faultHandler", "id": h["id"]},))


def _all(model):
    items = list(walk(model["flow"]["nodes"]))
    g = model["integration"].get("globalFaultHandler")
    if g:
        items += list(walk(g.get("nodes", []), ({"kind": "faultHandler", "id": g["id"]},)))
    return items


def _item(iid, cat, text, authority, refs=(), severity="info", where=None):
    d = {"id": iid, "category": cat, "severity": severity, "text": text, "authority": authority, "kbRefs": list(refs)}
    if where: d["nodes"] = list(where)
    return d


def _scope_with_handler(ctx):
    return any(c.get("kind") == "scope" and c.get("faultHandlers") for c in ctx)


def recommend(model: dict, req: dict | None = None, kb: KnowledgeBase | None = None) -> list[dict]:
    kb = kb or KnowledgeBase()
    req = req or {}
    items = _all(model)
    kinds = {n["kind"] for n, _ in items}
    mep = model["integration"].get("messageExchangePattern", "unknown")
    style = model["integration"].get("style", "unknown")
    scheduled = style == "scheduledOrchestration" or "scheduleTrigger" in kinds
    out: list[dict] = []

    unguarded = [n["id"] for n, c in items if n["kind"] == "invoke" and not _scope_with_handler(c) and not any(x.get("kind") == "faultHandler" for x in c)]
    if unguarded:
        out.append(_item("rec.fault.unguarded-invoke", "fault-handling", "Invoke actions outside any scope with a fault handler: decide per action whether a failure should abort the run, be logged and skipped, or be returned to the caller, then wrap it in a scope accordingly.", "design-heuristic", ["actions.scope"], where=unguarded))
    if "forEach" in kinds and scheduled:
        out.append(_item("rec.fault.aggregation", "fault-handling", "For loops in scheduled integrations: a predefined fault object can aggregate per-record faults (append inside the loop) and send them on after the loop; it is not available in non-scheduled integrations and 'clear' is not allowed inside a parallel loop.", "oracle-documented", ["fault.aggregation", "actions.foreach.parallel"]))
    if "forEach" in kinds:
        out.append(_item("rec.fault.loop-policy", "fault-handling", "Define the per-record failure policy (skip and continue / abort / retry) explicitly and test it. Oracle documents that when a scope fails and its fault handler succeeds, processing continues after the scope. A scope that surrounds a loop therefore ends the loop at the first failed record; to skip a failed record and continue, put the scope inside the loop body.", "design-heuristic", ["actions.scope", "fault.scope.outcome"]))
    if mep == "sync":
        out.append(_item("rec.recovery.sync", "recovery", "Synchronous flows cannot be resubmitted from the Errors page; the caller must be told to retry, and the target operation should tolerate repeats.", "oracle-documented", ["errors.resubmit"]))
    if mep in ("async", "fireAndForget", "unknown") and not scheduled:
        out.append(_item("rec.recovery.async", "recovery", "Asynchronous faulted instances can be resubmitted manually from the Errors page (no automatic resubmission, at most ten times per instance, within a recovery window set by service limits).", "oracle-documented", ["errors.resubmit"]))
    if scheduled:
        out.append(_item("rec.recovery.scheduled", "recovery", "Scheduled flows with schedule parameters are not recoverable through resubmit: design a re-run or reprocessing path (e.g. keep the input file until the run is confirmed).", "oracle-documented", ["errors.resubmit"]))
    cls = req.get("security", {}).get("dataClassification", "unknown")
    out.append(_item("rec.security.tracing", "security", "Keep the tracing level at Production for normal operation: Audit and Debug record payloads and can expose sensitive data" + ("" if cls in ("confidential", "restricted") else " (classify the data to decide)") + "; Debug is marked not recommended and resets after 24 hours.", "oracle-documented", ["tracing.levels"], severity="warning" if cls in ("confidential", "restricted", "unknown") else "info"))
    for c in model.get("connections", []):
        t = c["adapter"].get("type", "")
        # Take the security entries from the same KB references the connection table in the guide uses, so the two cannot disagree
        # (v0.1.0-beta hard-coded three adapters, so HCM and SOAP connections were wrongly reported as "not covered").
        refs = [r for r in c.get("kbRefs", []) if r.startswith("adapter.") and r.rsplit(".", 1)[-1] in ("security", "trigger-security", "invoke-security", "protocols") and kb.get(r)]
        if c["usage"] == "trigger": refs = [r for r in refs if r != "adapter.rest.invoke-security"]
        elif c["usage"] == "invoke": refs = [r for r in refs if r != "adapter.rest.trigger-security"]
        if refs:
            out.append(_item("rec.security.policy.%s" % c["id"], "security", "Connection '%s' (%s): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs." % (c.get("displayName", c["id"]), t), "oracle-documented", refs))
        else:
            out.append(_item("rec.security.unverified.%s" % c["id"], "security", "Connection '%s': adapter security policies are not covered by the knowledge base; look them up in Oracle's adapter guide." % c.get("displayName", c["id"]), "design-heuristic"))
    if any(c["adapter"].get("type") == "ftp" for c in model.get("connections", [])):
        out.append(_item("rec.security.ftp-encryption", "security", "Prefer SFTP or FTP over SSL to plain FTP so data and credentials are encrypted in transit.", "design-heuristic", ["adapter.ftp.protocols"]))
    if any(n["kind"] == "stageFile" and n.get("operation") in (None, "Read") for n, _ in items):
        mb = req.get("volume", {}).get("maxFileSizeMB")
        out.append(_item("rec.perf.stage-read", "performance", "Read Entire File is documented for files under 10 MB; use Read File in Segments for larger files (not usable with JSON or opaque schemas)." + ("" if mb is None else " Stated maximum file size: %s MB." % mb), "oracle-documented", ["stagefile.read-entire", "stagefile.read-segments"], severity="warning" if (mb or 0) >= 10 else "info"))
    if any(c["adapter"].get("type") == "rest" and c["usage"] == "trigger" for c in model.get("connections", [])):
        out.append(_item("rec.perf.rest-limit", "performance", "Requests to a REST trigger above the service payload limit are rejected with HTTP 413; check the limit for your instance and move large content to attachments.", "oracle-documented", ["adapter.rest.limits"]))
    if "logger" not in kinds:
        out.append(_item("rec.obs.logger", "observability", "Add Logger actions at key points (and in fault handlers); they write to the activity stream. Note that Production tracing does not log invokes/loggers inside loops.", "oracle-documented", ["actions.logger", "tracing.levels"]))
    if req.get("errorHandling", {}).get("notify") and "notification" not in kinds:
        out.append(_item("rec.fault.notify", "fault-handling", "A failure notification was requested but the design has no Notification action; add one (To/From/Subject and body are configurable) in the fault path.", "oracle-documented", ["actions.notification"], severity="warning"))
    for ep in req.get("sources", []) + req.get("targets", []):
        if ep.get("reachable") == "private":
            out.append(_item("rec.network.private.%s" % ep["system"][:20].replace(" ", "_"), "security", "'%s' is private: documented options are a private endpoint or the connectivity agent, with adapter-specific restrictions (REST: private endpoint for invoke only; ERP: no business events on private endpoints; FTP: agent supports PGP processing)." % ep["system"], "oracle-documented", ["adapter.rest.private", "adapter.erp.private", "adapter.ftp.access"]))
    scheduled_params = any(n["kind"] in ("while", "assign") for n, _ in items) and scheduled
    if scheduled_params:
        out.append(_item("rec.state.schedule-params", "reliability", "Schedule parameters (up to five, 256 characters each) persist across runs and are the documented way to remember a position (for example a page offset or batch number); they are updated with Assign actions.", "oracle-documented", ["schedule.parameters", "limits.schedule"]))
    if "while" in kinds:
        out.append(_item("rec.loop.ceiling", "reliability", "A while loop stops after 5,000 iterations and a scheduled run after 6 hours: define an explicit exit condition and a maximum polling/paging time.", "oracle-documented", ["limits.loops", "limits.flow-duration"]))
    if any(c.get("access") == "connectivityAgent" for c in model.get("connections", [])):
        out.append(_item("rec.agent.ha", "reliability", "Run two connectivity agents per agent group (active-active) for production; one agent is a single point of failure. File and FTP adapters should use the 'use only one agent at a time' setting.", "oracle-documented", ["agent.groups"]))
    if any(e.get("reachable") == "private" for e in req.get("sources", []) + req.get("targets", [])):
        out.append(_item("rec.network.choice", "security", "Choose per connection between a private endpoint (VCN resources, one per instance, FQDN host) and the connectivity agent (on-premises); the adapter must support the chosen option.", "oracle-documented", ["private-endpoint.about", "private-endpoint.adapters", "agent.about"]))
    if req.get("processing", {}).get("duplicatePrevention") == "required":
        out.append(_item("rec.duplicates", "reliability", "The documentation read describes no built-in duplicate prevention. Make the target idempotent or keep a processed-key store; note that the REST invoke retries HTTP 504 three times by default (this can be disabled) and that replay creates a new instance from the start.", "design-heuristic", ["adapter.rest.retry-504", "errors.replay", "sample.parking-lot"]))
    if req.get("errorHandling", {}).get("onTransientFailure") == "retry":
        out.append(_item("rec.retry", "reliability", "For transient failures use the documented invoke retry logic (projects: while loop with scope and fault handler, defaults 3 attempts and 5 s wait, fault types cannot be selected) and avoid large retry counts; for scheduled for-each loops 'Enable Retry' retries a branch up to three times.", "oracle-documented", ["retry.invoke-logic", "actions.foreach.retry"]))
    if "invoke" in kinds and not model["integration"].get("globalFaultHandler"):
        out.append(_item("rec.fault.global", "fault-handling", "Consider a global fault handler to return business faults to the caller or to log before the error hospital; it needs an invoke connection, ends in Re-throw Fault (or Stop to swallow the error), and exposes the fault name, faulted action and flow id.", "oracle-documented", ["actions.global-fault-handler", "fault.global.content", "fault.global.runtime"]))
    if any(c["adapter"].get("family") in ("erpCloud", "scmCloud") for c in model.get("connections", [])) and any(n.get("operation", "").startswith("Import Bulk") for n, _ in items):
        out.append(_item("rec.fbdi.callback", "reliability", "FBDI completion is reported by a business event: implement and test the callback integration (and its recovery) as part of this solution.", "oracle-documented", ["fusion.fbdi.invoke", "fusion.fbdi.callback"]))
    return out


def check(model: dict, req: dict | None = None, kb: KnowledgeBase | None = None) -> dict:
    kb = kb or KnowledgeBase()
    req = req or {}
    require_valid(model, "workflow.schema.json", "workflow model")      # mandatory
    findings: list[dict] = []
    for p in validate_model(model):
        findings.append(_item("chk.structure", "structure", p, "design-heuristic", severity="error"))
    items = _all(model)
    nodes = [n for n, _ in items]

    # extraction completeness / unsupported constructs
    unknown = [n for n in nodes if n["kind"] == "unknown"]
    diag = [d for d in model.get("diagnostics", []) if d["level"] in ("warning", "error")]
    incomplete = bool(unknown or [d for d in diag if d["level"] == "error"])
    if unknown:
        findings.append(_item("chk.unsupported", "extraction", "Unsupported constructs present (%s): these are drawn as unknown actions and are NOT analysed." % ", ".join(sorted({n["provenance"].get("rawType", "?") for n in unknown})), "design-heuristic", severity="warning", where=[n["id"] for n in unknown]))
    for d in diag:
        findings.append(_item("chk.diagnostic", "extraction" if model["source"]["type"] == "iar" else "design", d["message"], "design-heuristic", severity=d["level"], where=[d["nodeRef"]] if d.get("nodeRef") else None))

    top = model["flow"]["nodes"]
    if not top or top[0]["kind"] not in TRIGGER_KINDS:
        findings.append(_item("chk.trigger", "structure", "The flow does not start with a trigger action.", "design-heuristic", severity="error"))
    mep = model["integration"].get("messageExchangePattern")
    if mep == "sync" and not any(n["kind"] in ("return", "callback", "stop") for n in nodes):
        findings.append(_item("chk.sync-end", "structure", "Synchronous pattern but no Return/Callback/Stop action: the trigger would not receive a response.", "oracle-documented", ["actions.end-actions"], severity="warning"))
    for c in model.get("connections", []):
        if c.get("status") == "unverified" or c["adapter"].get("family") == "unknown":
            findings.append(_item("chk.adapter-unverified", "adapters", "Connection '%s': adapter is not verified by the knowledge base; confirm in Oracle's adapter list." % c.get("displayName", c["id"]), "design-heuristic", severity="warning"))
    open_needs = [n["id"] for n in nodes if n.get("needs")]
    if open_needs:
        findings.append(_item("chk.open-items", "design", "%d element(s) still have open items (see 'needs'); the design is not ready to build." % len(open_needs), "design-heuristic", severity="warning", where=open_needs))
    unguarded = [n["id"] for n, c in items if n["kind"] == "invoke" and not _scope_with_handler(c) and not any(x.get("kind") == "faultHandler" for x in c)]
    if unguarded:
        findings.append(_item("chk.unguarded", "fault-handling", "Invoke(s) not covered by a scope fault handler.", "design-heuristic", ["actions.scope"], where=unguarded))
    for n, cs in items:                                # a scope around a loop ends the loop at the first failed record
        if n["kind"] == "forEach" and any(c.get("kind") == "invoke" for x, _ in walk(n.get("nodes", [])) for c in [x]) \
                and not any(c.get("kind") == "scope" for x, _ in walk(n.get("nodes", [])) for c in [x]) \
                and any(c.get("kind") == "scope" and c.get("faultHandlers") for c in cs):
            findings.append(_item("chk.scope-outside-loop", "fault-handling", "The fault-handling scope surrounds the For each loop '%s' instead of sitting inside it. A failed record is handled, but the loop ends and processing continues after the scope. This is correct only for an 'abort the run' policy; for skip-and-continue move the scope into the loop body." % n["label"]["text"], "design-heuristic", ["actions.scope", "fault.scope.outcome"], severity="warning", where=[n["id"]]))
    if req.get("errorHandling", {}).get("recovery") == "resubmitFailedInstances" and (mep == "sync" or model["integration"].get("style") == "scheduledOrchestration"):
        findings.append(_item("chk.recovery-conflict", "recovery", "Requirement asks for resubmission, which is not possible for synchronous flows or scheduled flows with parameters.", "oracle-documented", ["errors.resubmit"], severity="error"))
    # --- documented structural rules (Phase 5)
    PAR_OK = {"map", "scope", "switch", "logger", "notification", "invoke"}
    for n, cs in items:
        if n["kind"] == "parallel":
            if len(n.get("branches", [])) > 5:
                findings.append(_item("chk.parallel-branches", "structure", "Parallel action '%s' has %d branches; at most five are allowed." % (n["label"]["text"], len(n["branches"])), "oracle-documented", ["actions.parallel", "limits.parallel"], severity="error", where=[n["id"]]))
            if any(c.get("kind") in ("forEach", "while", "parallel") for c in cs):
                findings.append(_item("chk.parallel-nesting", "structure", "Parallel action '%s' is placed inside a loop or another parallel action, which is not allowed." % n["label"]["text"], "oracle-documented", ["actions.parallel"], severity="error", where=[n["id"]]))
            bad = sorted({x["kind"] for b in n.get("branches", []) for x, _ in walk(b["nodes"]) if x["kind"] not in PAR_OK | {"forEach", "while"}})
            if bad:
                findings.append(_item("chk.parallel-content", "structure", "Action kinds %s are not in the documented list of actions allowed in a parallel branch (map, scope, switch, logger, JavaScript, B2B, notification, invoke)." % ", ".join(bad), "oracle-documented", ["actions.parallel"], severity="error", where=[n["id"]]))
        if n["kind"] == "forEach" and (n.get("x") or {}).get("parallel") and model["integration"].get("style") != "scheduledOrchestration":
            findings.append(_item("chk.foreach-parallel", "structure", "'Process items in parallel' is offered only in schedule integrations.", "oracle-documented", ["actions.foreach.parallel"], severity="error", where=[n["id"]]))
        if n.get("operation") == "SubmitJobwithOutput":
            findings.append(_item("chk.deprecated-op", "adapters", "SubmitJobwithOutput is being deprecated; the documentation names ExportBulkData instead.", "oracle-documented", ["adapter.erp.restrictions"], severity="warning", where=[n["id"]]))
        if n["kind"] == "stageFile" and n.get("operation") in (None, "Read", "Read Entire File"):
            mb = req.get("volume", {}).get("maxFileSizeMB")
            if mb is not None and mb >= 100:
                findings.append(_item("chk.stagefile-size", "limits", "Read Entire File is limited to 100 MB (documented guidance: under 10 MB); the stated maximum file is %s MB. Use Read File in Segments." % mb, "oracle-documented", ["limits.stage-file", "stagefile.read-entire"], severity="error", where=[n["id"]]))
            elif mb is not None and mb >= 10:
                findings.append(_item("chk.stagefile-size", "limits", "Read Entire File is documented for files under 10 MB; the stated maximum file is %s MB. Use Read File in Segments." % mb, "oracle-documented", ["stagefile.read-entire", "stagefile.read-segments"], severity="warning", where=[n["id"]]))
    conn_family = {c["id"]: c["adapter"].get("family") for c in model.get("connections", [])}
    for n, _ in items:
        txt = ((n.get("description") or "") + " " + (n.get("operation") or "") + " " + n["label"]["text"]).lower()
        if n["kind"] == "invoke" and conn_family.get(n.get("connectionRef")) in ("erpCloud", "scmCloud", "hcmCloud") and "download" in txt and not (n.get("operation") or "").startswith("ERPIntegrationService::"):
            findings.append(_item("chk.ucm-download", "adapters", "'%s' appears to download a file through a Fusion adapter connection; the ERP Cloud and HCM Cloud adapters do not support downloading files from UCM. Use a different documented path (for example a REST or SOAP connection to the Fusion service) and confirm it." % n["label"]["text"], "oracle-documented", ["adapter.erp.files", "adapter.hcm.restrictions"], severity="warning", where=[n["id"]]))
    vol = req.get("volume", {})
    if mep == "sync" and vol.get("expectedRunMinutes", 0) > 5:
        findings.append(_item("chk.sync-duration", "limits", "Expected run time %s min exceeds the 5-minute limit for synchronous flows." % vol["expectedRunMinutes"], "oracle-documented", ["limits.flow-duration"], severity="error"))
    elif mep == "sync" and vol.get("expectedRunMinutes", 0) > 2:
        findings.append(_item("chk.sync-duration", "limits", "Expected run time %s min exceeds the recommended ~2 minutes for synchronous flows." % vol["expectedRunMinutes"], "oracle-documented", ["design.sync-async"], severity="warning"))
    if model["integration"].get("style") == "scheduledOrchestration" and vol.get("expectedRunMinutes", 0) > 360:
        findings.append(_item("chk.schedule-duration", "limits", "Expected run time exceeds the 6-hour limit for scheduled instances.", "oracle-documented", ["limits.schedule"], severity="error"))
    for c in model.get("connections", []):
        t = c["adapter"].get("type", ""); fam = c["adapter"].get("family")
        if c.get("access") == "privateEndpoint" and c["usage"] == "trigger" and fam in ("rest", "soap"):
            findings.append(_item("chk.private-trigger", "network", "Connection '%s': private endpoints are not supported for %s triggers." % (c.get("displayName", c["id"]), fam.upper()), "oracle-documented", ["adapter.rest.private" if fam == "rest" else "adapter.soap.restrictions"], severity="error"))
        if c.get("access") == "privateEndpoint" and c["usage"] == "trigger" and fam in ("erpCloud", "scmCloud", "hcmCloud"):
            findings.append(_item("chk.private-events", "network", "Connection '%s': business events are not supported through private endpoints." % c.get("displayName", c["id"]), "oracle-documented", ["adapter.erp.private"], severity="error"))
        if c.get("access") == "connectivityAgent" and any(h for n, _ in items for h in n.get("faultHandlers", []) if h["match"]["type"] == "namedFault"):
            findings.append(_item("chk.agent-named-fault", "fault-handling", "Connection '%s' uses the connectivity agent: named fault handlers are not processed for agent-based invokes; use the default handler." % c.get("displayName", c["id"]), "oracle-documented", ["fault.scope.agent"], severity="warning"))
        if c.get("access") == "unknown" and any(e.get("reachable") == "private" and e["system"] == c.get("displayName") for e in req.get("sources", []) + req.get("targets", [])):
            findings.append(_item("chk.access-undecided", "network", "Connection '%s' is private but neither a private endpoint nor the connectivity agent has been chosen." % c.get("displayName", c["id"]), "oracle-documented", ["private-endpoint.adapters", "agent.adapters"], severity="warning"))
    for e in req.get("sources", []):
        if e.get("kind") == "ftpServer" and vol.get("maxFileSizeMB", 0) > 1024:
            findings.append(_item("chk.ftp-size", "limits", "Largest file %s MB exceeds the documented 1 GB FTP read limit." % vol["maxFileSizeMB"], "oracle-documented", ["adapter.ftp.size"], severity="error"))
    ver = model["source"].get("oicVersion")
    used = {r for n in nodes for r in n.get("kbRefs", [])} | {r for c in model.get("connections", []) for r in c.get("kbRefs", [])}
    for r in sorted(used):
        if kb.get(r):
            ap = kb.applicability(r, ver)
            if ap["applicable"] is False:
                findings.append(_item("chk.version", "version", "KB entry %s: %s" % (r, "; ".join(ap["notes"])), "oracle-documented", [r], severity="warning"))
        else:
            findings.append(_item("chk.kbref-missing", "structure", "kbRef %r does not exist in the knowledge base." % r, "design-heuristic", severity="error"))
    sev = {f["severity"] for f in findings}
    status = "errors" if "error" in sev else ("incomplete" if incomplete else ("warnings" if "warning" in sev else ("info-only" if findings else "no-findings")))
    return {
        "status": status,
        "findings": findings,
        "checksPerformed": ["JSON Schema validation (mandatory)", "structural invariants (unique ids, connection references)", "trigger/response structure", "fault-handler coverage of invokes",
                            "unsupported-construct and extraction-completeness scan", "adapter verification against the knowledge base", "requirement vs documented-behaviour conflicts (when requirements supplied)", "knowledge-base version applicability"],
        "checksNotPerformed": ["runtime behaviour, performance and throughput", "correctness of field mappings (unless a mapping specification is checked separately)", "limits not present in the knowledge base (see knowledge-base gaps)",
                               "tenant configuration, permissions, network and certificates", "business correctness of the requirements themselves"],
        "knowledgeBaseGaps": kb.gaps,
        "disclaimer": "This is an automated review against a limited, cited knowledge base. 'no-findings' does not mean the design is correct or defect-free; it must still be built, tested and reviewed in an Oracle Integration instance.",
    }
