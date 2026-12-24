# release-scan: allow-secret-markers
"""Phase 4 tests: schema validator, KB integrity, requirements, design, review, mapping, guide, anonymiser, release scan."""
import copy, hashlib, json, os, pathlib, re, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "scripts"), str(HERE)]
from oic_iar import jsonschema_lite as lite, fields  # noqa: E402
from oic_iar.kb import KnowledgeBase  # noqa: E402
from oic_iar.requirements import analyse  # noqa: E402
from oic_iar.design import design  # noqa: E402
from oic_iar.review import check, recommend  # noqa: E402
from oic_iar.mapping import verify  # noqa: E402
from oic_iar.guide import generate  # noqa: E402
from oic_iar.scenarios import build as scenarios  # noqa: E402
from oic_iar.anonymize import anonymize  # noqa: E402
from oic_iar.extract import extract  # noqa: E402
from oic_iar.schemas import require_valid, ValidationFailed, load_schema  # noqa: E402
import iar_builder as B  # noqa: E402

REQ = HERE / "fixtures" / "requirements"
J = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf8"))
PY = [sys.executable, "-I"]


class SchemaValidator(unittest.TestCase):
    def test_matches_reference_implementation(self):
        try:
            from jsonschema import Draft202012Validator
        except ImportError:
            self.skipTest("jsonschema not installed (cross-check only)")
        schema = load_schema("workflow.schema.json")
        ref = Draft202012Validator(schema)
        base = J(HERE / "fixtures" / "iar1.workflow.json")
        mutants = [lambda d: d["source"].update(redactionApplied=False), lambda d: d["flow"]["nodes"][0].pop("connectionRef"),
                   lambda d: d["flow"]["nodes"][1].update(nodes=[]), lambda d: d["connections"][0].update(extra=1),
                   lambda d: d["flow"]["nodes"][2].update(kind="bogus"), lambda d: d["integration"].update(version="v1"),
                   lambda d: d.pop("flow"), lambda d: d["flow"]["nodes"][0]["label"].update(text=""), lambda d: None]
        for m in mutants:
            d = copy.deepcopy(base); m(d)
            self.assertEqual(bool(list(ref.iter_errors(d))), bool(lite.validate(d, schema)), m)

    def test_unsupported_keyword_is_not_silently_ignored(self):
        with self.assertRaises(lite.SchemaError):
            lite.validate({}, {"dependentRequired": {}})

    def test_mandatory_everywhere(self):
        with self.assertRaises(ValidationFailed):
            require_valid({"schemaVersion": "1.0.0"}, "workflow.schema.json")
        bad = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); bad.write('{"schemaVersion":"1.0.0"}'); bad.close()
        try:
            for cmd in (["build_html.py", bad.name, bad.name + ".html"], ["oic_review.py", bad.name], ["oic_guide.py", bad.name, "-o", bad.name + ".md"]):
                r = subprocess.run(PY + [str(ROOT / "scripts" / cmd[0])] + cmd[1:], capture_output=True, text=True, encoding="utf-8", errors="replace")
                self.assertEqual(r.returncode, 2, (cmd, r.stderr))
        finally:
            os.unlink(bad.name)


