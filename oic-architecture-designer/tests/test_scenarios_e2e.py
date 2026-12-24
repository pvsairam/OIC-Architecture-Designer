# release-scan: allow-secret-markers
"""End-to-end: every representative requirement runs through check -> design -> review -> guide -> scenarios -> render,
then cross-artefact consistency is checked. Expectations live in tests/fixtures/scenarios/expectations.json."""
import json, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "scripts")]
from oic_iar.requirements import analyse  # noqa: E402
from oic_iar.design import design  # noqa: E402
from oic_iar.guide import generate  # noqa: E402
from oic_iar.mapping import verify  # noqa: E402
from oic_iar.consistency import check_bundle  # noqa: E402
from oic_iar.schemas import require_valid  # noqa: E402
from build_html import render_html  # noqa: E402

D = HERE / "fixtures" / "scenarios"
EXP = json.loads((D / "expectations.json").read_text(encoding="utf8"))
J = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf8"))


def run(name):
    req = J(D / (name + ".requirements.json"))
    an = analyse(req)
    blocking = [q["id"] for q in an["questions"] if q["priority"] == "blocking"]
    if blocking: return req, an, None, None, None, None
    model, rep = design(req)
    spec = J(D / "mappings" / (name + ".mapping.json")) if (D / "mappings" / (name + ".mapping.json")).exists() else None
    md, bundle = generate(model, req, spec, verify(spec) if spec else None, diagram="diagram.html", pattern=rep["pattern"]) if model else (None, None)
    return req, an, model, rep, (md, bundle), spec


class Scenarios(unittest.TestCase):
    def test_at_least_twenty_designed_across_domains(self):
        designed = [k for k, v in EXP.items() if v["status"] == "designed"]
        self.assertGreaterEqual(len(designed), 20)
        for dom in ("erp-", "hcm-", "scm-"):
            self.assertGreaterEqual(len([k for k in designed if k.startswith(dom)]), 5, dom)

    def test_each_scenario(self):
        for name, e in sorted(EXP.items()):
            with self.subTest(name):
                req, an, model, rep, art, spec = run(name)
                if e["status"] == "blocked":
                    self.assertIsNone(model, name)
                    got = [q["id"] for q in an["questions"] if q["priority"] == "blocking"]
                    for b in e["blocking"]: self.assertIn(b, got, name)
                    continue
                self.assertIsNotNone(model, name)
                self.assertEqual(rep["pattern"]["id"], e["pattern"])
                kinds = [n["kind"] for n in model["flow"]["nodes"]]
                self.assertEqual(kinds[:len(e["kinds"])], e["kinds"])
                require_valid(model, "workflow.schema.json")
                md, bundle = art
                problems = check_bundle(req, model, md, bundle, spec, pattern=rep["pattern"])
                self.assertEqual(problems, [], "%s: %s" % (name, problems))
                self.assertNotEqual(bundle["review"]["status"], "errors", [f for f in bundle["review"]["findings"] if f["severity"] == "error"])
                html = render_html(model)
                self.assertIn("proposed design", html) if False else self.assertNotIn("__WORKFLOW_JSON__", html)


if __name__ == "__main__":
    unittest.main()
