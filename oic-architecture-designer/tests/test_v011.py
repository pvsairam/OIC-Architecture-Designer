"""v0.1.1 regression tests: fault-scope placement, action labels, reported gaps, switch/parallel connectors."""
import copy, json, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from oic_iar.design import design, incomplete_items  # noqa: E402
from oic_iar.consistency import check_bundle  # noqa: E402
from oic_iar.guide import generate  # noqa: E402
from oic_iar.review import walk  # noqa: E402

SC = HERE / "fixtures" / "scenarios"


def req(name):
    return json.loads((SC / (name + ".requirements.json")).read_text(encoding="utf8"))


def loop_children(model):
    return [n for n, _ in walk(model["flow"]["nodes"]) if n["kind"] == "forEach"]


class ScopePlacement(unittest.TestCase):
    def test_skip_and_continue_puts_the_scope_inside_the_loop(self):
        r = req("erp-08-invoice-pull-paginated")
        self.assertEqual(r["errorHandling"]["onRecordFailure"], "skipAndContinue")
        model, _ = design(r)
        loop = loop_children(model)[0]
        self.assertEqual([c["kind"] for c in loop["nodes"]], ["scope"])
        self.assertTrue(loop["nodes"][0]["faultHandlers"][0]["nodes"])
        # no scope sits between the loop and its parent
        self.assertFalse(any(c["kind"] == "scope" and any(x["kind"] == "forEach" for x in c["nodes"]) for c, _ in walk(model["flow"]["nodes"])))

    def test_abort_policy_keeps_the_scope_around_the_loop(self):
        r = copy.deepcopy(req("erp-08-invoice-pull-paginated"))
        r["errorHandling"]["onRecordFailure"] = "abortRun"
        model, _ = design(r)
        scopes = [n for n, _ in walk(model["flow"]["nodes"]) if n["kind"] == "scope"]
        self.assertTrue(any(x["kind"] == "forEach" for s in scopes for x in s["nodes"]))

    def test_map_and_invoke_labels_differ(self):
        model, _ = design(req("erp-08-invoice-pull-paginated"))
        labels = {n["kind"]: n["label"]["text"] for n, _ in walk(model["flow"]["nodes"]) if n["kind"] in ("map", "invoke")}
        self.assertTrue(labels["map"].startswith("Map to "))
        self.assertTrue(labels["invoke"].startswith("Invoke "))


class ReportedGaps(unittest.TestCase):
    def test_required_notification_without_a_node_is_reported_everywhere(self):
        r = copy.deepcopy(req("erp-08-invoice-pull-paginated"))
        r["errorHandling"]["notify"] = True
        model, rep = design(r)
        items = incomplete_items(r, model)
        self.assertTrue(any("notification" in i.lower() for i in items))
        md, bundle = generate(model, r, pattern=rep["pattern"])
        self.assertIn("Incomplete implementation item", md)
        self.assertEqual([p for p in check_bundle(r, model, md, bundle, pattern=rep["pattern"]) if p["code"] == "incomplete-item-unreported"], [])

    def test_consistency_flags_a_guide_that_hides_a_gap(self):
        r = copy.deepcopy(req("erp-08-invoice-pull-paginated"))
        r["errorHandling"]["notify"] = True
        model, rep = design(r)
        md, bundle = generate(model, r, pattern=rep["pattern"])
        hidden = md.replace("Incomplete implementation item", "Note")
        codes = {p["code"] for p in check_bundle(r, model, hidden, bundle, pattern=rep["pattern"])}
        self.assertIn("incomplete-item-unreported", codes)


class SecurityRecommendations(unittest.TestCase):
    def test_hcm_connection_gets_the_documented_policy_recommendation(self):
        r = req("hcm-06-country-routing")
        model, rep = design(r)
        md, bundle = generate(model, r, pattern=rep["pattern"])
        ids = {x["id"] for x in bundle["recommendations"]}
        hcm = next(c for c in model["connections"] if c["adapter"]["family"] == "hcmCloud")
        self.assertIn("rec.security.policy." + hcm["id"], ids)
        self.assertNotIn("rec.security.unverified." + hcm["id"], ids)
        self.assertEqual([p for p in check_bundle(r, model, md, bundle, pattern=rep["pattern"]) if p["code"] == "security-policy-discrepancy"], [])


if __name__ == "__main__":
    unittest.main()
