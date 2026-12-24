"""Implementation guide (Markdown) generated from a workflow model.  Content comes from the model, the knowledge base and
(optionally) requirements / mapping results.  Unknowns are written as TBD, never invented."""
from __future__ import annotations

import datetime as _dt

from .kb import KnowledgeBase
from .review import check, recommend, walk
from .scenarios import build as build_scenarios
from .schemas import require_valid

GROUP = {  # documented palette groups (knowledge base entry actions.palette)
    "assign": "Actions", "map": "Actions", "stageFile": "Actions", "logger": "Actions", "notification": "Actions", "wait": "Actions", "dataStitch": "Actions",
    "forEach": "Logic", "parallel": "Logic", "scope": "Logic", "switch": "Logic", "while": "Logic",
    "callLocalIntegration": "Call", "publish": "Call", "callProcess": "Call", "function": "Call",
    "return": "End", "callback": "End", "stop": "End", "rethrow": "Error Handling", "throwNewFault": "Error Handling", "raiseError": "Error Handling",
}
NAME = {"map": "Map", "stageFile": "Stage File", "logger": "Logger", "forEach": "For each", "scope": "Scope", "return": "Return", "switch": "Switch", "while": "While",
        "parallel": "Parallel", "assign": "Assign", "notification": "Notification", "wait": "Wait", "stop": "Stop", "callback": "Callback"}


def _flat(nodes, depth=0):
    for n in nodes:
        yield n, depth
        yield from _flat(n.get("nodes", []), depth + 1)
        for b in n.get("branches", []):
            yield from _flat(b.get("nodes", []), depth + 1)
        for h in n.get("faultHandlers", []):
            yield {"_handler": h}, depth + 1
            yield from _flat(h["nodes"], depth + 2)


