# release-scan: allow-secret-markers
"""Phase 5: pattern library coverage, consistency-checker sensitivity, capability matrix, requirement rules, review rules."""
import copy, json, pathlib, subprocess, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "scripts"), str(HERE)]
from oic_iar.requirements import analyse  # noqa: E402
from oic_iar.design import design, rank_patterns  # noqa: E402
from oic_iar.review import check, recommend  # noqa: E402
from oic_iar.guide import generate  # noqa: E402
from oic_iar.consistency import check_bundle  # noqa: E402
from oic_iar.kb import KnowledgeBase  # noqa: E402

D = HERE / "fixtures" / "scenarios"
J = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf8"))
EXP = J(D / "expectations.json")


def bundle(name):
    req = J(D / (name + ".requirements.json")); m, rep = design(req)
    md, b = generate(m, req, diagram="d.html", pattern=rep["pattern"]); return req, m, md, b


class PatternLibrary(unittest.TestCase):
    def test_every_pattern_is_exercised_by_a_scenario(self):
        used = {e["pattern"] for e in EXP.values() if e["status"] == "designed"}
        allp = {p["id"] for p in J(ROOT / "references" / "patterns.json")["patterns"]}
        self.assertEqual(allp - used, set(), "patterns without an end-to-end scenario")

    def test_patterns_are_documented_and_labelled(self):
        kb = KnowledgeBase()
        for p in J(ROOT / "references" / "patterns.json")["patterns"]:
            self.assertIn(p["authority"], ("kb", "design-heuristic", "official-sample"))
            self.assertTrue(p["kbRefs"] and all(kb.get(r) for r in p["kbRefs"]), p["id"])
            self.assertTrue(p["constraints"], p["id"])

    def test_kb_authority_patterns_use_only_documented_operation_names(self):
        kb_text = " ".join(e["statement"] for e in KnowledgeBase().entries.values())
        def ops(blocks):
            for b in blocks:
                if b.get("operation") and b["kind"] != "stageFile": yield b["operation"]
                for k in ("body", "faultHandler", "branchesPerTarget"):
                    yield from ops(b.get(k, []))
        for p in J(ROOT / "references" / "patterns.json")["patterns"]:
            if p["authority"] == "kb":
                for op in ops(p["blocks"]):
                    self.assertIn(op.split("::")[-1], kb_text, "%s: operation %r not in the knowledge base" % (p["id"], op))

    def test_mechanism_specific_pattern_beats_generic(self):
        req = J(D / "hcm-03-atom-feed.requirements.json")
        m, _ = rank_patterns(req, J(ROOT / "references" / "patterns.json")["patterns"])
        self.assertEqual(m[0]["id"], "hcm-atom-feed-to-api")
        self.assertIn("scheduled-api-sync", [x["id"] for x in m])


class ConsistencyCheckerIsSensitive(unittest.TestCase):
    """The checker must actually catch contradictions, not just pass."""
    def test_clean_bundle_has_no_problems(self):
        req, m, md, b = bundle("erp-08-invoice-pull-paginated")
        self.assertEqual(check_bundle(req, m, md, b), [])

    def test_detects_injected_defects(self):
        req, m, md, b = bundle("hcm-06-country-routing")
        cases = {
            "trigger-mismatch": lambda r, mm, g, bb: mm["flow"]["nodes"].__setitem__(0, dict(mm["flow"]["nodes"][0], kind="scheduleTrigger")),
            "sync-no-return": lambda r, mm, g, bb: mm["flow"]["nodes"].pop(),
            "guide-missing-node": lambda r, mm, g, bb: None,
            "kb-dangling": lambda r, mm, g, bb: bb["recommendations"][0]["kbRefs"].append("made.up"),
            "uncited-doc-claim": lambda r, mm, g, bb: bb["recommendations"].append({"id": "x", "authority": "oracle-documented", "kbRefs": [], "category": "c", "text": "t", "severity": "info"}),
            "routing-missing": lambda r, mm, g, bb: [mm["flow"]["nodes"].remove(n) for n in list(mm["flow"]["nodes"]) if n["kind"] == "switch"],
            "scenario-missing": lambda r, mm, g, bb: bb["scenarios"].clear(),
        }
        for code, mut in cases.items():
            r2, m2, b2 = copy.deepcopy(req), copy.deepcopy(m), copy.deepcopy(b)
            g2 = md.replace("Switch1", "") if code == "guide-missing-node" else md
            mut(r2, m2, g2, b2)
            codes = {p["code"] for p in check_bundle(r2, m2, g2, b2)}
            self.assertIn(code, codes, code)

    def test_overclaim_is_detected_but_oracle_quotes_are_not(self):
        req, m, md, b = bundle("erp-01-ap-invoices-fbdi")
        self.assertNotIn("overclaim", {p["code"] for p in check_bundle(req, m, md, b)})
        self.assertIn("overclaim", {p["code"] for p in check_bundle(req, m, md + "\nThis design is guaranteed to work.\n", b)})


