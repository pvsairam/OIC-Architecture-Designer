#!/usr/bin/env python3
"""End-to-end runs.

  oic_pipeline.py requirements REQ.json -o OUTDIR [--mapping SPEC.json]
      completeness check -> (stop with questions if blocking gaps) -> architecture -> review -> diagram -> guide + test scenarios
  oic_pipeline.py iar ARCHIVE.iar -o OUTDIR [--anonymize]        (secondary mode: visualise and document an existing integration)
      secure extraction -> review -> diagram -> guide + test scenarios

Exit codes: 0 done, 1 error, 2 schema validation failed, 3 blocked (questions to answer / no matching pattern), 4 done but extraction incomplete, 5 cross-artefact consistency problems found (see consistency.json).
"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from oic_iar.requirements import analyse  # noqa: E402
from oic_iar.design import design  # noqa: E402
from oic_iar.extract import extract, ExtractError  # noqa: E402
from oic_iar.archive import ArchiveError  # noqa: E402
from oic_iar.anonymize import anonymize  # noqa: E402
from oic_iar.guide import generate  # noqa: E402
from oic_iar.mapping import verify  # noqa: E402
from oic_iar.schemas import ValidationFailed, require_valid  # noqa: E402
from oic_iar.consistency import check_bundle  # noqa: E402
from build_html import render_html  # noqa: E402


def J(p): return json.loads(pathlib.Path(p).read_text(encoding="utf8"))
def W(p, o): pathlib.Path(p).write_text(json.dumps(o, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def produce(model, out, req=None, spec=None, pattern=None):
    require_valid(model, "workflow.schema.json", "workflow model")
    W(out / "workflow.json", model)
    (out / "diagram.html").write_text(render_html(model), encoding="utf8")
    rep = verify(spec) if spec else None
    if rep: W(out / "mapping-report.json", rep)
    md, bundle = generate(model, req, spec, rep, diagram="diagram.html", pattern=pattern)
    (out / "guide.md").write_text(md, encoding="utf8")
    if req is not None:
        bundle["consistency"] = check_bundle(req, model, md, bundle, spec, pattern=pattern)
        W(out / "consistency.json", {"problems": bundle["consistency"], "note": "Contradictions between requirements, model, guide, scenarios and review. Empty means none were found by these checks, not that the design is right."})
    W(out / "review.json", {"review": bundle["review"], "recommendations": bundle["recommendations"]})
    W(out / "test-scenarios.json", bundle["scenarios"])
    return bundle


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("requirements"); r.add_argument("input"); r.add_argument("-o", "--output", required=True); r.add_argument("--mapping")
    i = sub.add_parser("iar"); i.add_argument("input"); i.add_argument("-o", "--output", required=True); i.add_argument("--anonymize", action="store_true")
    a = ap.parse_args()
    out = pathlib.Path(a.output); out.mkdir(parents=True, exist_ok=True)
    try:
        if a.mode == "requirements":
            req = J(a.input); an = analyse(req); W(out / "questions.json", an)
            if an["counts"]["blocking"]:
                print("BLOCKED: %d blocking question(s) - see %s" % (an["counts"]["blocking"], out / "questions.json"), file=sys.stderr)
                for q in an["questions"]:
                    if q["priority"] == "blocking": print("  -", q["question"], file=sys.stderr)
                return 3
            model, rep = design(req); W(out / "design-report.json", rep)
            if model is None: print(rep["message"], file=sys.stderr); return 3
            bundle = produce(model, out, req, J(a.mapping) if a.mapping else None, rep["pattern"])
            print("done: %s (review: %s; %d open question(s) not blocking)" % (out, bundle["review"]["status"], an["counts"]["important"] + an["counts"]["advisory"]), file=sys.stderr)
            if bundle.get("consistency"):
                print("CONSISTENCY PROBLEMS (%d):" % len(bundle["consistency"]), file=sys.stderr)
                for p in bundle["consistency"]: print("  -", p["code"], p["message"], file=sys.stderr)
                return 5
            return 0
        model = extract(a.input)
        if a.anonymize: model, _ = anonymize(model)
        bundle = produce(model, out)
        st = bundle["review"]["status"]
        unsupported = [f["text"] for f in bundle["review"]["findings"] if f["id"] == "chk.unsupported"]
        print("done: %s (review: %s)" % (out, st), file=sys.stderr)
        for u in unsupported: print("INCOMPLETE:", u, file=sys.stderr)
        return 4 if st == "incomplete" else 0
    except ValidationFailed as e:
        print("error:", e, file=sys.stderr); [print("  ", m, file=sys.stderr) for m in e.errors[:15]]; return 2
    except (ArchiveError, ExtractError) as e:
        print("error:", e, file=sys.stderr); return 1


if __name__ == "__main__":
    sys.exit(main())
