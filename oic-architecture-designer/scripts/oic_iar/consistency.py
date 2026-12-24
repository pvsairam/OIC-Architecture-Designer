"""Cross-artefact consistency checks for one generated bundle (requirements -> model -> guide -> scenarios -> review).

These checks look for contradictions BETWEEN artefacts. They do not prove the design is right."""
from __future__ import annotations

import re

from .kb import KnowledgeBase
from .review import walk


def _labels(model):
    out = []
    for n, _ in walk(model["flow"]["nodes"]):
        out.append(n)
    return out


def check_bundle(req: dict, model: dict, guide_md: str, bundle: dict, mapping_spec: dict | None = None, kb: KnowledgeBase | None = None, pattern: dict | None = None) -> list[dict]:
    kb = kb or KnowledgeBase()
    f: list[dict] = []
    def bad(code, msg): f.append({"code": code, "message": msg})
    nodes = _labels(model)
    conns = model["connections"]
    scen = bundle["scenarios"]
    rev = bundle["review"]
    recs = bundle["recommendations"]
    sid = {s["id"] for s in scen}
    first = model["flow"]["nodes"][0]["kind"] if model["flow"]["nodes"] else None
    trig = (req.get("trigger") or {}).get("type")

    # C1 trigger and style agree with the requirement
    exp_first = {"schedule": "scheduleTrigger", "rest": "trigger", "soap": "trigger", "event": "eventTrigger"}.get(trig)
    if exp_first and first != exp_first: bad("trigger-mismatch", "requirement trigger %r but flow starts with %r" % (trig, first))
    exp_style = {"schedule": "scheduledOrchestration", "rest": "appDrivenOrchestration", "soap": "appDrivenOrchestration", "event": "appDrivenOrchestration"}.get(trig)
    if exp_style and model["integration"]["style"] != exp_style: bad("style-mismatch", "style %s does not fit trigger %s" % (model["integration"]["style"], trig))
    mep = {"synchronous": "sync", "asynchronous": "async", "none": "fireAndForget"}.get(req.get("responseMode"))
    if mep and model["integration"].get("messageExchangePattern") != mep: bad("mep-mismatch", "response mode %s vs model %s" % (req.get("responseMode"), model["integration"].get("messageExchangePattern")))
    if req.get("responseMode") == "synchronous" and not any(n["kind"] in ("return", "stop", "callback") for n in nodes): bad("sync-no-return", "synchronous requirement without a Return/Stop/Callback")
    # C2 endpoints appear as connections / are explicitly omitted
    names = {c.get("displayName") for c in conns}
    diag = " ".join(d["message"] for d in model.get("diagnostics", []))
    for e in req.get("sources", []) + req.get("targets", []):
        if e["system"] not in names and e["system"] not in diag and not any(e["system"] in (n.get("label", {}).get("text", "")) for n in nodes):
            bad("endpoint-missing", "endpoint %r is neither a connection nor mentioned as omitted" % e["system"])
    used = {n.get("connectionRef") for n in nodes}
    for c in conns:
        if c["id"] not in used: bad("unused-connection", "connection %s is not used by any node" % c["id"])
    # C3 iteration / volume reflected
    kinds = {n["kind"] for n in nodes}
    if req.get("processing", {}).get("iteration") == "perRecord" and "forEach" not in kinds: bad("loop-missing", "perRecord processing but no for-each")
    if req.get("processing", {}).get("iteration") in ("batch", "none") and "forEach" in kinds: bad("loop-unexpected", "%s processing but the design loops" % req["processing"]["iteration"])
    mb = req.get("volume", {}).get("maxFileSizeMB")
    for n in nodes:
        if n["kind"] == "stageFile":
            op = n.get("operation")
            if op not in (None, "Read", "Read Entire File", "Read File in Segments"): continue          # zip/unzip/list/write have their own rules
            if mb is not None and mb >= 10 and op != "Read File in Segments": bad("stagefile-op", "file up to %s MB but stage file operation is %r" % (mb, op))
            if mb is not None and mb < 10 and op == "Read File in Segments": bad("stagefile-op", "file under 10 MB but segments chosen")
    if req.get("processing", {}).get("fanOut") == "parallel" and "parallel" not in kinds and len(req.get("targets", [])) > 1: bad("fanout-missing", "parallel fan-out requested but no Parallel action")
    if req.get("processing", {}).get("routing") and "switch" not in kinds: bad("routing-missing", "routing rules but no Switch")
    # C4 guide covers the model
    for n in nodes:
        t = n["label"]["text"]
        if t not in guide_md: bad("guide-missing-node", "node %r (%s) not described in the guide" % (t, n["id"]))
        if n.get("operation") and n["operation"] not in guide_md and n["kind"] != "stageFile": bad("guide-missing-op", "operation %r missing from the guide" % n["operation"])
    for c in conns:
        if c.get("displayName", c["id"]) not in guide_md: bad("guide-missing-connection", "connection %s missing from the guide" % c["id"])
    # C5 every cited KB id exists and documented items are cited
    cited = set(re.findall(r"`\[([a-z0-9.-]+)\]`", guide_md)) - {"kb-id"}
    for k in cited:
        if not kb.get(k): bad("kb-dangling", "guide cites unknown KB id %s" % k)
    for r in recs:
        if r["authority"] == "oracle-documented" and not r["kbRefs"]: bad("uncited-doc-claim", "%s claims oracle-documented without a KB reference" % r["id"])
        for k in r["kbRefs"]:
            if not kb.get(k): bad("kb-dangling", "recommendation %s cites unknown KB id %s" % (r["id"], k))
    for x in rev["findings"]:
        if x["authority"] == "oracle-documented" and not x["kbRefs"]: bad("uncited-doc-finding", "finding %s claims oracle-documented without a KB reference" % x["id"])
    for s in scen:
        for e in s["expected"]:
            if e["basis"] == "documented" and not e["kbRefs"]: bad("uncited-expectation", "%s has a documented expectation without KB references" % s["id"])
    # C6 scenarios follow the structure
    if any(n["kind"] == "forEach" for n in nodes) and not any(i.endswith("-0") for i in sid): bad("scenario-missing", "for-each without an empty-input scenario")
    if any(n.get("faultHandlers") for n in nodes) and not any(i.endswith("-F") for i in sid): bad("scenario-missing", "fault handler without a failure scenario")
    if model["integration"].get("messageExchangePattern") == "sync" and "TS-SYNC-ERR" not in sid: bad("scenario-missing", "synchronous flow without failure-behaviour scenario")
    if model["integration"]["style"] == "scheduledOrchestration" and "TS-RERUN" not in sid: bad("scenario-missing", "scheduled flow without re-run scenario")
    if "while" in kinds and not any(i.endswith("-X") for i in sid): bad("scenario-missing", "while loop without exit-condition scenario")
    if "switch" in kinds and sum(1 for i in sid if re.match(r"TS-n\d+-b\d+", i)) < 2: bad("scenario-missing", "switch without per-route scenarios")
    if "parallel" in kinds and not any(i.endswith("-P") for i in sid): bad("scenario-missing", "parallel without branch scenario")
    for s in scen:
        for step in s["steps"] + s["preconditions"]:
            if re.search(r"\bn\d+\b", step): bad("leaked-id", "scenario %s exposes internal ids" % s["id"])
    gfh = model["integration"].get("globalFaultHandler")
    if gfh:
        if "Global fault handler" not in guide_md: bad("guide-missing-gfh", "global fault handler is not described in the guide")
        if "TS-GFH" not in sid: bad("scenario-missing", "global fault handler without a scenario")
        for x, _ in walk(gfh.get("nodes", [])):
            if x["label"]["text"] not in guide_md: bad("guide-missing-node", "global fault handler node %r not in the guide" % x["label"]["text"])
    # C7 mapping artefacts
    maps = [n for n in nodes if n["kind"] == "map"]
    for n in maps:
        if not n.get("mapTarget"): bad("map-no-target", "map %s has no mapTarget" % n["id"])
    if mapping_spec:
        for m in mapping_spec["mappings"]:
            if "| %s |" % m["id"] not in guide_md: bad("guide-missing-mapping", "mapping %s missing from the guide" % m["id"])
    elif maps and "UNVERIFIED" not in guide_md: bad("mapping-claim", "mappings present without a spec but the guide does not say UNVERIFIED")
    if pattern:
        for c in pattern["constraints"]:
            if c not in guide_md: bad("guide-missing-constraint", "pattern constraint not shown in the guide: %s" % c[:60])
        for d in model.get("diagnostics", []):
            if d["message"].startswith("open item for pattern") and d["message"].split(": ", 1)[1] not in guide_md: bad("guide-missing-open-item", d["message"][:80])
    # C8 honest wording
    own = guide_md
    for e in kb.entries.values():                       # Oracle's own statements are quoted as documented, not our claims
        own = own.replace(e["statement"], "")
    own = re.sub(r"does not mean the design is correct or defect-free", "", own)
    if re.search(r"(?i)\bguarantee[sd]?\b|\bdefect[- ]free\b", own):
        bad("overclaim", "guide contains an over-claim")
    # C10 everything the requirements demand but the diagram lacks is reported, not hidden
    from .design import incomplete_items
    for item in incomplete_items(req, model):
        if item not in guide_md: bad("incomplete-item-unreported", "required but missing from the diagram, and not reported in the guide: %s" % item[:90])
    # C11 the connection table and the security recommendations must agree about what the KB documents
    rec_ids = {r["id"] for r in recs}
    for c in conns:
        has = [k for k in c.get("kbRefs", []) if k.rsplit(".", 1)[-1] in ("security", "trigger-security", "invoke-security", "protocols") and kb.get(k)]
        if has and "rec.security.unverified.%s" % c["id"] in rec_ids:
            bad("security-policy-discrepancy", "connection %r lists documented security options (%s) but the recommendations say they are not covered" % (c.get("displayName", c["id"]), has[0]))
    # C9 duplicated ids / dangling references inside the model are caught by validation; here: review status sanity
    if rev["status"] == "no-findings" and any(n.get("needs") for n in nodes): bad("review-optimistic", "review says no findings but open items exist")
    return f