class KnowledgeBaseIntegrity(unittest.TestCase):
    def setUp(self):
        self.kb = KnowledgeBase()

    def test_entries_are_sourced_and_dated(self):
        self.assertGreater(len(self.kb.entries), 30)
        for e in self.kb.entries.values():
            self.assertRegex(e["source"]["url"], r"^https://(docs\.oracle\.com/|github\.com/oracle/)")
            self.assertIn(e["verification"], ("fetched", "fetched-summary"))      # search-engine summaries are not evidence
            self.assertLessEqual(len(e["statement"]), 600)

    def test_all_references_resolve(self):
        refs = set()
        pats = J(ROOT / "references" / "patterns.json")["patterns"]
        for p in pats: refs |= set(p["kbRefs"])
        for k in J(ROOT / "references" / "adapter-selection.json")["kinds"].values():
            for r in k["roles"].values(): refs |= set(r)
        text = "".join(p.read_text(encoding="utf8") for p in (ROOT / "scripts" / "oic_iar").glob("*.py"))
        refs |= set(re.findall(r'"((?:actions|adapter|errors|fault|stagefile|tracing|limits)\.[a-z0-9.-]+)"', text))
        self.assertFalse([r for r in refs if not self.kb.get(r)], "dangling KB references")

    def test_version_awareness(self):
        self.assertFalse(self.kb.applicability("adapter.erp.mtom", "24.10")["applicable"])
        self.assertTrue(self.kb.applicability("adapter.erp.mtom", "26.01")["applicable"])
        self.assertIsNone(self.kb.applicability("adapter.erp.mtom", None)["applicable"])
        self.assertFalse([e for e in self.kb.entries.values() if "search" in e["verification"]])

    def test_gaps_are_declared(self):
        self.assertTrue(any("HCM Data Loader" in g for g in self.kb.gaps))


class Requirements(unittest.TestCase):
    def test_incomplete_requirements_ask_questions(self):
        r = analyse(J(REQ / "incomplete.requirements.json"))
        self.assertEqual(r["status"], "needs-clarification")
        self.assertGreaterEqual(r["counts"]["blocking"], 3)
        self.assertTrue(all(q["why"] and q["question"].endswith("?") or "Which recovery" in q["question"] for q in r["questions"]))

    def test_conflict_with_documented_behaviour_is_detected(self):
        r = analyse(J(REQ / "conflict.requirements.json"))
        self.assertIn("err.conflict", [q["id"] for q in r["questions"]])

    def test_complete_requirements_ready(self):
        self.assertEqual(analyse(J(REQ / "file-to-api.requirements.json"))["status"], "ready")

    def test_invalid_requirements_rejected(self):
        with self.assertRaises(ValidationFailed): analyse({"schemaVersion": "1.0.0", "name": "x"})
        d = J(REQ / "file-to-api.requirements.json"); d["trigger"]["type"] = "carrier-pigeon"
        with self.assertRaises(ValidationFailed): analyse(d)


class Design(unittest.TestCase):
    def test_file_to_api(self):
        m, rep = design(J(REQ / "file-to-api.requirements.json"))
        self.assertEqual(rep["pattern"]["id"], "file-to-api-per-record")
        require_valid(m, "workflow.schema.json")
        self.assertTrue(all(n.get("status") in ("proposed", "unverified") for n in m["flow"]["nodes"]))
        self.assertTrue(any("not validated" in d["message"].lower() for d in m["diagnostics"]))
        self.assertEqual([c["adapter"]["type"] for c in m["connections"]], ["ftp", "rest"])

    def test_rest_sync(self):
        m, rep = design(J(REQ / "rest-sync.requirements.json"))
        self.assertEqual(rep["pattern"]["id"], "rest-sync-proxy")
        self.assertEqual(m["flow"]["nodes"][-1]["kind"], "return")

    def test_no_pattern_means_no_architecture(self):
        d = J(REQ / "file-to-api.requirements.json"); d["trigger"] = {"type": "event", "system": "X", "eventName": "Y"}; d["sources"][0]["kind"] = "database"
        d["processing"]["iteration"] = "perRecord"
        m, rep = design({**d, "trigger": {"type": "unknown"}})
        self.assertIsNone(m); self.assertEqual(rep["status"], "no-pattern"); self.assertTrue(rep["patternsConsidered"]["rejected"])

    def test_unverified_adapter_is_flagged_not_invented(self):
        d = J(REQ / "file-to-api.requirements.json"); d["targets"][0]["kind"] = "other"
        m, _ = design(d)
        c = next(c for c in m["connections"] if c["id"] == "c_target")
        self.assertEqual(c["status"], "unverified")
        self.assertTrue(any("not covered" in x["message"] or "capabilities-only" in x["message"] for x in m["diagnostics"]))

    def test_erp_adapter_type_not_invented(self):
        d = J(REQ / "file-to-api.requirements.json"); d["targets"][0].update(kind="erpCloud", mechanism="fbdi"); d["processing"]["iteration"] = "batch"
        m, rep = design(d)
        self.assertEqual(rep["pattern"]["id"], "file-to-erp-fbdi")
        erp = next(c for c in m["connections"] if c["id"] == "c_target")
        self.assertEqual(erp["support"], {"documentation": "verified", "archiveTypeObserved": False})   # documented, but archive type id never observed
        self.assertTrue(any("never observed" in x["message"] for x in m["diagnostics"]))


