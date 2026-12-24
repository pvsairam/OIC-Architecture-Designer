# release-scan: allow-secret-markers
"""Extractor tests: correctness, genericity, security. Run: python -m unittest discover -s tests"""
import json, os, pathlib, subprocess, sys, tempfile, unittest, zipfile, stat

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "scripts"), str(HERE)]
from oic_iar.archive import open_archive, ArchiveError, Limits  # noqa: E402
from oic_iar.extract import extract, ExtractError  # noqa: E402
from oic_iar.validate import validate_model  # noqa: E402
from oic_iar.anonymize import anonymize  # noqa: E402
import iar_builder as B  # noqa: E402

CLI = ROOT / "scripts" / "extract_iar.py"


def kinds(nodes):
    out = []
    for n in nodes:
        out.append(n["kind"])
        out += kinds(n.get("nodes", []))
        for h in n.get("faultHandlers", []):
            out += ["FAULT:" + h["match"]["type"]] + kinds(h["nodes"])
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def iar(self, name="a.iar", **kw):
        return str(B.make_iar(self.dir / name, **kw))


class Correctness(Base):
    def test_hierarchy_and_labels(self):
        m = extract(self.iar())
        self.assertEqual(validate_model(m), [])
        nodes = m["flow"]["nodes"]
        self.assertEqual([n["kind"] for n in nodes], ["trigger", "map", "invoke", "scope", "return"])
        scope = nodes[3]
        self.assertEqual(scope["nodes"][0]["kind"], "forEach")           # for INSIDE try, as in XML
        self.assertEqual(scope["nodes"][0]["nodes"][0]["kind"], "invoke")
        self.assertEqual(nodes[1]["label"], {"text": "OutboundEp", "from": "derived"})   # derived from output message context
        self.assertEqual(nodes[1]["mapTarget"], "OutboundEp")
        self.assertEqual(nodes[2]["name"], "Call1")
        self.assertEqual(nodes[2]["label"]["text"], "OutboundEp")
        self.assertEqual(scope["faultHandlers"][0]["match"], {"type": "namedFault", "faultName": "SomeFault"})

    def test_generic_not_tied_to_sample_shape(self):
        # for wrapping try (reverse nesting) and two sequential scopes must also work
        orch = """<receive id="r0" refUri="application_1/o/o1"/>
        <for id="f0" refUri="processor_3"><try id="t0" name="Inner"><invoke id="i0" refUri="application_2" name="A"/>
        <catch id="c0" refUri="processor_5"><activityStreamLogger id="l0" refUri="processor_6"/></catch></try></for>
        <try id="t1" name="Second"><invoke id="i1" refUri="application_2" name="B"/><catch id="c1" refUri="processor_4"/></try>
        <reply id="y0" refUri="application_1/o/i1"/>"""
        m = extract(self.iar(orchestration=orch))
        self.assertEqual(kinds(m["flow"]["nodes"]),
                         ["trigger", "forEach", "scope", "invoke", "FAULT:unspecified", "logger", "scope", "invoke", "FAULT:namedFault", "return"])
        self.assertEqual(validate_model(m), [])

    def test_unknown_element_is_visible_not_dropped(self):
        orch = """<receive id="r0" refUri="application_1/o/o1"/><futureAction id="z9" name="X"><child id="z10"/></futureAction><reply id="y0" refUri="application_1/o/i1"/>"""
        m = extract(self.iar(orchestration=orch))
        self.assertEqual([n["kind"] for n in m["flow"]["nodes"]], ["trigger", "unknown", "return"])
        self.assertEqual(m["flow"]["nodes"][1]["provenance"]["rawType"], "futureAction")
        self.assertTrue(any("futureAction" in d["message"] for d in m["diagnostics"]))
        self.assertEqual(validate_model(m), [])

    def test_unresolvable_reference_reported(self):
        orch = """<receive id="r0" refUri="application_99/o/o1"/>"""
        m = extract(self.iar(orchestration=orch))
        self.assertTrue(any(d["level"] == "error" for d in m["diagnostics"]))

    def test_incomplete_project_warns(self):
        m = extract(self.iar(pct="60"))
        self.assertTrue(any("60%" in d["message"] for d in m["diagnostics"]))

    def test_deterministic(self):
        p = self.iar()
        self.assertEqual(json.dumps(extract(p)), json.dumps(extract(p)))

    def test_registry_extension_without_code_change(self):
        reg = json.loads((ROOT / "references" / "element-registry.json").read_text(encoding="utf8"))
        reg["elements"]["wait"] = {"kind": "wait", "ref": "none", "evidence": ["synthetic"]}
        rp = self.dir / "reg.json"; rp.write_text(json.dumps(reg), encoding="utf8")
        orch = """<receive id="r0" refUri="application_1/o/o1"/><wait id="w0" name="Pause"/><reply id="y0" refUri="application_1/o/i1"/>"""
        m = extract(self.iar(orchestration=orch), registry_path=str(rp))
        self.assertEqual([n["kind"] for n in m["flow"]["nodes"]], ["trigger", "wait", "return"])
        self.assertEqual(validate_model(m), [])


class Secrets(Base):
    def test_no_connection_secrets_in_output(self):
        m = extract(self.iar())
        blob = json.dumps(m)
        for s in ("SECRETVALUE123", "hunter2", "csfkey", "WalletPassword"):
            self.assertNotIn(s, blob)

    def test_output_guard_trips_on_secret_like_name(self):
        orch = """<receive id="r0" refUri="application_1/o/o1"/>"""
        apps = [B.app("application_1", "source", "SRC_CONN", "csfkey")]
        with self.assertRaises(ExtractError):
            extract(self.iar(orchestration=orch, apps=apps))