class RequirementRules(unittest.TestCase):
    def q(self, name, **patch):
        r = J(D / (name + ".requirements.json"))
        for k, v in patch.items():
            cur = r
            parts = k.split("."); [cur := cur.setdefault(p, {}) for p in parts[:-1]]; cur[parts[-1]] = v
        return {x["id"]: x for x in analyse(r)["questions"]}

    def test_fusion_needs_a_mechanism(self):
        r = J(D / "erp-01-ap-invoices-fbdi.requirements.json"); r["targets"][0].pop("mechanism")
        self.assertEqual(analyse(r)["questions"][0]["priority"], "blocking")
        self.assertIn("target.0.mechanism", {x["id"] for x in analyse(r)["questions"]})

    def test_documented_limits_become_blocking_questions(self):
        self.assertIn("sync.duration", self.q("erp-02-supplier-rest-sync", **{"volume.expectedRunMinutes": 6}))
        self.assertIn("schedule.duration", self.q("erp-01-ap-invoices-fbdi", **{"volume.expectedRunMinutes": 400}))
        self.assertIn("volume.file.too-large", self.q("erp-01-ap-invoices-fbdi", **{"volume.maxFileSizeMB": 2000}))
        self.assertIn("fanout.branches", {x["id"] for x in analyse(J(D / "neg-02-too-many-branches.requirements.json"))["questions"]})

    def test_private_event_conflict(self):
        self.assertIn("trigger.private-events", {x["id"]: x for x in analyse(J(D / "scm-07-private-event.requirements.json"))["questions"]})


class ReviewRules(unittest.TestCase):
    def finding_ids(self, model, req=None):
        return {f["id"] for f in check(model, req)["findings"]}

    def test_parallel_rules(self):
        req, m, md, b = bundle("scm-03-so-fanout")
        par = m["flow"]["nodes"][1]
        bad = copy.deepcopy(m); p = bad["flow"]["nodes"][1]
        for i in range(4): p["branches"].append(copy.deepcopy(p["branches"][0])); p["branches"][-1]["id"] = "bx%d" % i
        for br in p["branches"][3:]:
            for x in br["nodes"]: x["id"] += "_" + br["id"]
        ids = self.finding_ids(bad)
        self.assertIn("chk.parallel-branches", ids)
        nested = copy.deepcopy(m); fe = {"id": "fe9", "kind": "forEach", "label": {"text": "ForEach1", "from": "userName"}, "provenance": {"origin": "user"}, "nodes": [nested["flow"]["nodes"][1]]}
        nested["flow"]["nodes"][1] = fe
        self.assertIn("chk.parallel-nesting", self.finding_ids(nested))
        bad2 = copy.deepcopy(m); bad2["flow"]["nodes"][1]["branches"][0]["nodes"].insert(0, {"id": "w1", "kind": "wait", "label": {"text": "Wait1", "from": "userName"}, "provenance": {"origin": "user"}})
        self.assertIn("chk.parallel-content", self.finding_ids(bad2))

    def test_private_endpoint_rules(self):
        req, m, md, b = bundle("erp-02-supplier-rest-sync")
        m2 = copy.deepcopy(m); m2["connections"][0]["access"] = "privateEndpoint"
        self.assertIn("chk.private-trigger", self.finding_ids(m2, req))
        ev = J(D / "scm-07-private-event.requirements.json"); m3, _ = design(ev)           # design still returns a model so the review can flag it
        self.assertEqual(m3["connections"][0]["access"], "privateEndpoint")
        self.assertIn("chk.private-events", self.finding_ids(m3, ev))

    def test_stage_file_boundaries(self):
        req, m, md, b = bundle("hcm-04-extract-sftp")
        r2 = copy.deepcopy(req); r2["volume"]["maxFileSizeMB"] = 12
        self.assertIn("chk.stagefile-size", self.finding_ids(m, r2))
        r3 = copy.deepcopy(req); r3["volume"]["maxFileSizeMB"] = 150
        sev = {f["severity"] for f in check(m, r3)["findings"] if f["id"] == "chk.stagefile-size"}
        self.assertEqual(sev, {"error"})

    def test_sync_run_time(self):
        req, m, md, b = bundle("erp-02-supplier-rest-sync")
        r2 = copy.deepcopy(req); r2["volume"]["expectedRunMinutes"] = 7
        self.assertIn("chk.sync-duration", self.finding_ids(m, r2))


