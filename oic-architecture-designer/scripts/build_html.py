#!/usr/bin/env python3
"""Embed a workflow JSON model into the offline HTML renderer.

Usage:  python build_html.py WORKFLOW.json OUTPUT.html [--header-label "My Product"]

Validates against schemas/workflow.schema.json (mandatory; fails closed). Standard library only.
"""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "assets" / "renderer-template.html"
SCHEMA = ROOT / "schemas" / "workflow.schema.json"
FONTS = ROOT / "assets" / "fonts"


def font_css() -> str:
    """Inline Inter (SIL OFL 1.1, latin subset) as base64 so output is fully offline."""
    import base64
    out = []
    for w in (300, 400, 500):
        b = base64.b64encode((FONTS / f"inter-latin-{w}-normal.woff2").read_bytes()).decode()
        out.append("@font-face{font-family:Inter;font-style:normal;font-weight:%d;font-display:block;src:url(data:font/woff2;base64,%s) format('woff2')}" % (w, b))
    return "".join(out)


def safe_json(obj) -> str:
    # Prevent </script> or <!-- from terminating the embedding element.
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def render_html(model: dict, header_label: str | None = None) -> str:
    """Return the offline HTML for a schema-valid model (validation is mandatory and fails closed)."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from oic_iar.schemas import require_valid
    require_valid(model, "workflow.schema.json", "workflow model")
    html = TEMPLATE.read_text(encoding="utf8")
    opts = {"headerLabel": header_label} if header_label else {}
    return html.replace("__WORKFLOW_JSON__", safe_json(model)).replace("__RENDER_OPTIONS__", safe_json(opts)).replace("__FONT_FACE_CSS__", font_css())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("workflow")
    ap.add_argument("output")
    ap.add_argument("--header-label", default=None)
    a = ap.parse_args()
    model = json.loads(pathlib.Path(a.workflow).read_text(encoding="utf8"))
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from oic_iar.schemas import ValidationFailed
    try:
        html = render_html(model, a.header_label)
    except ValidationFailed as e:
        print("error:", e, file=sys.stderr)
        for m in e.errors[:15]:
            print("  ", m, file=sys.stderr)
        return 2
    pathlib.Path(a.output).write_text(html, encoding="utf8")
    print(f"wrote {a.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
