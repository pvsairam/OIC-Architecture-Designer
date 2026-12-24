"""Documentation tests (they skip themselves when run from a package that has no repository tools/ or docs/ folder)."""
import pathlib, re, subprocess, sys, unittest

SKILL = pathlib.Path(__file__).resolve().parents[1]
ROOT = SKILL.parent
TOOLS = ROOT / "tools"
PUBLIC_DOCS = ["README.md", "SECURITY.md", "CONTRIBUTING.md", "CHANGELOG.md", "docs/INSTALL.md", "docs/USAGE.md", "docs/PLATFORM_SUPPORT.md",
               "docs/TROUBLESHOOTING.md", "docs/gallery.md", "oic-architecture-designer/SKILL.md"]


def run(script, *args):
    import os
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run([sys.executable, "-I", str(TOOLS / script), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=ROOT)


@unittest.skipUnless((TOOLS / "build_examples.py").exists() and (ROOT / "docs" / "examples").exists(), "repository checkout only")
class Docs(unittest.TestCase):
    def test_examples_match_the_pipeline(self):
        r = run("build_examples.py", "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_every_example_has_a_diagram_png_for_designed_runs(self):
        for d in sorted((ROOT / "docs" / "examples").glob("0[1-5]-*")):
            self.assertTrue(list(d.glob("diagram*.png")), d.name)

    def test_relative_links_and_anchors_resolve(self):
        r = run("check_links.py")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_public_docs_have_no_em_dashes(self):
        for f in PUBLIC_DOCS:
            self.assertNotIn("\u2014", (ROOT / f).read_text(encoding="utf8"), f)

    def test_privacy_claim_is_not_absolute(self):
        for f in PUBLIC_DOCS:
            t = (ROOT / f).read_text(encoding="utf8")
            self.assertIsNone(re.search(r"(?i)nothing leaves your machine", t), f)

    def test_skill_diagram_svg_has_no_negative_dimensions(self):
        svg = (ROOT / "docs" / "images" / "skill-architecture.svg").read_text(encoding="utf8")
        self.assertIsNone(re.search(r'(?:width|height)="-', svg))

    def test_workflows_pass_inputs_through_the_environment(self):
        for wf in (ROOT / ".github" / "workflows").glob("*.yml"):
            for i, line in enumerate(wf.read_text(encoding="utf8").splitlines(), 1):
                if "${{" in line and ("inputs." in line or "github.event" in line or "head_ref" in line):
                    self.assertTrue(re.match(r"\s+[A-Z_]+:\s", line), "%s:%d uses an expression outside env: %s" % (wf.name, i, line.strip()))


if __name__ == "__main__":
    unittest.main()