def generate(model: dict, req: dict | None = None, mapping_spec: dict | None = None, mapping_report: dict | None = None,
             kb: KnowledgeBase | None = None, diagram: str | None = None, pattern: dict | None = None) -> tuple[str, dict]:
    require_valid(model, "workflow.schema.json", "workflow model")
    kb = kb or KnowledgeBase()
    req = req or {}
    review = check(model, req, kb)
    recs = recommend(model, req, kb)
    scen = build_scenarios(model, req, mapping_report)
    integ = model["integration"]
    used: dict[str, None] = {}

    def cite(refs):
        out = []
        for r in refs:
            if kb.get(r):
                used[r] = None
                out.append("[%s]" % r)
        return " ".join(out)

    L: list[str] = []
    w = L.append
    src = model["source"]["type"]
    w("# %s — implementation guide" % integ["name"])
    w("")
    w("> **DRAFT, generated %s from %s.** This guide has not been validated in an Oracle Integration instance. Items marked **TBD**, **UNVERIFIED** or *to confirm* must be resolved before relying on them. Statements marked `[kb-id]` are paraphrases of Oracle documentation listed in section 10; everything else is derived from the model or is a design judgement and says so." %
      (_dt.date.today().isoformat(), "an extracted integration archive" if src == "iar" else "requirements"))
    w("")
    w("**Review status:** `%s` — %d finding(s), %d recommendation(s). See section 8." % (review["status"], len(review["findings"]), len(recs)))
    w("")
    w("## 1. Summary")
    if integ.get("description"): w("- **Purpose:** %s" % integ["description"])
    w("- **Integration style:** %s" % integ["style"])
    w("- **Message exchange:** %s" % ("not applicable (scheduled run, no caller)" if integ["style"] == "scheduledOrchestration" and integ.get("messageExchangePattern", "unknown") == "unknown" else integ.get("messageExchangePattern", "unknown")))
    if integ.get("identifier"): w("- **Identifier / version:** %s %s" % (integ["identifier"], integ.get("version", "")))
    w("- **Target Oracle Integration version:** %s" % (model["source"].get("oicVersion") or "TBD (not stated)"))
    if diagram: w("- **Diagram:** `%s` (HTML with embedded SVG; export SVG/PNG from its toolbar)" % diagram)
    if pattern:
        w("- **Design pattern:** `%s` — %s (authority: **%s**; see section 6 for constraints)" % (pattern["id"], pattern["name"], {"kb": "documented sequence", "design-heuristic": "design heuristic built from documented blocks", "official-sample": "modelled on an Oracle sample"}.get(pattern["authority"], pattern["authority"])))
    w("")
    w("## 2. Flow at a glance")
    w("")
    w("| # | Action | Kind | Connection | Status |")
    w("|---|---|---|---|---|")
    i = 0
    for n, d in _flat(model["flow"]["nodes"]):
        if "_handler" in n:
            h = n["_handler"]; w("| | %s*Fault handler* %s | | | |" % ("&nbsp;" * 4 * d, "(%s)" % (h["match"].get("faultName") or h["match"]["type"]))); continue
        i += 1
        w("| %d | %s%s | %s | %s | %s |" % (i, "&nbsp;" * 4 * d, n["label"]["text"], n["kind"], n.get("connectionRef", ""), n.get("status", "extracted")))
    gfh = integ.get("globalFaultHandler")
    if gfh:
        w("| | **Global fault handler** (%s) | | | |" % (gfh["match"].get("faultName") or gfh["match"]["type"]))
        for n, d in _flat(gfh["nodes"], 1):
            if "_handler" in n: continue
            w("| | %s%s | %s | %s | %s |" % ("&nbsp;" * 4 * d, n["label"]["text"], n["kind"], n.get("connectionRef", ""), n.get("status", "extracted")))
    w("")
    w("## 3. Prerequisites: connections")
    w("")
    w("| Connection | Adapter | Used as | Evidence | Access | Documented security options |")
    w("|---|---|---|---|---|---|")
    for c in model["connections"]:
        pol = {"rest": "adapter.rest.trigger-security" if c["usage"] == "trigger" else "adapter.rest.invoke-security", "ftp": "adapter.ftp.protocols", "oracle-erp-cloud": "adapter.erp.security", "oracle-hcm-cloud": "adapter.hcm.security", "soap": "adapter.soap.security"}.get(c["adapter"].get("type"))
        stmt = kb.get(pol)["statement"] if pol and kb.get(pol) else "TBD - not covered by the knowledge base; see Oracle's adapter guide"
        sup = c.get("support", {})
        ev = "extracted from archive" if model["source"]["type"] == "iar" else "documentation: %s; archive type id %s" % (sup.get("documentation", "?"), "observed" if sup.get("archiveTypeObserved") else "not observed")
        w("| %s (%s) | %s | %s | %s | %s | %s %s |" % (c.get("displayName", c["id"]), c["id"], c["adapter"].get("type", "?"), c["usage"], ev, c.get("access", "n/a"), stmt, cite([pol]) if pol else ""))
    w("")
    w("Create each connection under Integrations > Connections, choose a security policy from the options above, and test it. **Do not record credentials in this document, in mappings or in logs.**")
    w("")
    w("## 4. Build steps")
    w("")
    w("Open Integrations, create an integration of the style in section 1, then add actions in the order below. Actions come from the canvas action groups documented in %s. Adapter-specific screens are not reproduced here; follow the linked adapter guide for each connection." % cite(["actions.palette"]))
    w("")
    step = 0
    for n, d in _flat(model["flow"]["nodes"]):
        if "_handler" in n:
            h = n["_handler"]
            w("%s- **Fault handler** (%s): add the actions listed below inside the scope's fault handler. *TBD: whether the default or a named fault handler applies is not documented in the knowledge base.*" % ("  " * d, h["match"].get("faultName") or h["match"]["type"]))
            continue
        step += 1
        k = n["kind"]
        where = {"trigger": "the trigger connection", "scheduleTrigger": "a schedule", "eventTrigger": "the event trigger", "invoke": "an invoke"}.get(k)
        head = "Add %s '%s'" % (where, n["label"]["text"]) if where else "Add action **%s** (%s group) named '%s'" % (NAME.get(k, k), GROUP.get(k, "see palette"), n["label"]["text"])
        line = "%s- **Step %d.** %s." % ("  " * d, step, head)
        det = []
        if n.get("connectionRef"):
            c = next(c for c in model["connections"] if c["id"] == n["connectionRef"]); det.append("connection **%s**" % c.get("displayName", c["id"]))
        if n.get("operation"): det.append("operation **%s**" % n["operation"])
        if n.get("iterator"): det.append("iterate over `%s`" % n["iterator"])
        if n.get("mapTarget"): det.append("produce the request for **%s**" % n["mapTarget"])
        if n.get("name") and n["name"] != n["label"]["text"]: det.append("action name `%s`" % n["name"])
        if det: line += " Configure: " + "; ".join(det) + "."
        if n.get("kbRefs"): line += " " + cite(n["kbRefs"])
        w(line)
        for need in n.get("needs", []):
            w("%s  - **TBD:** %s" % ("  " * d, need))
    w("")
    if gfh:
        w("- **Global fault handler** — open it with the 'View Global Fault Handler' icon on the canvas %s. It starts with a Re-throw Fault action that does not answer the trigger; add the actions below before it. The integration needs at least one invoke connection for a global fault handler to be available." % cite(["actions.global-fault-handler", "fault.global.content"]))
        for n, d in _flat(gfh["nodes"], 1):
            if "_handler" in n: continue
            step += 1
            line = "%s- **Step %d.** Add action **%s** named '%s'." % ("  " * d, step, NAME.get(n["kind"], n["kind"]), n["label"]["text"])
            if n.get("kbRefs"): line += " " + cite(n["kbRefs"])
            w(line)
            for need in n.get("needs", []): w("%s  - **TBD:** %s" % ("  " * d, need))
    w("")
    w("Finally save, activate, and test (section 7).")
    w("")
    w("## 5. Source-to-target mappings")
    w("")
    if mapping_spec:
        rep = mapping_report or {}
        w("Verification result: **%s** (%s verified, %s unverified). %s" % (rep.get("status", "not run"), rep.get("counts", {}).get("verified", "?"), rep.get("counts", {}).get("unverified", "?"), rep.get("note", "")))
        w("")
        w("| Id | Source | Target | Rule | Detail |")
        w("|---|---|---|---|---|")
        for m in mapping_spec["mappings"]:
            w("| %s | %s%s | %s%s | %s | %s |" % (m["id"], m["source"]["catalog"], m["source"]["path"], m["target"]["catalog"], m["target"]["path"], m.get("rule", "direct"), m.get("detail", "")))
        for i2 in rep.get("issues", []):
            w("- *%s* (%s): %s" % (i2["code"], i2["severity"], i2["message"]))
    else:
        w("**No mapping specification supplied: all mappings are UNVERIFIED.** Provide a schema or sample for each endpoint (XSD, WSDL, OpenAPI, sample JSON/XML, CSV header), build catalogs with `field_catalog.py`, and verify a mapping specification with `check_mapping.py`.")
        for n, _ in _flat(model["flow"]["nodes"]):
            if n.get("kind") == "map": w("- Map producing **%s** (`%s`): TBD" % (n.get("mapTarget", "?"), n["id"]))
    w("")
    w("## 6. Fault handling, recovery and security")
    w("")
    if pattern:
        w("**Constraints of the chosen pattern** %s" % cite(pattern.get("kbRefs", [])))
        w("")
        for c in pattern["constraints"]: w("- %s" % c)
        w("")
    for cat in ("fault-handling", "recovery", "security", "performance", "observability"):
        rs = [r for r in recs if r["category"] == cat]
        if not rs: continue
        w("**%s**" % cat.replace("-", " ").title()); w("")
        for r in rs:
            w("- %s *(%s)* %s" % (r["text"], r["authority"], cite(r["kbRefs"])))
        w("")
    w("## 7. Functional test scenarios")
    w("")
    w("'Basis' says where each expected result comes from: *documented* (Oracle documentation, cited), *model-derived*, *inferred-from-documentation*, or *to-confirm-at-runtime* (nothing in the sources states it; record the observed result).")
    w("")
    for s in scen:
        w("### %s — %s (%s priority)" % (s["id"], s["title"], s["priority"]))
        w("*Objective:* %s" % s["objective"]); w("")
        w("*Preconditions:*"); [w("- %s" % p) for p in s["preconditions"]]; w("")
        w("*Steps:*"); [w("%d. %s" % (k + 1, t)) for k, t in enumerate(s["steps"])]; w("")
        w("*Expected result:*"); [w("- %s — *%s* %s" % (e["text"], e["basis"], cite(e["kbRefs"]))) for e in s["expected"]]; w("")
    w("## 8. Architecture review")
    w("")
    w("Status: **%s**." % review["status"]); w("")
    for f in review["findings"]:
        w("- **%s** `%s` — %s%s" % (f["severity"], f["id"], f["text"], (" (nodes: %s)" % ", ".join(f["nodes"])) if f.get("nodes") else ""))
    w(""); w("Checks performed: " + "; ".join(review["checksPerformed"]) + "."); w("")
    w("**Not checked:** " + "; ".join(review["checksNotPerformed"]) + "."); w("")
    w("> " + review["disclaimer"]); w("")
    w("## 9. Open items and assumptions")
    w("")
    open_items = [(n["label"]["text"], x) for n, _ in _flat(model["flow"]["nodes"] + (gfh["nodes"] if gfh else [])) if "_handler" not in n for x in n.get("needs", [])]
    for lab, x in open_items: w("- %s: %s" % (lab, x))
    for d in model.get("diagnostics", []):
        if d["message"].startswith("open item for pattern"): w("- %s" % d["message"][0].upper() + d["message"][1:])
    for q in req.get("openQuestions", []): w("- Open question: %s" % q)
    for a in req.get("assumptions", []): w("- Assumption: %s" % a)
    if not open_items and not req.get("openQuestions") and not req.get("assumptions"): w("- none recorded")
    w("")
    w("Knowledge-base gaps (researched but not found; do not fill from memory):")
    for g in review["knowledgeBaseGaps"]: w("- %s" % g)
    w("")
    w("## 10. Sources")
    w("")
    w("Retrieved from docs.oracle.com; verification level shows how the page was read. The documentation is continuously updated; confirm each point against the release you run.")
    w("")
    for r in used:
        e = kb.get(r)
        w("- `[%s]` %s — [%s](%s), retrieved %s, *%s*%s%s" % (r, e["statement"], e["source"]["title"], e["source"]["url"], e["source"]["retrieved"], e["verification"],
                                                              ", from OIC %s" % e["appliesFrom"] if e.get("appliesFrom") else "", " — caveat: " + " ".join(e["caveats"]) if e.get("caveats") else ""))
    return "\n".join(L) + "\n", {"review": review, "recommendations": recs, "scenarios": scen}
