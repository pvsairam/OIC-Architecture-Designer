"""Capture the rendered diagram at the reference viewport and build a side-by-side image.
Dev-only (needs: pip install playwright pillow; uses installed Chrome).
Usage: python capture.py RENDERED.html OUT_DIR [--reference approved-design-reference.webp]"""
import argparse, pathlib, sys
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("html"); ap.add_argument("out")
ap.add_argument("--reference", default=str(pathlib.Path(__file__).resolve().parents[3] / "private" / "approved-design-reference.webp"))
ap.add_argument("--freeze", action="store_true", help="freeze pulses at mid-path for stable comparison")
a = ap.parse_args()
out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
ref = Image.open(a.reference).convert("RGB")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": ref.width, "height": ref.height}, device_scale_factor=1)
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(pathlib.Path(a.html).resolve().as_uri())
    pg.wait_for_timeout(900)
    pg.evaluate("document.getElementById('stage').pauseAnimations && document.getElementById('stage').setCurrentTime(1.9)")
    pg.wait_for_timeout(150)
    shot = out / "render.png"
    pg.screenshot(path=str(shot))
    b.close()
if errs: print("console:", errs)
r = Image.open(shot).convert("RGB")
W = ref.width
sbs = Image.new("RGB", (W, ref.height * 2 + 56), "#ffffff")
d = ImageDraw.Draw(sbs)
d.text((12, 6), "APPROVED REFERENCE", fill="#000"); sbs.paste(ref, (0, 28))
d.text((12, ref.height + 34), "RENDERED (workflow JSON -> SVG)", fill="#000"); sbs.paste(r, (0, ref.height + 56))
sbs.save(out / "side-by-side.png")
print("saved", shot, out / "side-by-side.png")
