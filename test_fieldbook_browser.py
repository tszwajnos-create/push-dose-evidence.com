"""Browser smoke checks against the actual generated site, with no fixture data."""
import contextlib
import http.server
import json
import socketserver
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

@contextlib.contextmanager
def server():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    with socketserver.TCPServer(("127.0.0.1", 0), Quiet) as httpd:
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{httpd.server_address[1]}/"
        finally:
            httpd.shutdown()

def run():
    with server() as root, sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width":1440,"height":900})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        def go(path=""):
            page.goto(root+path)
            page.locator("#screen h1").wait_for()
            assert page.locator("#screen").is_visible()
        page.emulate_media(color_scheme="dark")
        go()
        theme=page.get_by_role("button", name="Dark mode")
        assert theme.get_attribute("aria-pressed")=="true"
        assert page.locator("html").get_attribute("data-theme")=="dark"
        theme.click()
        assert page.locator("html").get_attribute("data-theme")=="light"
        page.reload()
        theme.wait_for()
        assert theme.get_attribute("aria-pressed")=="false"
        theme.click()
        assert theme.get_attribute("aria-pressed")=="true"
        assert page.locator(".lead a, .dateline a").count() > 0
        catalog = json.loads(Path("catalog.json").read_text())["studies"]
        manifest = json.loads(Path("data/pdf_manifest.json").read_text())["articles"]
        a = next(a for a in catalog if str(a.get("pmid","")).isdigit() and manifest.get(str(a["pmid"]),{}).get("status")!="retracted")
        pmid = str(a["pmid"])
        go("browse/?q="+pmid)
        assert page.locator(".row").count() >= 1
        page.locator(".row button").first.click()
        go("browse/?saved=1")
        assert page.locator(".row").count()==1
        go("study/?pmid="+pmid)
        assert page.locator(".paper").is_visible()
        assert page.locator("html").get_attribute("data-theme")=="dark"
        assert page.get_by_role("button", name="Dark mode").get_attribute("aria-pressed")=="true"
        if page.locator("textarea").count():
            page.locator("#club summary").click()
            page.locator("textarea").first.fill("Review methods")
            page.reload()
            page.locator("#club summary").click()
            page.locator("textarea").first.wait_for()
            assert page.locator("textarea").first.input_value()=="Review methods"
        for path in ("?view=week","browse/?view=atlas","archive/","trials/","pdfs/","editorial/","?view=notices"):
            go(path)
        page.set_viewport_size({"width":390,"height":844})
        go()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.get_by_role("button",name="Dark mode").is_visible()
        page.get_by_role("button",name="Dark mode").click()
        assert page.locator("html").get_attribute("data-theme")=="light"
        page.locator("#menu").click()
        page.locator("#nav a[href$='archive/']").click()
        page.locator("#screen h1").wait_for()
        assert "Past issues" in page.locator("#screen h1").inner_text()
        assert not errors, errors
        browser.close()
    print("Fieldbook browser: live records, saved state, notes, routes and mobile checks passed.")

if __name__=="__main__":
    run()
