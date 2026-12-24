#!/usr/bin/env python3
"""Developer tool: render the diagram PNGs used in the documentation. NOT needed to use the skill.

  python tools/render_png.py examples      docs/examples/*/output*/diagram.html -> docs/examples/*/diagram*.png (2x)
  python tools/render_png.py gallery       every designed scenario in the test fixtures -> docs/gallery/*.png (1.5x) and three overview sheets
  python tools/render_png.py file IN.html OUT.png [SCALE]

Needs:  pip install playwright pillow   and an installed Chromium-based browser (Edge or Chrome; set BROWSER=chrome to use Chrome).
The PNG is rasterised from the renderer's own SVG export (the same picture the SVG and PNG buttons produce), without the viewer controls."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIX = ROOT / "oic-architecture-designer" / "tests" / "fixtures" / "scenarios"
PAGE = "<!doctype html><meta charset=utf-8><style>html,body{margin:0;background:#FCF6EF}svg{display:block}</style>%s"


def render_many(jobs, default_scale):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel=os.environ.get("BROWSER", "msedge"))
        for html, png, scale in jobs:
            pg = b.new_page(viewport={"width": 1672, "height": 941}, device_scale_factor=scale or default_scale)
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(pathlib.Path(html).resolve().as_uri())
            pg.wait_for_function("window.OICRenderer && window.OICRenderer.layout()")
            pg.wait_for_timeout(300)
            svg = pg.evaluate("window.OICRenderer.exportSvg()")
            pg.close()
            pg = b.new_page(viewport={"width": 800, "height": 600}, device_scale_factor=scale or default_scale)
            pg.set_content(PAGE % svg)
            pg.wait_for_timeout(300)
            pg.evaluate("var s=document.querySelector('svg'); s.pauseAnimations && s.setCurrentTime(1.9)")
            pg.locator("svg").screenshot(path=str(png))
            pg.close()
            if errs:
                print("page errors in", html, errs)
            print("rendered", png)
        b.close()


def optimise(png):
    try:
        from PIL import Image
    except ImportError:
        return
    im = Image.open(png).convert("RGB")
    im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(png, optimize=True)


def examples():
    jobs = []
    for out in sorted((ROOT / "docs" / "examples").glob("*/output*/diagram.html")):
        suffix = out.parent.name[len("output"):]
        jobs.append((out, out.parent.parent / ("diagram%s.png" % suffix), 2))
    render_many(jobs, 2)
    for _, png, _ in jobs:
        optimise(png)


def gallery():
    from PIL import Image, ImageDraw, ImageFont
    out = ROOT / "docs" / "gallery"
    out.mkdir(parents=True, exist_ok=True)
    jobs, names = [], []
    with tempfile.TemporaryDirectory() as t:
        for req in sorted(FIX.glob("*.requirements.json")):
            name = req.name[:-len(".requirements.json")]
            if name.startswith("neg-"):
                continue
            o = pathlib.Path(t) / name
            code = subprocess.run([sys.executable, "-I", str(ROOT / "oic-architecture-designer/scripts/oic_pipeline.py"), "requirements", str(req), "-o", str(o)],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONUTF8="1")).returncode
            if code != 0:
                print("skipped (blocked or failed, exit %d): %s" % (code, name))
                continue
            jobs.append((o / "diagram.html", out / (name + ".png"), 1.5)); names.append(name)
        render_many(jobs, 1.5)
    for _, png, _ in jobs:
        optimise(png)
    (out / "index.json").write_text(json.dumps(names, indent=2) + "\n", encoding="utf8", newline="\n")
    # overview sheets: two columns, scaled so every label stays legible at a normal GitHub width
    try:
        font = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        font = ImageFont.load_default()
    for prefix, label in (("erp", "ERP"), ("hcm", "HCM"), ("scm", "SCM")):
        items = [n for n in names if n.startswith(prefix)]
        if not items:
            continue
        cw = 1000
        cells = []
        for n in items:
            im = Image.open(out / (n + ".png")).convert("RGB")
            cells.append((n, im.resize((cw, round(im.height * cw / im.width)), Image.LANCZOS)))
        rows = [cells[i:i + 2] for i in range(0, len(cells), 2)]
        height = sum(max(c[1].height for c in r) + 56 for r in rows)
        sheet = Image.new("RGB", (cw * 2 + 30, height), "#FCF6EF")
        d = ImageDraw.Draw(sheet)
        y = 0
        for r in rows:
            for k, (n, im) in enumerate(r):
                d.text((k * (cw + 30) + 8, y + 10), n, fill="#0F0F0D", font=font)
                sheet.paste(im, (k * (cw + 30), y + 56))
            y += max(c[1].height for c in r) + 56
        sheet.save(out / ("overview-%s.png" % label.lower()), optimize=True)
        print("sheet", label, len(items))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "examples":
        examples()
    elif mode == "gallery":
        gallery()
    elif mode == "file" and len(sys.argv) >= 4:
        render_many([(sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 2)], 2)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
