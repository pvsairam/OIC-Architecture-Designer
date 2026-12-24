"""Differential test: the stdlib validator (oic_iar.jsonschema_lite) must agree with the reference `jsonschema`
implementation on the COMPLETE schemas, for valid documents and thousands of systematic mutations of them.
Requires `pip install jsonschema` (skipped otherwise; CI for this project installs it)."""
import copy, json, os, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "scripts")]
from oic_iar import jsonschema_lite as lite  # noqa: E402
from oic_iar.design import design  # noqa: E402
from oic_iar.fields import from_csv_header, from_json_sample  # noqa: E402

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    Draft202012Validator = None

J = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf8"))
SCHEMAS = {n: J(ROOT / "schemas" / n) for n in ("workflow.schema.json", "requirements.schema.json", "mapping.schema.json", "kb.schema.json")}


def walk_schema(node, path="#"):
    if isinstance(node, dict):
        yield path, node
        for k, v in node.items():
            if k in ("properties", "$defs"):
                for n, sub in v.items(): yield from walk_schema(sub, "%s/%s/%s" % (path, k, n))
            elif k in ("allOf", "anyOf", "oneOf"):
                for i, sub in enumerate(v): yield from walk_schema(sub, "%s/%s/%d" % (path, k, i))
            elif k in ("items", "if", "then", "else", "not", "additionalProperties", "propertyNames") and isinstance(v, dict):
                yield from walk_schema(v, "%s/%s" % (path, k))


def mutations(doc):
    """Yield (description, mutated copy) for every node of the document."""
    paths = []
    def collect(o, p):
        paths.append(p)
        if isinstance(o, dict):
            for k, v in o.items(): collect(v, p + [k])
        elif isinstance(o, list):
            for i, v in enumerate(o): collect(v, p + [i])
    collect(doc, [])
    def at(d, p):
        for k in p: d = d[k]
        return d
    for p in paths:
        node = at(doc, p)
        for label, new in (("null", None), ("int", 7), ("neg", -1), ("str", "zzz"), ("empty-str", ""), ("long-str", "x" * 5000), ("empty-list", []), ("empty-obj", {}), ("true", True)):
            if p:
                d = copy.deepcopy(doc); at(d, p[:-1])[p[-1]] = new
                yield "%s=%s" % ("/".join(map(str, p)), label), d
        if p and isinstance(at(doc, p[:-1]), dict):
            d = copy.deepcopy(doc); del at(d, p[:-1])[p[-1]]
            yield "%s=deleted" % "/".join(map(str, p)), d
        if isinstance(node, dict):
            d = copy.deepcopy(doc); at(d, p)["unexpected_extra"] = 1
            yield "%s+extra" % "/".join(map(str, p)), d
        if isinstance(node, list) and node:
            d = copy.deepcopy(doc); at(d, p).append(copy.deepcopy(node[0]))
            yield "%s+dup" % "/".join(map(str, p)), d
        if isinstance(node, str):
            for alt in ("rest", "unknown", "scope", "forEach", "namedFault"):
                d = copy.deepcopy(doc); at(d, p[:-1])[p[-1]] = alt
                yield "%s=%s" % ("/".join(map(str, p)), alt), d


def corpus():
    c = {"workflow.schema.json": [J(HERE / "fixtures" / n) for n in ("iar1.workflow.json", "iar2.workflow.json", "synthetic-stress.workflow.json")],
         "requirements.schema.json": [J(p) for p in sorted((HERE / "fixtures" / "requirements").glob("*.json"))],
         "kb.schema.json": [J(p) for p in sorted((ROOT / "references" / "kb").glob("*.json"))][:2]}
    m, _ = design(J(HERE / "fixtures" / "requirements" / "file-to-api.requirements.json"))
    c["workflow.schema.json"].append(m)
    src = from_csv_header((HERE / "fixtures/metadata/orders_header.csv").read_bytes(), "h.csv"); tgt = from_json_sample((HERE / "fixtures/metadata/order_sample.json").read_bytes(), "o.json")
    c["mapping.schema.json"] = [{"schemaVersion": "1.0.0", "catalogs": {"src": src, "tgt": tgt}, "mappings": [{"id": "m1", "source": {"catalog": "src", "path": "/OrderId"}, "target": {"catalog": "tgt", "path": "/orderNumber"}, "rule": "direct"}],
                                 "constants": [{"target": {"catalog": "tgt", "path": "/orderDate"}, "value": "x"}]}]
    return c


@unittest.skipIf(Draft202012Validator is None, "jsonschema not installed")
class Differential(unittest.TestCase):
    def test_schemas_are_valid_and_use_only_supported_keywords(self):
        for name, s in SCHEMAS.items():
            Draft202012Validator.check_schema(s)
            for path, node in walk_schema(s):
                for k in node:
                    self.assertTrue(k in lite._KNOWN or k in lite._IGNORED, "%s %s uses unsupported keyword %s" % (name, path, k))

    def test_valid_documents_agree(self):
        for name, docs in corpus().items():
            ref = Draft202012Validator(SCHEMAS[name])
            for d in docs:
                self.assertEqual(list(ref.iter_errors(d)), [], name)
                self.assertEqual(lite.validate(d, SCHEMAS[name]), [], name)

    def test_mutations_agree(self):
        total = mismatches = 0
        details = []
        stride = 1 if os.environ.get("OIC_FULL_DIFF") else 6          # full run (~23,000 mutations, ~2 min): OIC_FULL_DIFF=1
        for name, docs in corpus().items():
            ref = Draft202012Validator(SCHEMAS[name])
            for d in docs:
                for k, (desc, m) in enumerate(mutations(d)):
                    if k % stride: continue
                    total += 1
                    a, b = not list(ref.iter_errors(m)), not lite.validate(m, SCHEMAS[name])
                    if a != b:
                        mismatches += 1
                        if len(details) < 10: details.append("%s %s ref_valid=%s lite_valid=%s" % (name, desc, a, b))
        print("\ndifferential: %d mutations, %d mismatches" % (total, mismatches))
        self.assertGreater(total, 3000)
        self.assertEqual(mismatches, 0, "\n".join(details))


if __name__ == "__main__":
    unittest.main()
