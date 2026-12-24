#!/usr/bin/env python3
"""selftest.py [--no-network] [--keep DIR]

Installation self-test: exercises the whole skill offline with bundled sample data (requirements check, design,
mapping verification, review, guide, scenarios, diagram, IAR extraction and hostile-archive rejection).
Exit code 0 = everything passed. Standard library only (Python 3.10+)."""
import argparse, io, json, os, pathlib, socket, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS  " if cond else "FAIL  ") + name + ((" - " + str(detail)) if detail else ""))
    ok = ok and bool(cond)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-network", action="store_true", help="fail on any socket connection (proves offline operation)")
    ap.add_argument("--keep", help="write the generated outputs to this directory")
    a = ap.parse_args()
    if a.no_network:
        def deny(*args, **kw): raise RuntimeError("network access attempted")
        socket.socket.connect = deny; socket.create_connection = deny
    check("python >= 3.10", sys.version_info >= (3, 10), sys.version.split()[0])
    from oic_iar.kb import KnowledgeBase
    from oic_iar.requirements import analyse
    from oic_iar.design import design
    from oic_iar.guide import generate
    from oic_iar.mapping import verify
    from oic_iar import fields
    from oic_iar.schemas import require_valid, ValidationFailed
    from oic_iar.extract import extract, ExtractError
    from oic_iar.archive import open_archive, ArchiveError
    from build_html import render_html

    kb = KnowledgeBase()
    check("knowledge base loads and validates", len(kb.entries) >= 100, "%d entries, %d gaps" % (len(kb.entries), len(kb.gaps)))
    S = ROOT / "assets" / "samples"
    req = json.loads((S / "sample-requirements.json").read_text(encoding="utf8"))
    an = analyse(req)
    check("requirements analysed", an["status"] in ("ready", "ready-with-assumptions"), an["status"])
    model, rep = design(req, kb)
    check("architecture designed", model is not None and rep["pattern"]["id"] == "file-to-api-per-record", rep.get("pattern", {}).get("id"))
    require_valid(model, "workflow.schema.json")
    check("model passes mandatory schema validation", True)
    spec = {"schemaVersion": "1.0.0", "catalogs": {"src": fields.from_csv_header((S / "source_header.csv").read_bytes(), "source_header.csv"),
            "tgt": fields.from_json_sample((S / "target_sample.json").read_bytes(), "target_sample.json")},
            "mappings": [{"id": "m1", "source": {"catalog": "src", "path": "/OrderId"}, "target": {"catalog": "tgt", "path": "/orderNumber"}, "rule": "direct"},
                         {"id": "m2", "source": {"catalog": "src", "path": "/Quantity"}, "target": {"catalog": "tgt", "path": "/quantity"}, "rule": "direct"}]}
    mrep = verify(spec)
    check("mapping verified against supplied metadata", mrep["counts"]["verified"] == 2 and mrep["status"] != "errors", mrep["status"])
    md, bundle = generate(model, req, spec, mrep, kb, diagram="diagram.html", pattern=rep["pattern"])
    check("guide generated with citations and disclaimer", "## 10. Sources" in md and "does not mean the design is correct" in md)
    check("review never claims defect-free", bundle["review"]["status"] != "no-findings" and "defect-free" in bundle["review"]["disclaimer"])
    check("test scenarios generated", len(bundle["scenarios"]) >= 6, len(bundle["scenarios"]))
    html = render_html(model)
    check("offline diagram built (fonts inlined, no external URLs)", "font/woff2;base64" in html and "src=\"http" not in html and "href=\"http" not in html)
    try:
        require_valid({"schemaVersion": "1.0.0"}, "workflow.schema.json"); bad = False
    except ValidationFailed:
        bad = True
    check("invalid model is rejected (fail closed)", bad)
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        iar = d / "t.iar"
        proj = "icspackage/project/SELFTEST_01.00.0000/PROJECT-INF/project.xml"
        xml = ('<?xml version="1.0"?><ns3:icsproject xmlns:ns2="p" xmlns:ns3="q" xmlns="f"><ns2:projectCode>SELFTEST</ns2:projectCode><ns2:projectVersion>01.00.0000</ns2:projectVersion>'
               '<ns2:projectName>SELFTEST</ns2:projectName><ns3:icsflow name="f"><application name="application_1"><role>source</role><adapter><type>app-adapter</type><code>X</code><name>Ep</name></adapter><mep>push-sync</mep></application>'
               '<orchestration><receive id="r0" refUri="application_1/o/o1"/><reply id="y0" refUri="application_1/o/i1"/></orchestration></ns3:icsflow></ns3:icsproject>')
        with zipfile.ZipFile(iar, "w") as z: z.writestr(proj, xml)
        m = extract(str(iar))
        check("IAR extraction works", [n["kind"] for n in m["flow"]["nodes"]] == ["trigger", "return"])
        evil = d / "evil.iar"
        with zipfile.ZipFile(evil, "w") as z: z.writestr("../../escape.txt", "x")
        try:
            open_archive(str(evil)); rejected = False
        except ArchiveError:
            rejected = True
        check("hostile archive (path traversal) rejected", rejected)
        out = pathlib.Path(a.keep) if a.keep else d / "out"
        out.mkdir(parents=True, exist_ok=True)
        (out / "workflow.json").write_text(json.dumps(model, indent=2), encoding="utf8", newline="\n"); (out / "guide.md").write_text(md, encoding="utf8", newline="\n"); (out / "diagram.html").write_text(html, encoding="utf8", newline="\n")
        check("outputs written", all((out / f).stat().st_size > 1000 for f in ("workflow.json", "guide.md", "diagram.html")))
    print("\nselftest: %s" % ("ALL PASSED" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
