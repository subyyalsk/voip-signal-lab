"""Optional Playwright test. Run from the repository root."""
from pathlib import Path
import os
import tempfile
import sys
import time
import subprocess
from urllib.request import urlopen
from urllib.error import URLError
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
app = "SignalLab"
entry = "app.py"
url = "http://127.0.0.1:8114"
command = [sys.executable if entry.endswith(".py") else "node", entry]
errors = []
with tempfile.TemporaryDirectory() as data:
    process = subprocess.Popen(command, cwd=root, env={**os.environ,"PORT":"8114","APP_ENV":"demo",
        "APP_TOKEN":"local-demo", "DATA_DIR":data, "CRM_URL":"", "OLLAMA_MODEL":""})
    try:
        for _ in range(100):
            try:
                if process.poll() is not None:
                    raise RuntimeError("Service exited")
                with urlopen(url+"/healthz",timeout=2) as response:
                    break
            except URLError:
                time.sleep(.15)
        with sync_playwright() as browser_api:
            browser=browser_api.chromium.launch()
            page=browser.new_page(viewport={"width":1380,"height":900})
            page.on("pageerror",lambda err:errors.append(str(err)))
            page.goto(url)
            expect(page.locator("#desk")).to_be_visible()
            if app=="TracePilot":
                page.locator("#sample").click()
                expect(page.locator("#result")).to_contain_text("RB-CRM-03")
                page.get_by_placeholder("Responder or team").fill("On-call")
                page.get_by_placeholder("Decision or resolution notes").fill("Impact verified")
                page.get_by_role("button",name="Open ticket").click()
                expect(page.locator("#result")).to_contain_text("Resolve ticket")
            if app=="Switchyard":
                page.get_by_role("button",name="Start canary").click()
                page.locator("#fault").click()
                expect(page.locator("#events")).to_contain_text("auto-stop")
            if app=="CallLedger":
                page.locator("#example").click()
                expect(page.locator("#detail")).to_contain_text("billing")
                page.get_by_label("Follow-up owner").fill("Team A")
                page.get_by_label("Case stage").select_option("assigned")
                page.get_by_role("button",name="Save follow-up").click()
                expect(page.locator("#detail")).to_contain_text("Team A")
            if app=="SignalLab":
                page.locator("#example").click()
                expect(page.locator("#detail")).to_contain_text("downlink")
                page.locator("#kind").select_option("sip")
                page.locator("#example").click()
                expect(page.locator("#detail")).to_contain_text("demo-10")
            for size in [1380,390]:
                page.set_viewport_size({"width":size,"height":900})
                page.screenshot(path=str(root/f"dashboard-{size}.png"),full_page=True)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"), "Horizontal overflow"
            assert not errors,errors
            browser.close()
    finally:
        process.terminate()
        process.wait(timeout=15)
