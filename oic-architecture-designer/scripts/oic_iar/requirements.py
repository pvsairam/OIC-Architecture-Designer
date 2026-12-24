"""Requirement completeness analysis: what must be asked before an architecture can be trusted."""
from __future__ import annotations

from .schemas import require_valid

FUSION = {"erpCloud", "hcmCloud", "scmCloud"}
PRIORITY = {"blocking": 0, "important": 1, "advisory": 2}


def _q(rid, pri, question, why, refs=(), field=None):
    return {"id": rid, "priority": pri, "question": question, "why": why, "kbRefs": list(refs), "field": field}


def analyse(req: dict) -> dict:
    """Validate (mandatory) and analyse a requirements document. Deterministic; no guessing."""
    require_valid(req, "requirements.schema.json", "requirements")
    qs: list[dict] = []
    trig = req.get("trigger") or {"type": "unknown"}
    ttype = trig.get("type", "unknown")
    sources, targets = req.get("sources", []), req.get("targets", [])
    proc, vol, err, sec = req.get("processing", {}), req.get("volume", {}), req.get("errorHandling", {}), req.get("security", {})
    resp = req.get("responseMode", "unknown")
    iteration = proc.get("iteration", "unknown")

    if ttype == "unknown":
        qs.append(_q("trigger.type", "blocking", "How is the integration started: REST call, schedule, file arrival, or a business event?", "The trigger decides the integration style, recovery options and adapter roles.", field="trigger.type"))
    if ttype == "schedule" and not trig.get("frequency"):
        qs.append(_q("trigger.frequency", "blocking", "How often should it run (and in which time zone)?", "A scheduled integration needs a schedule definition.", field="trigger.frequency"))
    if ttype == "event" and trig.get("connectivity") == "privateEndpoint" and trig.get("systemKind") in ("erpCloud", "scmCloud"):
        qs.append(_q("trigger.private-events", "blocking", "Business events from Oracle ERP/SCM Cloud cannot be received through a private endpoint. How should the event source be reached?", "Documented limitation of the ERP Cloud adapter (it also covers SCM and Procurement events).", ["adapter.erp.private", "adapter.erp.scope"], "trigger.connectivity"))
    if ttype == "event" and not (trig.get("eventName") and trig.get("system")):
        qs.append(_q("trigger.event", "blocking", "Which system raises the event, and what is the event name?", "Event triggers are tied to an adapter that publishes that event.", ["adapter.erp.private"], "trigger.eventName"))
    action_only = any(t.get("mechanism") in ("ess", "bip") for t in targets)      # operation-only flows (run a job / report) need no data source
    if not sources and ttype not in ("rest", "soap", "event") and not action_only:
        qs.append(_q("sources.none", "blocking", "Which system or file does the data come from?", "No source was given.", field="sources"))
    if not targets:
        qs.append(_q("targets.none", "blocking", "Which system receives the data?", "No target was given.", field="targets"))

    for role, eps in (("source", sources), ("target", targets)):
        for i, ep in enumerate(eps):
            who = "%s '%s'" % (role, ep["system"])
            if ep.get("kind", "unknown") in ("unknown", "other"):
                qs.append(_q("%s.%d.kind" % (role, i), "blocking", "What kind of endpoint is the %s (REST API, SOAP service, SFTP/FTP server, Oracle ERP Cloud, database, ...)?" % who, "The adapter cannot be selected, or its capabilities checked, without it.", field="%ss[%d].kind" % (role, i)))
            md = ep.get("metadata", {})
            if not md.get("provided") or md.get("kind", "none") == "none":
                qs.append(_q("%s.%d.metadata" % (role, i), "important", "Can you provide the schema or a sample for the %s (XSD/WSDL/OpenAPI, or a sample JSON/XML/CSV header)?" % who, "Source-to-target mappings can only be verified against real field metadata; without it they stay unverified.", field="%ss[%d].metadata" % (role, i)))
            if ep.get("dataFormat", "unknown") == "unknown":
                qs.append(_q("%s.%d.format" % (role, i), "important", "What data format does the %s use (JSON, XML, CSV, fixed width, binary)?" % who, "Determines schema handling and whether Stage File applies.", field="%ss[%d].dataFormat" % (role, i)))
            if not ep.get("auth"):
                qs.append(_q("%s.%d.auth" % (role, i), "important", "How does the %s authenticate (basic, OAuth flavour, key, certificate, ...)?" % who, "Each adapter offers a fixed set of security policies; the connection cannot be designed without it.", ["adapter.rest.invoke-security", "adapter.ftp.protocols", "adapter.erp.security"], "%ss[%d].auth" % (role, i)))
            if ep.get("reachable", "unknown") == "unknown":
                qs.append(_q("%s.%d.reach" % (role, i), "important", "Is the %s reachable from the internet, or only from a private network?" % who, "Private endpoints and the connectivity agent have adapter-specific restrictions.", ["adapter.rest.private", "adapter.ftp.access", "adapter.erp.private"], "%ss[%d].reachable" % (role, i)))
            if ep.get("kind") == "ftpServer" and "maxFileSizeMB" not in vol:
                qs.append(_q("volume.file", "important", "What is the largest file expected (MB)?", "Stage File 'Read Entire File' is documented for files under 10 MB; FTP polling for up to 1 GB.", ["stagefile.read-entire", "adapter.ftp.size"], "volume.maxFileSizeMB"))
            if ep.get("kind") in FUSION:
                if ep.get("mechanism", "unknown") == "unknown":
                    qs.append(_q("%s.%d.mechanism" % (role, i), "blocking", "How should data move %s Oracle Fusion for the %s: REST/SOAP service call, file-based import (FBDI/HDL), ESS job, BI Publisher report, business event, HCM extract or Atom feed?" % ("into" if role == "target" else "out of", who), "Each mechanism uses a different adapter operation and has different volume, callback and recovery behaviour.", ["adapter.erp.operations", "adapter.hcm.operations", "fusion.fbdi.invoke"], "%ss[%d].mechanism" % (role, i)))
                if "recordsPerRun" not in vol and role == "target" and ep.get("mechanism", "unknown") in ("restApi", "soap", "fbdi", "hdl", "unknown"):
                    qs.append(_q("volume.records", "important", "How many records per run?", "Volume decides between service calls and bulk (file-based) loading.", ["fusion.fbdi.invoke", "adapter.hcm.operations"], "volume.recordsPerRun"))
            if ep.get("kind") in (FUSION | {"restApi"}) and role == "source" and proc.get("pagination", "unknown") == "unknown":
                qs.append(_q("%s.%d.pagination" % (role, i), "important", "Can the %s return more records than one page (must the integration read several pages)?" % who, "Fusion REST collections are paged with limit/offset and hasMore; a loop is needed when data spans pages.", ["fusion.rest.pagination"], "processing.pagination"))
            if ep.get("kind") in ("hcmCloud", "scmCloud") and ep.get("reachable") == "private" and ttype == "event":
                qs.append(_q("%s.%d.private-events" % (role, i), "blocking", "Business events are not supported through private endpoints. How should the %s be reached for events?" % who, "Documented limitation of the ERP Cloud adapter (events include SCM and Procurement).", ["adapter.erp.private"], "%ss[%d].reachable" % (role, i)))

    if ttype in ("rest", "soap") and resp == "unknown":
        qs.append(_q("responseMode", "blocking", "Must the caller get the result immediately (synchronous) or is asynchronous processing acceptable?", "Only asynchronous faulted instances can be resubmitted; synchronous flows cannot.", ["errors.resubmit"], "responseMode"))
    if iteration == "unknown" and any(s.get("dataFormat") in ("csv", "xml", "json", "fixedWidth") for s in sources):
        qs.append(_q("processing.iteration", "important", "Is each record processed individually, or is the whole payload handled as one batch?", "Selects between a For each loop and a single call.", ["actions.foreach"], "processing.iteration"))
    if ttype in ("rest", "soap") and vol.get("expectedRunMinutes", 0) > 5 and resp == "synchronous":
        qs.append(_q("sync.duration", "blocking", "A synchronous flow is limited to 5 minutes (about 2 minutes is the recommended ceiling). Can the work be made asynchronous?", "Synchronous flows are cut off after 5 minutes (HTTP 502).", ["limits.flow-duration", "design.sync-async"], "responseMode"))
    if ttype in ("rest", "soap") and vol.get("expectedRunMinutes", 0) > 2 and resp == "synchronous" and vol.get("expectedRunMinutes", 0) <= 5:
        qs.append(_q("sync.duration.soft", "important", "Expected run time exceeds about two minutes for a synchronous flow. Should the long work run asynchronously behind an immediate response?", "Oracle recommends modelling flows over about two minutes as asynchronous.", ["design.sync-async", "design.sync-vs-async"], "responseMode"))
    if ttype == "schedule" and vol.get("expectedRunMinutes", 0) > 360:
        qs.append(_q("schedule.duration", "blocking", "A scheduled run is terminated after 6 hours. How can the work be split into shorter runs?", "Documented service limit.", ["limits.schedule", "limits.flow-duration"], "volume.expectedRunMinutes"))
    for i, ep in enumerate(sources):
        if ep.get("kind") == "ftpServer" and vol.get("maxFileSizeMB", 0) > 1024:
            qs.append(_q("volume.file.too-large", "blocking", "The largest file (%s MB) exceeds the documented 1 GB FTP read limit. How can it be split or transferred differently?" % vol["maxFileSizeMB"], "FTP adapter: schema-less reads up to 1 GB.", ["adapter.ftp.size", "limits.adapters.ftp"], "volume.maxFileSizeMB"))
    if iteration == "perRecord" and proc.get("duplicatePrevention", "unknown") == "unknown":
        qs.append(_q("processing.duplicates", "important", "What must happen if the same record is delivered twice (skip, overwrite, reject)? Is there a natural unique key?", "The documentation read describes no built-in duplicate prevention for integrations; de-duplication is a design decision (and the REST adapter retries HTTP 504 three times by default).", ["adapter.rest.retry-504"], "processing.duplicatePrevention"))
    if err.get("onTransientFailure", "unknown") == "unknown" and any(t.get("kind") in {"restApi", "soapService"} | FUSION for t in targets):
        qs.append(_q("err.transient", "advisory", "Should transient target failures (timeouts, HTTP 5xx) be retried, and how many times?", "Retry logic is available for invokes in projects (default 3 attempts, 5 s wait) and the REST adapter retries HTTP 504 by default.", ["retry.invoke-logic", "adapter.rest.retry-504"], "errorHandling.onTransientFailure"))
    if proc.get("routing") and any(not r.get("targetSystem") for r in proc["routing"]):
        qs.append(_q("routing.target", "important", "Which target receives each routing rule?", "A route without a target cannot be designed.", ["actions.switch"], "processing.routing"))
    if proc.get("fanOut") == "parallel" and len(targets) > 5:
        qs.append(_q("fanout.branches", "blocking", "Parallel delivery supports at most five branches; %d targets were given. How should they be grouped?" % len(targets), "Documented limit of the Parallel action.", ["actions.parallel", "limits.parallel"], "targets"))
    if proc.get("fanOut") == "parallel" and iteration == "perRecord":
        qs.append(_q("fanout.loop", "important", "A Parallel action cannot be placed inside a loop. Should records be fanned out by a child integration instead?", "Documented restriction of the Parallel action.", ["actions.parallel"], "processing.fanOut"))
    if iteration == "perRecord":
        if err.get("onRecordFailure", "unknown") == "unknown":
            qs.append(_q("err.record", "blocking", "If one record fails, should processing continue with the next, stop the run, or retry?", "Defines the fault handling inside the loop.", ["actions.scope", "fault.aggregation"], "errorHandling.onRecordFailure"))
        if proc.get("ordering", "unknown") == "unknown":
            qs.append(_q("processing.ordering", "advisory", "Does the processing order of records matter?", "Parallel processing in a For each is only safe if it does not.", ["actions.foreach.parallel"], "processing.ordering"))
        if proc.get("idempotency", "unknown") == "unknown":
            qs.append(_q("processing.idempotency", "advisory", "Can the target accept the same record twice without harm (idempotent)?", "Relevant for retries and re-runs.", field="processing.idempotency"))
    if err.get("recovery", "unknown") == "unknown":
        qs.append(_q("err.recovery", "important", "How should failures be recovered (resubmit failed instances, reprocess the file, manual, none)?", "Resubmission is manual, asynchronous-only and limited to ten attempts.", ["errors.resubmit"], "errorHandling.recovery"))
    if err.get("recovery") == "resubmitFailedInstances" and (resp == "synchronous" or ttype == "schedule"):
        qs.append(_q("err.conflict", "blocking", "Resubmission was requested, but synchronous flows cannot be resubmitted and scheduled flows with schedule parameters are nonrecoverable. Which recovery approach do you want?", "Requirement conflicts with documented behaviour.", ["errors.resubmit"], "errorHandling.recovery"))
    if "notify" not in err:
        qs.append(_q("err.notify", "advisory", "Who should be notified when a run fails?", "Needed to decide on a Notification action.", ["actions.notification"], "errorHandling.notify"))
    if sec.get("dataClassification", "unknown") == "unknown":
        qs.append(_q("sec.class", "important", "How sensitive is the data (public, internal, confidential, restricted)?", "Drives tracing level and payload logging recommendations (Audit/Debug can expose payloads).", ["tracing.levels"], "security.dataClassification"))
    if not req.get("oicVersion"):
        qs.append(_q("oicVersion", "advisory", "Which Oracle Integration version/release is the target instance?", "Some documented behaviour is version-specific.", field="oicVersion"))
    qs.sort(key=lambda q: (PRIORITY[q["priority"]], q["id"]))
    counts = {p: sum(1 for q in qs if q["priority"] == p) for p in PRIORITY}
    status = "needs-clarification" if counts["blocking"] else ("ready-with-assumptions" if counts["important"] else "ready")
    return {"status": status, "counts": counts, "questions": qs,
            "note": "'ready' means no known gaps in the checks above, not that the requirements are correct or complete in every respect."}
