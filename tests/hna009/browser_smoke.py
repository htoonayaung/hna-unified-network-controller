"""Playwright interactive smoke: login, LIVE mode, router click,
link inspection, tunnel state, CSPF preview, stale handling.
Usage: HNA_TEST_TOKEN=... python browser_smoke.py [base_url] [out_dir]"""
import os, sys, json
from playwright.sync_api import sync_playwright

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18099"
out = sys.argv[2] if len(sys.argv) > 2 else "/tmp/hna009-shots"
os.makedirs(out, exist_ok=True)
token = os.environ["HNA_TEST_TOKEN"]
results = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 1400, "height": 900})
    page.goto(base)
    page.fill("#token", token)
    page.click("#login-form button[type=submit], #login-form button")
    page.wait_for_selector("#workspace:not([hidden])", timeout=10000)
    page.wait_for_timeout(500)
    results["mode"] = page.evaluate("document.body.dataset.mode")
    results["rev"] = page.text_content("#fixture-rev")
    page.screenshot(path=f"{out}/01-live-topology.png")
    # router click R1
    page.click("g.node[aria-label='Inspect R1']")
    page.wait_for_timeout(800)
    results["inspector"] = page.text_content("#device-detail")[:200]
    page.screenshot(path=f"{out}/02-router-r1.png")
    # link inspection
    page.click("line.edge-hit >> nth=0", force=True)
    page.wait_for_timeout(300)
    results["link_info"] = page.text_content("#link-info")
    # tunnel table
    results["tunnels"] = page.text_content("#tunnels")[:400]
    # CSPF preview
    page.click("#calculate")
    page.wait_for_timeout(1500)
    results["preview"] = page.text_content("#result")[:300]
    results["plan_error"] = page.text_content("#plan-error")
    page.screenshot(path=f"{out}/03-cspf-preview.png")
    b.close()
print(json.dumps(results, indent=1))
assert results["mode"] in ("LIVE", "STALE"), results
assert "R1" in results["inspector"]
assert "cost" in results["link_info"]
print("BROWSER_SMOKE_OK mode=" + results["mode"])