class Hostile(Base):
    def _expect(self, entries, limits=None, msg=None):
        p = str(B.raw_zip(self.dir / "h.iar", entries))
        with self.assertRaises(ArchiveError) as cm:
            open_archive(p, limits).close()
        if msg:
            self.assertIn(msg, str(cm.exception))

    def test_zip_slip(self):
        self._expect([("../../evil.txt", b"x")], msg="traversal")
        self._expect([("icspackage/../../evil", b"x")], msg="traversal")

    def test_absolute_and_drive_paths(self):
        self._expect([("/etc/passwd", b"x")], msg="absolute")
        self._expect([("C:\\Windows\\x", b"x")], msg="absolute")

    def test_backslash_traversal(self):
        self._expect([("a\\..\\..\\b", b"x")], msg="traversal")

    def test_symlink(self):
        p = self.dir / "s.iar"
        with zipfile.ZipFile(p, "w") as z:
            zi = zipfile.ZipInfo("icspackage/link"); zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(zi, "/etc/passwd")
        with self.assertRaises(ArchiveError):
            open_archive(str(p))

    def test_compression_bomb(self):
        self._expect([("icspackage/big.bin", b"\0" * (8 * 1024 * 1024))], msg="compression ratio")

    def test_entry_and_total_limits(self):
        self._expect([("a.bin", b"x" * 2000)], Limits(max_entry_bytes=1000), msg="too large")
        self._expect([("a", b"1"), ("b", b"2"), ("c", b"3")], Limits(max_entries=2), msg="too many")
        self._expect([("a.bin", b"x" * 600), ("b.bin", b"y" * 600)], Limits(max_total_bytes=1000), msg="total size")

    def test_duplicate_entries(self):
        p = self.dir / "d.iar"
        with zipfile.ZipFile(p, "w") as z:
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                z.writestr("x.xml", "1"); z.writestr("x.xml", "2")
        with self.assertRaises(ArchiveError):
            open_archive(str(p))

    def test_not_a_zip(self):
        p = self.dir / "n.iar"; p.write_bytes(b"this is not a zip")
        with self.assertRaises(ArchiveError):
            open_archive(str(p))

    def test_xml_entity_expansion_rejected(self):
        evil = '<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]><icsproject>&b;</icsproject>'
        p = self.iar(extra_entries={f"{B.BASE}/PROJECT-INF/project.xml": evil})
        with self.assertRaises(ExtractError):
            extract(p)

    def test_utf16_xml_rejected(self):
        p = self.iar(extra_entries={f"{B.BASE}/PROJECT-INF/project.xml": "<icsproject/>".encode("utf-16").decode("latin1")})
        with self.assertRaises(Exception):
            extract(p)

    def test_no_project_or_many_projects(self):
        p = str(B.raw_zip(self.dir / "e.iar", [("icspackage/readme.txt", b"hi")]))
        with self.assertRaises(ExtractError):
            extract(p)
        two = self.iar("two.iar", extra_entries={"icspackage/project/OTHER_01.00.0000/PROJECT-INF/project.xml": B.project_xml(B.DEFAULT_ORCH)})
        with self.assertRaises(ExtractError):
            extract(two)

    def test_nothing_written_to_disk(self):
        before = set(os.listdir(self.dir)); p = self.iar(); extract(p)
        self.assertEqual(set(os.listdir(self.dir)) - before, {"a.iar"})


class Cli(Base):
    def run_cli(self, *a):
        return subprocess.run([sys.executable, "-I", str(CLI), *a], capture_output=True, text=True, encoding="utf-8", errors="replace")

    def test_ok_and_strict(self):
        p = self.iar()
        r = self.run_cli(p, "-o", str(self.dir / "o.json")); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.run_cli(self.iar("w.iar", pct="50"), "--strict", "-o", str(self.dir / "w.json")).returncode, 3)

    def test_bad_archive_exit_1(self):
        (self.dir / "bad.iar").write_bytes(b"nope")
        self.assertEqual(self.run_cli(str(self.dir / "bad.iar")).returncode, 1)


REAL_IARS = {n: os.environ.get("OIC_TEST_IAR_%d" % n) for n in (1, 2)}     # paths to private sample archives; tests skip when unset


@unittest.skipUnless(all(REAL_IARS.values()) and all(os.path.exists(p) for p in REAL_IARS.values()), "set OIC_TEST_IAR_1 / OIC_TEST_IAR_2 to private sample archives to run golden tests")
class RealSamples(unittest.TestCase):
    """Golden tests against the two supplied archives (never committed). Compared after anonymisation."""
    def golden(self, n):
        m = extract(REAL_IARS[n])
        g = json.loads((HERE / "fixtures" / f"iar{n}.workflow.json").read_text(encoding="utf8"))
        self.assertEqual(anonymize(m)[0], g)          # committed fixtures are the anonymised extraction
        self.assertEqual(validate_model(m), [])
        blob = json.dumps(m)
        self.assertNotIn("csfkey", blob)
        return m

    def test_iar1(self):
        m = self.golden(1)
        self.assertEqual(kinds(m["flow"]["nodes"]),
                         ["trigger", "map", "invoke", "scope", "forEach", "map", "invoke", "map", "FAULT:namedFault", "logger", "return"])

    def test_iar2_has_stage_file(self):
        m = self.golden(2)
        self.assertIn("stageFile", kinds(m["flow"]["nodes"]))


if __name__ == "__main__":
    unittest.main()