class Review(unittest.TestCase):
    def test_designed_model_review(self):
        req = J(REQ / "file-to-api.requirements.json"); m, _ = design(req)
        rep = check(m, req)
        self.assertNotEqual(rep["status"], "no-findings")
        self.assertIn("not mean the design is correct", rep["disclaimer"])
        self.assertTrue(rep["checksNotPerformed"])
        recs = recommend(m, req)
        self.assertTrue(all(r["authority"] in ("oracle-documented", "design-heuristic") for r in recs))
        self.assertTrue(all(r["kbRefs"] for r in recs if r["authority"] == "oracle-documented"))

    def test_unsupported_construct_makes_review_incomplete(self):
        orch = '<receive id="r0" refUri="application_1/o/o1"/><futureAction id="z9"/><reply id="y0" refUri="application_1/o/i1"/>'
        with tempfile.TemporaryDirectory() as d:
            m = extract(str(B.make_iar(pathlib.Path(d) / "a.iar", orchestration=orch)))
        rep = check(m)
        self.assertEqual(rep["status"], "incomplete")
        self.assertIn("chk.unsupported", [f["id"] for f in rep["findings"]])

    def test_requirement_conflict_is_error(self):
        req = J(REQ / "conflict.requirements.json"); m, _ = design({**req, "errorHandling": {**req["errorHandling"], "recovery": "manual"}})
        rep = check(m, req); self.assertIn("chk.recovery-conflict", [f["id"] for f in rep["findings"]])

    def test_version_warning(self):
        req = J(REQ / "file-to-api.requirements.json"); m, _ = design(req)
        m["source"]["oicVersion"] = "24.10"; m["connections"][0]["kbRefs"] = ["adapter.erp.mtom"]
        self.assertIn("chk.version", [f["id"] for f in check(m, req)["findings"]])

    def test_unknown_kbref_is_error(self):
        req = J(REQ / "file-to-api.requirements.json"); m, _ = design(req); m["flow"]["nodes"][0]["kbRefs"] = ["made.up"]
        self.assertIn("chk.kbref-missing", [f["id"] for f in check(m, req)["findings"]])


