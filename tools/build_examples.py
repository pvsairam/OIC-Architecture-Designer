#!/usr/bin/env python3
"""Regenerate docs/examples/*: run the real pipeline on each example's requirements and write the README from the results.

  python tools/build_examples.py            rebuild docs/examples in place
  python tools/build_examples.py --check    rebuild into a temporary folder and fail if the committed files differ (used by the tests)

Standard library only. The PNG diagrams are produced separately by tools/render_png.py (needs Playwright and a Chromium-based browser).
Every sample file under docs/examples is ILLUSTRATIVE: field names are invented for the example and are not Oracle schemas."""
from __future__ import annotations

import argparse
import difflib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIX = ROOT / "oic-architecture-designer" / "tests" / "fixtures" / "scenarios"
PIPE = "oic-architecture-designer/scripts/oic_pipeline.py"
DESIGN = "oic-architecture-designer/scripts/oic_design.py"

# name overrides give each illustrative integration a business name; everything else is copied unchanged from the tested fixtures
EXAMPLES = [
    {
        "dir": "01-supplier-creation-rest", "title": "Supplier creation through REST",
        "runs": [{"key": "main", "fixture": "erp-02-supplier-rest-sync", "name": "Supplier onboarding API", "mapping": "mapping.json"}],
        "samples": {"supplier_request.json": "mappings/supplier_request.json", "supplier_target.json": "mappings/supplier_target.json",
                    "mapping.json": "mappings/erp-02-supplier-rest-sync.mapping.json"},
        "business": "A supplier portal needs to create a supplier in Oracle Fusion ERP Cloud and get an answer straight away. The integration is called with a REST request and returns the result to the portal.",
        "prompt": "Design an Oracle Integration flow for a supplier portal. The portal calls a REST endpoint with a supplier name, tax identifier and contact email. Create the supplier in Oracle Fusion ERP through its REST resources and return the result in the same call. Use OAuth with JWT user assertion for Fusion. Retry transient failures, notify support on failure, and treat the supplier data as internal. I have a sample request and a sample of the Fusion payload I plan to send.",
        "inputs": ["The business requirement (above).", "A sample request and a sample target payload (`supplier_request.json`, `supplier_target.json`). **Illustrative data with invented field names.** Replace them with your real request and with the schema or sample from your Fusion environment.", "A mapping specification (`mapping.json`) that pairs the two samples."],
        "limits": ["The field names in the samples and the mapping are invented for this example. They are not Oracle's supplier schema. The mapping report therefore proves only that the pairs exist in the two samples you supplied.",
                   "The skill does not name a Fusion REST resource or endpoint. Choose the operation in the ERP Cloud adapter wizard against your own instance.",
                   "Retry and the failure notification are requested but not drawn. Both appear as incomplete implementation items."],
    },
    {
        "dir": "02-ap-invoice-import-fbdi", "title": "Accounts payable invoice import with FBDI",
        "runs": [{"key": "main", "fixture": "erp-01-ap-invoices-fbdi", "name": "Nightly supplier invoice import", "mapping": "mapping.json"}],
        "samples": {"ap_invoice_header.csv": "mappings/ap_invoice_header.csv", "illustrative_target_template.csv": "mappings/illustrative_target_template.csv",
                    "mapping.json": "mappings/erp-01-ap-invoices-fbdi.mapping.json"},
        "business": "A partner drops one supplier invoice file on an SFTP server every night. Finance wants the invoices loaded into Oracle Payables with file-based data import (FBDI), and wants to know when the import finishes.",
        "prompt": "Every night at 01:00 UTC a partner leaves a CSV of supplier invoices (up to 40 MB, about 50,000 records) on an SFTP server. Load it into Oracle Fusion Payables with FBDI. I have the CSV header. If a run fails, notify finance and keep the file so it can be reprocessed. Do not fail over to partial loads. The data is confidential.",
        "inputs": ["The business requirement (above).", "The CSV header of the partner file (`ap_invoice_header.csv`) and a target template (`illustrative_target_template.csv`). **Both are illustrative.** Use your real file header and the FBDI template for your release.", "A mapping specification (`mapping.json`)."],
        "limits": ["The skill designs the transfer, not the FBDI data. The real FBDI template, control file and column rules must come from Oracle's documentation for your release.",
                   "The completion callback is a separate integration that this design does not draw. The guide lists it as a prerequisite.",
                   "Files of 10 MB or more cannot use Read Entire File, so the design reads the file in segments."],
    },
    {
        "dir": "03-employee-import-hdl", "title": "Employee data import with HCM Data Loader",
        "runs": [{"key": "main", "fixture": "hcm-01-workers-hdl", "name": "Monthly employee data load"}],
        "samples": {},
        "business": "HR receives a monthly worker file from a partner on SFTP and loads it into Oracle HCM Cloud with HCM Data Loader (HDL).",
        "prompt": "On day 2 of each month at 02:00 UTC, pick up the worker file (CSV, up to 25 MB, about 30,000 records) from the partner SFTP server and load it into Oracle HCM Cloud with HCM Data Loader. Authenticate to HCM with OAuth JWT user assertion. If anything fails, stop the run, notify HR and keep the file for reprocessing. The data is confidential. I do not have a schema for the file yet.",
        "inputs": ["The business requirement (above).", "No file metadata was provided. The skill therefore leaves mappings as **UNVERIFIED** and says so in the guide."],
        "limits": ["HDL data files have a Oracle-defined structure. The skill does not generate HDL business-object files or field lists.",
                   "No mapping was supplied, so no field-level check was possible.",
                   "Notification and recovery are requested but not drawn. Both appear as incomplete implementation items."],
    },
    {
        "dir": "04-bi-publisher-report-to-sftp", "title": "BI Publisher report delivery to SFTP",
        "runs": [{"key": "request", "fixture": "erp-04-bip-extract", "name": "Payables register report request", "suffix": "-1-request"},
                 {"key": "deliver", "fixture": "erp-05-bip-deliver", "name": "Payables register report delivery", "suffix": "-2-deliver"}],
        "samples": {},
        "business": "Finance needs the payables register report from Oracle ERP Cloud written to a finance SFTP folder every morning. The report runs in ERP Cloud, so the work is split into two integrations: one that starts the report and one that delivers the output after ERP Cloud signals completion.",
        "prompt": "Every morning at 06:00 UTC run the payables register report in Oracle Fusion ERP through BI Publisher. When the export finishes, fetch the output (up to 30 MB) and write it to the finance SFTP folder. Notify support on failure and retry transient errors. The data is confidential.",
        "inputs": ["The business requirement (above), described as two requirement files because the pattern uses two integrations.", "No report path, parameters or output format were supplied. The skill does not invent them."],
        "limits": ["The report path, report parameters and output format are not provided and are not invented. They remain open items.",
                   "The delivery integration reads the report output through a separate REST connection. The knowledge base records that downloading files from UCM is not supported through the ERP Cloud adapter, so the design does not use it for the download.",
                   "The two designs are generated separately. The skill does not check that the callback of the second matches the event raised by the first."],
    },
    {
        "dir": "05-employee-routing-switch", "title": "Employee change routing with a Switch",
        "runs": [{"key": "main", "fixture": "hcm-06-country-routing", "name": "Employee change routing"}],
        "samples": {},
        "business": "A portal sends employee changes. US employees go to Oracle HCM, UK employees go to a payroll API, and every other country goes to a review queue.",
        "prompt": "A portal sends employee change messages to a REST endpoint and waits for the answer. Route them by country: US to Oracle HCM (REST, OAuth JWT user assertion), UK to a UK payroll REST API, any other country to a review queue REST API. A failure should stop the call, notify support and be handled manually. Employee data is restricted.",
        "inputs": ["The business requirement (above) with two routing rules and an Otherwise route.", "No schemas were supplied, so mappings are **UNVERIFIED**."],
        "limits": ["The routing conditions are written as text (`country = US`). The real expression must be built in the Switch expression builder against your payload.",
                   "The skill proposes one security policy list per adapter from Oracle's documentation. It does not choose a policy for you.",
                   "Notification, recovery and retry are requested but not drawn. All three appear as incomplete implementation items."],
    },
    {
        "dir": "06-incomplete-requirements", "title": "Incomplete requirements (the skill stops and asks)",
        "runs": [{"key": "main", "fixture": "neg-01-incomplete", "name": "Incomplete request"}],
        "samples": {}, "blocked": True,
        "business": "Someone writes: connect Fusion to another system. That is not enough to design anything.",
        "prompt": "Connect Fusion to another system.",
        "inputs": ["Almost nothing. The requirement names no trigger, no mechanism for Fusion and no kind for the other system."],
        "limits": ["No architecture is produced. That is the intended behaviour: guessing would produce a plausible but unfounded design."],
    },
    {
        "dir": "07-unsupported-pattern", "title": "A pattern Oracle's limits do not allow (the skill stops and explains)",
        "runs": [{"key": "main", "fixture": "neg-03-huge-ftp-file", "name": "Oversized file transfer"}],
        "samples": {}, "blocked": True,
        "business": "A partner sends a single 3 GB file over SFTP that must be processed record by record.",
        "prompt": "Read a 3 GB CSV from an SFTP server every night and create each record in a REST API.",
        "inputs": ["The requirement states a maximum file size of 3,072 MB."],
        "limits": ["The documented FTP read limit is 1 GB, so the skill refuses to draw a design that would break it. It asks how the file can be split or transferred differently.",
                   "The skill checks limits it has documented. It does not know your tenancy's actual limits."],
    },
]


