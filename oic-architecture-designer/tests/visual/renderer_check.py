# release-scan: allow-secret-markers
"""Behavioural tests for the HTML renderer (dev-only: pip install playwright; uses installed Chrome).
Usage: python test_renderer.py <rendered.html> <outdir>"""
import pathlib, re, sys
from playwright.sync_api import sync_playwright

html, out = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
fails = []
def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name, info); 
    if not ok: fails.append(name)

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    ctx = b.new_context(viewport={"width": 1672, "height": 941}, accept_downloads=True)
    pg = ctx.new_page(); reqs = []; errs = []
    pg.on("request", lambda r: reqs.append(r.url)); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(html.as_uri()); pg.wait_for_timeout(600)
    check("no network requests (offline)", all(u.startswith(("file:", "data:", "blob:")) for u in reqs), str([u for u in reqs if not u.startswith(("file:", "data:"))]))
    check("no page errors", not errs, str(errs))
    check("no label collisions", pg.evaluate("OICRenderer.layout().collisions.length") == 0)
    check("all model nodes drawn", pg.evaluate("document.querySelectorAll('.node').length") == pg.evaluate("OICRenderer.layout().nodes.length") > 0)
    k0 = pg.evaluate("OICRenderer.view().k")
    pg.click("#zIn"); pg.wait_for_timeout(500); k1 = pg.evaluate("OICRenderer.view().k")
    check("zoom in", k1 > k0 * 1.2, f"{k0:.2f}->{k1:.2f}")
    pg.click("#zOut"); pg.click("#zOut"); pg.wait_for_timeout(700); k2 = pg.evaluate("OICRenderer.view().k")
    check("zoom out", k2 < k1, f"{k2:.2f}")
    x0 = pg.evaluate("OICRenderer.view().x"); pg.mouse.move(800, 300); pg.mouse.down(); pg.mouse.move(900, 340, steps=5); pg.mouse.up()
    check("pan by drag", abs(pg.evaluate("OICRenderer.view().x") - x0 - 100) < 2)
    pg.click("#zFit"); pg.wait_for_timeout(700)
    v = pg.evaluate("OICRenderer.view()"); L = pg.evaluate("({W:OICRenderer.layout().W,H:OICRenderer.layout().H})")
    check("fit-to-screen restores view and fits viewport", abs(v["k"] - k0) < 0.01 and v["x"] >= 0 and v["x"] + L["W"] * v["k"] <= 1672 and v["y"] + L["H"] * v["k"] <= 941)
    with pg.expect_download() as d: pg.click("#xSvg")
    svg = pathlib.Path(d.value.path()).read_text(encoding="utf8"); (out / "export.svg").write_text(svg, encoding="utf8")
    check("SVG export standalone", svg.startswith("<svg") and "animateMotion" in svg and "href=\"http" not in svg and "<script" not in svg, f"{len(svg)} bytes")
    with pg.expect_download() as d: pg.click("#xPng2")
    d.value.save_as(out / "export@2x.png")
    from PIL import Image
    im = Image.open(out / "export@2x.png"); check("PNG export 2x", im.width % 2 == 0 and im.width > 1500, str(im.size))
    check("SVG embeds Inter font faces", svg.count("@font-face") == 3 and "font/woff2;base64" in svg)
    check("fonts loaded in page", pg.evaluate("document.fonts.check('500 20px Inter')"))
    # --- export fidelity: render the exported SVG in a fresh page at 2x and diff against the exported PNG
    import numpy as np
    pg2 = ctx.new_page(); pg2.goto((out / "export.svg").resolve().as_uri()); pg2.wait_for_timeout(500)
    w, h = im.width // 2, im.height // 2
    pg2.set_viewport_size({"width": w, "height": h}); pg2.close()
    ctx2 = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2)
    p3 = ctx2.new_page(); p3.goto((out / "export.svg").resolve().as_uri()); p3.wait_for_timeout(500)
    p3.evaluate("document.documentElement.pauseAnimations(); document.documentElement.setCurrentTime(0)")
    p3.screenshot(path=str(out / "svg-rendered@2x.png"))
    a = np.asarray(Image.open(out / "svg-rendered@2x.png").convert("RGB"), dtype=np.int16)
    c = np.asarray(im.convert("RGB"), dtype=np.int16)
    same_size = a.shape == c.shape
    frac = float((np.abs(a - c).max(axis=2) > 24).mean()) if same_size else 1.0
    check("PNG matches rendered SVG (<0.6% differing px; only pulse dots differ)", same_size and frac < 0.006, f"size={a.shape[:2]} vs {c.shape[:2]} diff={frac*100:.3f}%")
    check("export has no credentials-like strings", not re.search(r"csfkey|password|wallet", svg, re.I))
    b.close()
sys.exit(1 if fails else 0)