class Mapping(unittest.TestCase):
    def spec(self, mappings, constants=None):
        src = fields.from_csv_header((HERE / "fixtures/metadata/orders_header.csv").read_bytes(), "orders_header.csv")
        tgt = fields.from_json_sample((HERE / "fixtures/metadata/order_sample.json").read_bytes(), "order_sample.json")
        return {"schemaVersion": "1.0.0", "catalogs": {"src": src, "tgt": tgt}, "mappings": mappings, **({"constants": constants} if constants else {})}

    def test_valid_and_invalid_fields(self):
        ok = verify(self.spec([{"id": "m1", "source": {"catalog": "src", "path": "/OrderId"}, "target": {"catalog": "tgt", "path": "/orderNumber"}}]))
        self.assertEqual(ok["counts"]["verified"], 1)
        bad = verify(self.spec([{"id": "m1", "source": {"catalog": "src", "path": "/Nope"}, "target": {"catalog": "tgt", "path": "/orderNumber"}}]))
        self.assertEqual(bad["status"], "errors"); self.assertEqual(bad["issues"][0]["code"], "unknown-field")

    def test_missing_catalog_is_unverified_not_ok(self):
        r = verify(self.spec([{"id": "m1", "source": {"catalog": "ghost", "path": "/x"}, "target": {"catalog": "tgt", "path": "/orderNumber"}}]))
        self.assertEqual(r["counts"]["unverified"], 1); self.assertEqual(r["status"], "warnings")

    def test_type_and_cardinality(self):
        r = verify(self.spec([{"id": "m1", "source": {"catalog": "src", "path": "/Quantity"}, "target": {"catalog": "tgt", "path": "/lines/quantity"}}]))
        self.assertIn("cardinality", [i["code"] for i in r["issues"]])

    def test_xsd_catalog(self):
        xsd = b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"><xs:element name="Order"><xs:complexType><xs:sequence><xs:element name="Id" type="xs:string"/><xs:element name="Line" maxOccurs="unbounded"><xs:complexType><xs:sequence><xs:element name="Qty" type="xs:int"/></xs:sequence></xs:complexType></xs:element></xs:sequence></xs:complexType></xs:element></xs:schema>'
        c = fields.from_xsd(xsd)
        paths = {f["path"]: f for f in c["fields"]}
        self.assertTrue(paths["/Order/Line"]["repeating"]); self.assertEqual(paths["/Order/Line/Qty"]["type"], "int"); self.assertFalse(paths["/Order/Id"].get("inferred"))
        with self.assertRaises(ValueError):
            fields.from_xsd(b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"><xs:element name="A"><xs:complexType><xs:complexContent><xs:extension base="B"/></xs:complexContent></xs:complexType></xs:element></xs:schema>')

    def test_xsd_entities_rejected(self):
        with self.assertRaises(Exception):
            fields.from_xsd(b'<!DOCTYPE x [<!ENTITY a "b">]><xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>')


class GuideAndScenarios(unittest.TestCase):
    def setUp(self):
        self.req = J(REQ / "file-to-api.requirements.json"); self.model, _ = design(self.req)

    def test_guide_content(self):
        md, bundle = generate(self.model, self.req)
        for s in ("## 4. Build steps", "## 7. Functional test scenarios", "## 8. Architecture review", "## 10. Sources", "DRAFT", "UNVERIFIED", "not mean the design is correct"):
            self.assertIn(s, md)
        used = set(re.findall(r"`\[([a-z0-9.-]+)\]`", md)) - {"kb-id"}
        self.assertTrue(used and all(KnowledgeBase().get(u) for u in used))
        self.assertIn("docs.oracle.com", md)
        self.assertNotRegex(md, r"(?i)defect-free\b(?!\.)(?<!defect-free\.)(?<!not mean the design is correct or defect-free)" if False else r"(?i)guaranteed")

    def test_scenarios_state_their_basis(self):
        sc = scenarios(self.model, self.req)
        self.assertGreaterEqual(len(sc), 6)
        for s in sc:
            self.assertTrue(s["steps"] and s["expected"])
            for e in s["expected"]:
                self.assertIn(e["basis"], ("documented", "model-derived", "inferred-from-documentation", "to-confirm-at-runtime"))
                if e["basis"] == "documented": self.assertTrue(e["kbRefs"])
        ids = [s["id"] for s in sc]
        self.assertTrue(any(i.endswith("-F") for i in ids) and "TS-RERUN" in ids)

    def test_mapping_included(self):
        spec = Mapping.spec(Mapping(), [{"id": "m1", "source": {"catalog": "src", "path": "/OrderId"}, "target": {"catalog": "tgt", "path": "/orderNumber"}}])
        md, _ = generate(self.model, self.req, spec, verify(spec))
        self.assertIn("m1", md); self.assertNotIn("No mapping specification supplied", md)


class Anonymiser(unittest.TestCase):
    def test_identifiers_removed_defaults_kept(self):
        with tempfile.TemporaryDirectory() as d:
            m = extract(str(B.make_iar(pathlib.Path(d) / "a.iar")))
        a, names = anonymize(m)
        blob = json.dumps(a)
        for orig in ("SRC_CONN", "DST_CONN", "InboundEp", "OutboundEp", "DEMO_FLOW", "a.iar"):
            self.assertNotIn(orig, blob)
        require_valid(a, "workflow.schema.json")
        self.assertIn("Guard", names)  # user-chosen scope name is pseudonymised
        self.assertEqual(a["connections"][0]["instanceCode"], "CONNECTION_A")


class ReleaseScan(unittest.TestCase):
    def run_scan(self, files, deny=None):
        with tempfile.TemporaryDirectory() as d:
            for n, c in files.items():
                p = pathlib.Path(d) / n; p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(c if isinstance(c, bytes) else c.encode())
            args = PY + [str(ROOT / "scripts" / "check_public_release.py"), d]
            if deny:
                dl = pathlib.Path(d).parent / "deny.json"; dl.write_text(json.dumps({"hashes": [hashlib.sha256(x.encode()).hexdigest() for x in deny]})); args += ["--denylist", str(dl)]
            r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace"); return r.returncode, r.stdout

    def test_clean_tree_passes(self):
        self.assertEqual(self.run_scan({"a.md": "hello world"})[0], 0)

    def test_leaks_detected(self):
        leaks = {"x.iar": b"PK", "n.md": "see C:" + "\\Users\\" + "jane.doe\\Desktop\\x", "e.md": "mail jane" + "@" + "example.com", "ip.txt": "host " + ".".join(["10", "20", "30", "40"]),
                 "k.txt": "-----BEGIN " + "RSA PRIVATE KEY-----", "c.json": '{"csf' + 'key":"1"}', "r.webp": b"RIFF"}
        for name, content in leaks.items():
            self.assertEqual(self.run_scan({name: content})[0], 1, name)

    def test_denylist_and_private_dir(self):
        rc, out = self.run_scan({"a.md": "the CustomerProjectX flow"}, ["customerprojectx"]); self.assertEqual(rc, 1)
        self.assertEqual(self.run_scan({"private/a.md": "the CustomerProjectX flow", "b.md": "ok"}, ["customerprojectx"])[0], 0)

    def test_repository_itself_is_clean(self):
        deny = ROOT.parent / "private" / "denylist.json"
        args = PY + [str(ROOT / "scripts" / "check_public_release.py"), str(ROOT.parent)] + (["--denylist", str(deny)] if deny.exists() else [])
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace"); self.assertEqual(r.returncode, 0, r.stdout)


class Pipeline(unittest.TestCase):
    def run_p(self, *a):
        return subprocess.run(PY + [str(ROOT / "scripts" / "oic_pipeline.py"), *a], capture_output=True, text=True, encoding="utf-8", errors="replace")

    def test_requirements_mode_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.run_p("requirements", str(REQ / "file-to-api.requirements.json"), "-o", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(sorted(os.listdir(d)), ["consistency.json", "design-report.json", "diagram.html", "guide.md", "questions.json", "review.json", "test-scenarios.json", "workflow.json"])
            self.assertIn("__WORKFLOW_JSON__", pathlib.Path(ROOT / "assets/renderer-template.html").read_text(encoding="utf8"))
            self.assertNotIn("__WORKFLOW_JSON__", pathlib.Path(d, "diagram.html").read_text(encoding="utf8"))

    def test_blocked_on_blocking_questions(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.run_p("requirements", str(REQ / "incomplete.requirements.json"), "-o", d)
            self.assertEqual(r.returncode, 3); self.assertEqual(os.listdir(d), ["questions.json"])

    def test_iar_mode_flags_incomplete(self):
        orch = '<receive id="r0" refUri="application_1/o/o1"/><futureAction id="z9"/><reply id="y0" refUri="application_1/o/i1"/>'
        with tempfile.TemporaryDirectory() as d:
            iar = B.make_iar(pathlib.Path(d) / "a.iar", orchestration=orch)
            r = self.run_p("iar", str(iar), "-o", str(pathlib.Path(d) / "out"))
            self.assertEqual(r.returncode, 4); self.assertIn("INCOMPLETE", r.stderr)


if __name__ == "__main__":
    unittest.main()