def run(cmd, cwd):
    env = dict(os.environ, PYTHONUTF8="1")
    p = subprocess.run([sys.executable, "-I"] + cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return p.returncode, p.stderr.strip()


def load(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf8"))


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in r) + " |")
    return "\n".join(out)


def build_example(ex, base: pathlib.Path):
    d = base / ex["dir"]
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    for dest, src in ex["samples"].items():
        shutil.copyfile(FIX / src, d / dest)
    multi = len(ex["runs"]) > 1
    sections, run_meta = [], []
    for r in ex["runs"]:
        req = load(FIX / (r["fixture"] + ".requirements.json"))
        req["name"] = r["name"]
        rfile = "requirements%s.json" % r.get("suffix", "")
        (d / rfile).write_text(json.dumps(req, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
        out = "output%s" % r.get("suffix", "")
        args = [PIPE, "requirements", str((d / rfile).relative_to(base.parents[1]).as_posix()), "-o", str((d / out).relative_to(base.parents[1]).as_posix())]
        if r.get("mapping"):
            args += ["--mapping", str((d / r["mapping"]).relative_to(base.parents[1]).as_posix())]
        code, err = run(args, base.parents[1])
        run_meta.append({"run": r, "req": req, "rfile": rfile, "out": out, "code": code, "err": err, "args": args})
    return d, run_meta


def readme(ex, d: pathlib.Path, metas):
    blocked = ex.get("blocked")
    L = []
    w = L.append
    w("# Example %s: %s" % (ex["dir"][:2], ex["title"]))
    w("")
    w("> Generated by `tools/build_examples.py` from the real pipeline. All names, systems and sample data are illustrative. The design is a proposal that has not been built or run in Oracle Integration.")
    w("")
    w("## Business requirement")
    w("")
    w(ex["business"])
    w("")
    w("## Prompt to invoke the skill")
    w("")
    w("Ask your assistant (with the skill installed):")
    w("")
    w("> " + ex["prompt"])
    w("")
    w("## Required inputs")
    w("")
    for i in ex["inputs"]:
        w("- " + i)
    w("")
    w("## requirements.json")
    w("")
    for m in metas:
        w("`%s`%s:" % (m["rfile"], " (%s)" % m["run"]["key"] if len(metas) > 1 else ""))
        w("")
        w("```json")
        w(json.dumps(m["req"], indent=2, ensure_ascii=False))
        w("```")
        w("")
    w("## Execution commands")
    w("")
    w("Run these from the repository root (the folder that contains `oic-architecture-designer/`). Output goes to a folder of your choice; the committed `%s/` folder is the reference result." % metas[0]["out"])
    w("")
    for m in metas:
        req_rel = "docs/examples/%s/%s" % (ex["dir"], m["rfile"])
        mapping = (" --mapping docs/examples/%s/%s" % (ex["dir"], m["run"]["mapping"])) if m["run"].get("mapping") else ""
        w("macOS and Linux:")
        w("")
        w("```bash")
        w("python3 %s check %s" % (DESIGN, req_rel))
        w("python3 %s requirements %s -o my-output/%s%s" % (PIPE, req_rel, ex["dir"], mapping))
        w("```")
        w("")
        w("Windows PowerShell:")
        w("")
        w("```powershell")
        w("python %s check %s" % (DESIGN, req_rel))
        w("python %s requirements %s -o my-output\\%s%s" % (PIPE, req_rel, ex["dir"], mapping.replace("/", "\\") if mapping else ""))
        w("```")
        w("")
    first = metas[0]
    if blocked:
        w("## What happens")
        w("")
        w("The pipeline exits with code **%d** (blocked) and writes `questions.json`. It does **not** write a diagram, a guide or test scenarios." % first["code"])
        w("")
        w("```text")
        w(first["err"].replace(str(ROOT), "<repo>").replace("\\", "/"))
        w("```")
        w("")
        q = load(d / first["out"] / "questions.json")
        w("### Questions the skill asks")
        w("")
        w(table(["Priority", "Question", "Why it matters"], [(x["priority"], x["question"], x["why"]) for x in q["questions"] if x["priority"] == "blocking"]))
        w("")
        w("Other (non-blocking) questions are listed in `%s/questions.json`: %d important, %d advisory." % (first["out"], q["counts"]["important"], q["counts"]["advisory"]))
        w("")
        w("## Expected output files")
        w("")
        w(table(["File", "Content"], [("`%s/questions.json`" % first["out"], "Ranked clarification questions with the documentation each one relies on.")]))
        w("")
    else:
        for m in metas:
            o = d / m["out"]
            title = " (%s)" % m["run"]["key"] if len(metas) > 1 else ""
            w("## Generated architecture diagram%s" % title)
            w("")
            w("![%s](diagram%s.png)" % (m["run"]["name"], m["run"].get("suffix", "")))
            w("")
            w("Open `%s/diagram.html` in any browser (it works offline). The SVG, PNG 2x and PNG 4x buttons in the top right export the picture." % m["out"])
            w("")
        w("## Expected output files")
        w("")
        files = [("workflow.json", "The workflow model that the diagram and guide are generated from. Validated against `schemas/workflow.schema.json`."),
                 ("diagram.html", "The diagram: one self-contained HTML file with embedded SVG."),
                 ("guide.md", "Implementation guide: connections, build steps, mappings, fault handling, test scenarios, review, open items and sources."),
                 ("test-scenarios.json", "The functional test scenarios in machine-readable form."),
                 ("review.json", "Review findings and recommendations, each marked as oracle-documented or design-heuristic."),
                 ("consistency.json", "Contradictions found between the requirements, model, guide, scenarios and review. An empty list means none were found by these checks, not that the design is right."),
                 ("design-report.json", "Why this pattern was chosen and which others were rejected."),
                 ("questions.json", "Clarification questions that remain open.")]
        if first["run"].get("mapping"):
            files.insert(3, ("mapping-report.json", "Result of checking the mapping specification against the supplied samples."))
        w(table(["File (in `%s/`)" % first["out"] + ("" if len(metas) == 1 else " and `output-2-deliver/`"), "Content"], [("`%s`" % a, b) for a, b in files]))
        w("")
        for m in metas:
            o = d / m["out"]
            rev = load(o / "review.json")["review"]
            cons = load(o / "consistency.json")["problems"]
            wf = load(o / "workflow.json")
            incomplete = [x["message"] for x in wf.get("diagnostics", []) if x["message"].startswith("Incomplete implementation item")]
            title = " (%s)" % m["run"]["key"] if len(metas) > 1 else ""
            w("## Implementation guide%s" % title)
            w("")
            w("[`%s/guide.md`](%s/guide.md) contains the full guide. Its sections: summary, flow at a glance, connection prerequisites, build steps, source-to-target mappings, fault handling and recovery and security, functional test scenarios, architecture review, open items, sources." % (m["out"], m["out"]))
            w("")
            sc = load(o / "test-scenarios.json")
            w("## Test scenarios%s" % title)
            w("")
            w("From `%s/test-scenarios.json`. The *basis* column says where each expected result comes from: `documented` (Oracle documentation in the knowledge base), `model-derived` (follows from the diagram) or `to-confirm-at-runtime` (can only be confirmed in a real instance)." % m["out"])
            w("")
            rows = []
            for s in sc:
                for i, e in enumerate(s["expected"]):
                    rows.append((s["id"] if i == 0 else "", s["title"] if i == 0 else "", e["text"], e["basis"]))
            w(table(["ID", "Scenario", "Expected result", "Basis"], rows))
            w("")
            w("## Expected results%s" % title)
            w("")
            w("- Pipeline exit code: **%d**%s." % (m["code"], " (done)" if m["code"] == 0 else " (see below)"))
            w("- `consistency.json`: **%d** problem(s) found." % len(cons))
            counts = {}
            for f in rev["findings"]:
                counts[f["severity"]] = counts.get(f["severity"], 0) + 1
            w("- Review status `%s`; findings: %s." % (rev["status"], ", ".join("%d %s" % (v, k) for k, v in sorted(counts.items())) or "none"))
            if incomplete:
                w("- **Incomplete implementation items.** The requirements ask for these, but the diagram does not contain them. They are reported, not hidden:")
                for x in incomplete:
                    w("  - " + x.replace("Incomplete implementation item: ", ""))
            else:
                w("- No incomplete implementation items were reported.")
            w("")
    w("## Known limitations")
    w("")
    for x in ex["limits"]:
        w("- " + x)
    w("- Nothing here has been run in an Oracle Integration instance. See [limitations](../../../oic-architecture-designer/references/limitations.md).")
    w("")
    return "\n".join(L)


def build_all(base: pathlib.Path):
    base.mkdir(parents=True, exist_ok=True)
    summary = []
    for ex in EXAMPLES:
        d, metas = build_example(ex, base)
        for m in metas:
            expect = 3 if ex.get("blocked") else 0
            if m["code"] != expect:
                raise SystemExit("example %s %s: exit code %s, expected %s\n%s" % (ex["dir"], m["run"]["key"], m["code"], expect, m["err"]))
        (d / "README.md").write_text(readme(ex, d, metas), encoding="utf8", newline="\n")
        summary.append((ex["dir"], [m["code"] for m in metas]))
    idx = ["# Examples", "",
           "Seven reproducible examples. Five design an integration; two show that the skill stops safely when the requirements are incomplete or break a documented limit.",
           "Every file is produced by `python tools/build_examples.py` from the real pipeline, and a test fails if the committed files drift.",
           "Sample data is illustrative. Field names in samples are invented and are not Oracle schemas.", "",
           table(["Example", "What it shows", "Result"], [
               ("[%s](%s/README.md)" % (e["dir"], e["dir"]), e["title"], "stops with questions" if e.get("blocked") else "design, guide, test scenarios") for e in EXAMPLES]), "",
           "Large contact sheets of the 24 generated ERP, HCM and SCM scenarios are in the [gallery](../gallery.md).", ""]
    (base / "README.md").write_text("\n".join(idx), encoding="utf8", newline="\n")
    return summary


def tree(p: pathlib.Path):
    return {str(f.relative_to(p)).replace("\\", "/"): f.read_bytes().replace(b"\r\n", b"\n") for f in sorted(p.rglob("*")) if f.is_file() and f.suffix != ".png"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    target = ROOT / "docs" / "examples"
    if not a.check:
        keep = {f: f.read_bytes() for f in target.rglob("*.png")} if target.exists() else {}
        print(build_all(target))
        for f, b in keep.items():
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
        return 0
    with tempfile.TemporaryDirectory() as t:
        tmp = pathlib.Path(t) / "docs" / "examples"
        # the generator addresses files relative to the folder two levels above the examples folder
        shutil.copytree(ROOT / "oic-architecture-designer", pathlib.Path(t) / "oic-architecture-designer", ignore=shutil.ignore_patterns("__pycache__"))
        build_all(tmp)
        a1, b1 = tree(tmp), tree(target)
        bad = [k for k in sorted(set(a1) | set(b1)) if a1.get(k) != b1.get(k)]
        for k in bad[:20]:
            print("DIFFERENT:", k)
            if k in a1 and k in b1 and k.endswith((".md", ".json")):
                for line in list(difflib.unified_diff(b1[k].decode("utf8").splitlines(), a1[k].decode("utf8").splitlines(), "committed", "rebuilt", lineterm="", n=0))[:8]:
                    print("   ", line)
        print("examples up to date" if not bad else "examples are STALE: run python tools/build_examples.py")
        return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
