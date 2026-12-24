# release-scan: allow-secret-markers
"""Validates workflow fixtures against schemas/workflow.schema.json (stdlib validator, no packages needed) and checks
the no-secrets rule. Run:  python -m unittest discover -s tests"""
import json, pathlib, re, sys, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from oic_iar import jsonschema_lite as lite  # noqa: E402

SCHEMA = json.loads((ROOT / "schemas" / "workflow.schema.json").read_text(encoding="utf8"))
FIX = sorted((ROOT / "tests" / "fixtures").glob("*.workflow.json"))
SECRET = re.compile(r"csfkey|csfMap|WalletPassword|PGP\w*KEY|password|secret|token", re.I)


class SchemaTests(unittest.TestCase):
    def test_schema_is_supported_by_validator(self):
        self.assertEqual(lite.validate({"schemaVersion": "1.0.0"}, SCHEMA)[:1], ["/: missing required property 'source'"])

    def test_fixtures_valid_and_clean(self):
        self.assertTrue(FIX)
        for f in FIX:
            text = f.read_text(encoding="utf8")
            errs = lite.validate(json.loads(text), SCHEMA)
            self.assertFalse(errs, f"{f.name}: " + "; ".join(errs[:5]))
            self.assertIsNone(SECRET.search(text), f"{f.name} contains secret-like text")

    def test_negative_cases(self):
        good = json.loads(FIX[0].read_text(encoding="utf8"))
        def bad(mut):
            import copy
            d = copy.deepcopy(good); mut(d)
            self.assertTrue(lite.validate(d, SCHEMA))
        bad(lambda d: d["connections"][0].update(properties={"password": "x"}))      # no property bags
        bad(lambda d: d["source"].update(redactionApplied=False))
        bad(lambda d: d["flow"]["nodes"][0].pop("connectionRef"))                     # trigger needs connection
        bad(lambda d: d["flow"]["nodes"][1].update(nodes=[]))                         # map cannot have a body
        bad(lambda d: d["flow"]["nodes"][3].pop("provenance"))                        # provenance required

        def named_without_name(d):
            s = next(n for n in d["flow"]["nodes"] if n["kind"] == "scope")
            s["faultHandlers"][0]["match"] = {"type": "namedFault"}
        bad(named_without_name)


if __name__ == "__main__":
    unittest.main()
