"""Functional test scenarios derived from the workflow model (and requirements / mapping when supplied)."""
from __future__ import annotations

from .review import walk

DOC, MODEL, INFER, CONFIRM = "documented", "model-derived", "inferred-from-documentation", "to-confirm-at-runtime"


def _e(text, basis, refs=()):
    return {"text": text, "basis": basis, "kbRefs": list(refs)}


def build(model: dict, req: dict | None = None, mapping_report: dict | None = None) -> list[dict]:
    req = req or {}
    sc: list[dict] = []
    items = list(walk(model["flow"]["nodes"]))
    nodes = [n for n, _ in items]
    conns = {c["id"]: c for c in model.get("connections", [])}
    mep = model["integration"].get("messageExchangePattern", "unknown")
    scheduled = model["integration"].get("style") == "scheduledOrchestration" or any(n["kind"] == "scheduleTrigger" for n in nodes)
    seq = [n["label"]["text"] for n in model["flow"]["nodes"]]

    def add(sid, title, pri, objective, pre, steps, exp):
        sc.append({"id": sid, "title": title, "priority": pri, "objective": objective, "preconditions": pre, "steps": steps, "expected": exp})

    base_pre = ["All connections in the guide are created and tested in the target environment.", "The integration is activated with Production tracing unless a test needs more detail."]
    add("TS-01", "End-to-end happy path", "high", "Valid input flows through every action in order.", base_pre + ["A representative valid input (message or file) is available."],
        ["Start the integration (%s)." % ("run the schedule or use 'Submit now'" if scheduled else "call the trigger endpoint"), "Watch the run in Monitoring > Integrations > Instances.", "Compare the data received by each target with the input."],
        [_e("The instance completes and the actions execute in the designed order: %s." % " -> ".join(seq), MODEL),
         _e("The target system holds the expected data.", CONFIRM)])
    for n, ctx in items:
        if n["kind"] == "forEach":
            add("TS-%s-0" % n["id"], "%s: no records" % n["label"]["text"], "medium", "An empty input must not fail the run.", base_pre,
                ["Provide an input whose repeating element is empty."], [_e("The loop body executes zero times, because the iteration count comes from the selected element.", INFER, ["actions.foreach"]), _e("The instance finishes without error.", CONFIRM)])
            n_rec = req.get("volume", {}).get("recordsPerRun")
            add("TS-%s-N" % n["id"], "%s: representative volume%s" % (n["label"]["text"], " (%d records)" % n_rec if n_rec else ""), "high", "All records are processed.", base_pre + ["Test data with the expected number of records."],
                ["Run with the volume test data.", "Count records at the source and at the target."],
                [_e("Source and target record counts match, or every difference is explained by a logged skip.", MODEL),
                 _e("In Production tracing, actions inside loops are not logged, so reconcile on the target side or use a non-production Debug run (up to 1000 iterations are traced).", DOC, ["tracing.levels"])])
        if n["kind"] == "scope" and n.get("faultHandlers"):
            for h in n["faultHandlers"]:
                has_logger = any(x["kind"] == "logger" for x, _ in walk(h["nodes"]))
                fault = h["match"].get("faultName")
                add("TS-%s-F" % h["id"], "%s: failure inside the scope" % n["label"]["text"], "high", "A failing action inside the scope is handled by its fault handler.", base_pre + ["A way to force a failure (invalid credential, unreachable endpoint, or a rejected record)."],
                    ["Force the failure in an action inside the scope.", "Run the integration.", "Open the instance and its activity stream."],
                    [_e("The fault handler%s executes." % (" for %s" % fault if fault else ""), MODEL),
                     *([_e("The logger message appears in the activity stream.", DOC, ["actions.logger"])] if has_logger else []),
                     _e("What happens after the handler finishes (loop continues, run ends, fault returned) matches the requirement.", CONFIRM)])
        if n["kind"] == "while":
            add("TS-%s-X" % n["id"], "%s: exit condition and ceiling" % n["label"]["text"], "high", "The loop ends and cannot run away.", base_pre,
                ["Run with data that satisfies the exit condition on the first pass.", "Run with data that never satisfies it (in a non-production instance)."],
                [_e("The loop exits as soon as its condition is met.", MODEL), _e("A while loop stops after 5,000 iterations and scheduled runs are terminated after 6 hours.", DOC, ["limits.loops", "limits.flow-duration"]), _e("The integration ends in a controlled state when the ceiling is hit.", CONFIRM)])
        if n["kind"] == "switch":
            for b in n.get("branches", []):
                add("TS-%s-%s" % (n["id"], b["id"]), "%s: %s" % (n["label"]["text"], b["label"]["text"]), "high", "Each route is taken for matching input.", base_pre,
                    ["Send input that %s." % (("satisfies: " + b["condition"]) if b.get("condition") else "matches no routing expression" if b.get("isOtherwise") else "selects this route")],
                    [_e("Only the actions of this branch run%s." % (" (the 'otherwise' branch is taken only if no routing expression resolves to true)" if b.get("isOtherwise") else ""), DOC if b.get("isOtherwise") else MODEL, ["actions.switch"] if b.get("isOtherwise") else [])])
        if n["kind"] == "parallel":
            add("TS-%s-P" % n["id"], "%s: all branches" % n["label"]["text"], "high", "All branches finish before the flow continues.", base_pre,
                ["Run with all targets available.", "Make one target fail (non-production)."],
                [_e("The main flow resumes only after every branch has finished.", DOC, ["actions.parallel.faults"]), _e("A failing branch has no branch-specific fault handler; the failure is handled by a scope inside the branch or the global fault handler.", DOC, ["actions.parallel.faults"]), _e("Targets that succeeded are not rolled back.", CONFIRM)])
        if n["kind"] == "wait":
            add("TS-%s-W" % n["id"], "%s: wait interval" % n["label"]["text"], "low", "The wait does not exceed the run time.", base_pre, ["Run once and compare timestamps in the activity stream."],
                [_e("The wait cannot exceed the total running time of the integration.", DOC, ["actions.wait"])])
        if n["kind"] == "invoke" and n.get("operation", "").startswith("ERPIntegrationService::getEssJobStatus"):
            add("TS-%s-ESS" % n["id"], "ESS job status polling", "high", "Polling ends when the job reaches a final state.", base_pre, ["Submit a short job.", "Submit a failing job (non-production)."],
                [_e("getEssJobStatus is invoked repeatedly until the status is final, then the execution details are downloaded.", DOC, ["fusion.ess.non-fbdi"]), _e("Failure status is handled as designed.", CONFIRM)])
        if n["kind"] == "invoke" and (n.get("operation") or "").startswith("Import Bulk Data"):
            add("TS-%s-FBDI" % n["id"], "FBDI import and completion callback", "high", "The import completes and the callback fires.", base_pre + ["The callback integration is active."],
                ["Upload a valid ZIP (CSV and manifest/properties).", "Upload a ZIP with a bad row."],
                [_e("Completion is reported through an ERP business event handled by the callback integration.", DOC, ["fusion.fbdi.invoke"]), _e("Rejected rows are visible in the import job output.", CONFIRM)])
        if n["kind"] == "stageFile" and n.get("operation") in (None, "Read"):
            add("TS-%s-SZ" % n["id"], "%s: file size boundary" % n["label"]["text"], "medium", "Behaviour around the documented 10 MB guidance for Read Entire File.", base_pre,
                ["Run with a file just under 10 MB.", "Run with a file above 10 MB."], [_e("Files under 10 MB are read in full; for larger files the documentation directs you to Read File in Segments.", DOC, ["stagefile.read-entire", "stagefile.read-segments"]), _e("Actual behaviour of this action above 10 MB in your instance.", CONFIRM)])
    for c in conns.values():
        if c["usage"] == "trigger" and c["adapter"].get("type") == "rest":
            add("TS-%s-AUTH" % c["id"], "Trigger rejects unauthenticated calls", "high", "The trigger is protected.", base_pre,
                ["Call the endpoint without credentials.", "Call it with invalid credentials."], [_e("The call is rejected and no instance runs.", CONFIRM), _e("The trigger offers Basic Auth, OAuth token-based or JWT-based authentication over HTTPS.", DOC, ["adapter.rest.trigger-security"])])
            add("TS-%s-413" % c["id"], "Trigger payload above the service limit", "medium", "Oversized requests are refused cleanly.", base_pre + ["The payload limit for your instance (Service Limits page)."],
                ["Send a structured payload larger than the limit."], [_e("The request is rejected with HTTP 413.", DOC, ["adapter.rest.limits"])])
    if mep in ("async", "fireAndForget") and not scheduled:
        add("TS-REC", "Resubmit a failed asynchronous instance", "high", "Recovery works as documented.", base_pre + ["A faulted, recoverable instance."],
            ["Open Errors, select the failed instance and resubmit.", "Repeat until the resubmission count would exceed ten."], [_e("Resubmission is manual and the instance is tracked on its details page.", DOC, ["errors.resubmit"]), _e("An eleventh resubmission is not possible.", DOC, ["errors.resubmit"])])
    if mep == "sync":
        add("TS-SYNC-ERR", "Caller behaviour on failure", "high", "The caller receives a defined result when processing fails.", base_pre,
            ["Force a failure in the target call.", "Observe the response to the caller."], [_e("The response follows the designed fault contract.", CONFIRM), _e("The failed synchronous instance cannot be resubmitted from Errors.", DOC, ["errors.resubmit"])])
    if scheduled:
        add("TS-RERUN", "Re-run after a failed scheduled run", "high", "The documented limitation on recovery is handled by design.", base_pre,
            ["Fail a scheduled run.", "Apply the chosen recovery approach (%s)." % req.get("errorHandling", {}).get("recovery", "to be defined")], [_e("Scheduled flows with schedule parameters cannot be resubmitted, so the chosen re-run path must restore the same outcome.", DOC, ["errors.resubmit"]), _e("No record is lost or duplicated by the re-run.", CONFIRM)])
    gfh = model["integration"].get("globalFaultHandler")
    if gfh:
        ends_stop = any(x["kind"] == "stop" for x, _ in walk(gfh.get("nodes", [])))
        add("TS-GFH", "Global fault handler", "high", "A failure outside any scope reaches the global fault handler.", base_pre + ["A way to force a failure in an action that is not inside a scope."],
            ["Force the failure.", "Open the instance and its activity stream."],
            [_e("The global fault handler runs only because the flow failed.", DOC, ["fault.global.runtime"]),
             _e("If the handler handles the error (ends in Stop) the instance shows as Succeeded and nothing reaches the error hospital; if it ends in Re-throw Fault the error goes to the error hospital.", DOC, ["fault.global.runtime", "actions.rethrow"]),
             _e("The handler ends in %s, which matches the requirement." % ("Stop" if ends_stop else "Re-throw Fault or another action"), CONFIRM)])
    add("TS-SEC-TRACE", "No sensitive payloads in the activity stream", "medium", "Production tracing does not expose payload data.", base_pre,
        ["Run with sensitive test data at Production tracing.", "Inspect the activity stream and downloaded logs."], [_e("Audit and Debug record payloads and could expose sensitive data; Production does not record loop contents.", DOC, ["tracing.levels"])])
    if mapping_report:
        for i in mapping_report.get("issues", []):
            if i["code"] == "type-mismatch":
                add("TS-MAP-%s" % i["mapping"], "Mapping %s: type conversion" % i["mapping"], "medium", "Converted values are correct.", base_pre, ["Run with boundary values for this field."], [_e(i["message"] + ".", MODEL), _e("Converted values are correct for boundary and invalid inputs.", CONFIRM)])
    return sc