class CapabilityMatrix(unittest.TestCase):
    def test_matrix_separates_documentation_from_archive_evidence(self):
        out = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "capability_matrix.py")], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        self.assertIn("**no** — XML representation not yet observed", out)
        self.assertIn("| erpCloud | oracle-erp-cloud | verified | no |", out)
        self.assertIn("| restApi | rest | verified | yes (`rest`) |", out)
        reg = J(ROOT / "references" / "element-registry.json")
        for spec in reg["elements"].values():
            if not spec.get("meta"): self.assertIn("yes — XML", out)
        for tag, spec in reg["documentedOnly"].items():
            kb = KnowledgeBase()
            self.assertTrue(all(kb.get(k) for k in spec["kbRefs"]), tag)


if __name__ == "__main__":
    unittest.main()


class BetaRegressions(unittest.TestCase):
    """Defects found by real fresh-requirement runs of the packaged skill in Claude Code (Phase 6 beta test)."""
    def test_trigger_follows_requirement_not_pattern(self):
        req, m, md, b = bundle("erp-13-ess-rest-async")
        self.assertEqual([n["kind"] for n in m["flow"]["nodes"]][:2], ["trigger", "invoke"])       # REST trigger, no schedule, no upload
        self.assertNotIn("uploadFileToUCM", [n.get("operation", "") .split("::")[-1] for n in m["flow"]["nodes"]])
        self.assertEqual(check_bundle(req, m, md, b), [])
        req2, m2, md2, b2 = bundle("erp-06-ess-chain")
        self.assertEqual([n["kind"] for n in m2["flow"]["nodes"]][:3], ["scheduleTrigger", "invoke", "invoke"])
        self.assertIn("uploadFileToUCM", [n.get("operation", "").split("::")[-1] for n in m2["flow"]["nodes"]])

    def test_ess_job_without_data_does_not_ask_for_record_counts(self):
        ids = {q["id"] for q in analyse(J(D / "erp-13-ess-rest-async.requirements.json"))["questions"]}
        self.assertNotIn("volume.records", ids)

    def test_global_fault_handler_is_in_guide_scenarios_and_consistency(self):
        req, m, md, b = bundle("erp-02-supplier-rest-sync")
        m["integration"]["globalFaultHandler"] = {"id": "gfh", "match": {"type": "catchAll"}, "provenance": {"origin": "user"},
            "nodes": [{"id": "g1", "kind": "notification", "label": {"text": "Email support", "from": "userName"}, "provenance": {"origin": "user"}},
                      {"id": "g2", "kind": "rethrow", "label": {"text": "Re-throw fault", "from": "userName"}, "provenance": {"origin": "user"}}]}
        md2, b2 = generate(m, req, diagram="d.html")
        self.assertIn("Global fault handler", md2); self.assertIn("Email support", md2); self.assertIn("TS-GFH", {s["id"] for s in b2["scenarios"]})
        self.assertEqual(check_bundle(req, m, md2, b2), [])
        md3 = md2.replace("Global fault handler", "Handler")
        self.assertIn("guide-missing-gfh", {p["code"] for p in check_bundle(req, m, md3, b2)})

    def test_export_delivery_does_not_download_through_the_erp_adapter(self):
        req, m, md, b = bundle("erp-05-bip-deliver")
        dl = next(n for n in m["flow"]["nodes"] if n.get("label", {}).get("text") == "Download")
        conn = next(c for c in m["connections"] if c["id"] == dl["connectionRef"])
        self.assertEqual(conn["adapter"]["family"], "rest")
        self.assertNotIn("chk.ucm-download", {f["id"] for f in b["review"]["findings"]})
        bad = copy.deepcopy(m); bad["flow"]["nodes"][1]["connectionRef"] = "c_trigger"
        self.assertIn("chk.ucm-download", {f["id"] for f in check(bad, req)["findings"]})

    def test_stagefile_consistency_ignores_non_read_operations(self):
        req, m, md, b = bundle("hcm-04-extract-sftp")
        m2 = copy.deepcopy(m); req2 = copy.deepcopy(req); req2["volume"]["maxFileSizeMB"] = 40
        for n in m2["flow"]["nodes"]:
            if n["kind"] == "stageFile": n["operation"] = "Unzip File"
        self.assertNotIn("stagefile-op", {p["code"] for p in check_bundle(req2, m2, md, b)})
