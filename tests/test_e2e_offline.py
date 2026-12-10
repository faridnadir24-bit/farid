"""Browser E2E without navigating to localhost (works in restricted browser sandboxes)."""
from __future__ import annotations
import os
from pathlib import Path
from urllib.parse import urlsplit
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
ROUTES = ["/", "/dashboard", "/data", "/calc", "/optimize", "/ledger", "/risk", "/evidence", "/roadmap", "/about"]

@pytest.fixture(scope="session")
def browser():
    try:
        with sync_playwright() as p:
            opts = {"executable_path": os.environ["REVAL_CHROMIUM"]} if os.environ.get("REVAL_CHROMIUM") else {}
            b = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--no-proxy-server"], **opts)
            yield b
            b.close()
    except Exception as exc:
        pytest.skip(f"Chromium tidak tersedia: {exc}")

@pytest.fixture
def ui(browser, tmp_path, monkeypatch):
    monkeypatch.setenv("REVAL_DB", str(tmp_path / "ledger.db"))
    from reval_npk.api import app
    client = TestClient(app)
    page = browser.new_page(viewport={"width": 1365, "height": 900})
    page.set_default_timeout(5000)
    errors = []
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def dispatch(route):
        req = route.request
        parsed = urlsplit(req.url)
        path = parsed.path
        if req.method == "OPTIONS":
            return route.fulfill(status=204, headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
                "Access-Control-Allow-Headers": "content-type",
            })
        if path.startswith("/api/"):
            target = path + ("?" + parsed.query if parsed.query else "")
            headers = {"content-type": "application/json"} if req.post_data else {}
            response = client.request(req.method, target, content=req.post_data, headers=headers)
            return route.fulfill(status=response.status_code, body=response.content, headers={
                "content-type": response.headers.get("content-type", "application/json"),
                "Access-Control-Allow-Origin": "*",
                "Cache-Control": response.headers.get("cache-control", "no-store"),
            })
        if path.startswith("/assets/"):
            asset = WEB / path.lstrip("/")
            if asset.is_file():
                return route.fulfill(status=200, body=asset.read_bytes(), content_type="image/png")
        return route.fulfill(status=404, body="Not found")

    page.route("**/*", dispatch)
    html = (WEB / "index.html").read_text(encoding="utf-8")
    css = (WEB / "style.css").read_text(encoding="utf-8")
    js = (WEB / "app.js").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="style.css">', '<base href="http://reval.test/"><style>' + css + '</style>')
    html = html.replace('<script src="app.js"></script>', '<script>' + js + '</script>')
    page.set_content(html, wait_until="domcontentloaded")
    # Keep same-document hash navigation inside the offline fixture origin.
    page.evaluate("document.addEventListener('click', e => { const a=e.target.closest('a[href^=\"#\"]'); if(a){ e.preventDefault(); location.hash=a.getAttribute('href'); } }, true)")
    page.wait_for_selector("#app h1")
    yield page, errors
    page.close()

@pytest.mark.parametrize("route", ROUTES)
def test_all_routes_render_without_runtime_errors(ui, route):
    page, errors = ui
    page.evaluate("r => { location.hash = r; }", route)
    page.wait_for_selector("#app h1")
    page.wait_for_timeout(120)
    assert "Ditolak / gagal" not in page.locator("#app").inner_text(), route
    assert errors == [], (route, errors)

def test_mobile_routes_have_no_horizontal_page_overflow(ui):
    page, errors = ui
    page.set_viewport_size({"width": 390, "height": 844})
    for route in ROUTES:
        page.evaluate("r => { location.hash = r; }", route)
        page.wait_for_selector("#app h1")
        page.wait_for_timeout(100)
        dims = page.evaluate("({scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth})")
        assert dims["scroll"] <= dims["client"], (route, dims)
    assert errors == []

def test_calculator_recomputes_and_rejects_negative(ui):
    page, _ = ui
    page.evaluate("location.hash='/calc'")
    page.wait_for_selector("#res table")
    before = page.locator("#res").inner_text()
    page.locator("#c2").fill("10")
    page.wait_for_timeout(150)
    after = page.locator("#res").inner_text()
    assert before != after
    page.locator("#c0").fill("-1")
    page.wait_for_timeout(150)
    assert "Ditolak / gagal" in page.locator("#res").inner_text()

def test_ledger_ui_rejects_over_budget_request(ui):
    page, _ = ui
    page.evaluate("location.hash='/ledger'")
    page.wait_for_selector("#rq")
    page.locator("#rt").select_option("export")
    page.locator("#rm").fill("1.5")
    page.locator("#rq").click()
    page.wait_for_timeout(150)
    page.locator("button[data-a='approve']").first.click()
    page.wait_for_timeout(150)
    assert "Pengambilan ditahan" in page.locator("#app").inner_text()

def test_about_logos_load_and_have_alt_text(ui):
    page, _ = ui
    page.evaluate("location.hash='/about'")
    page.wait_for_selector(".logos img")
    assert page.locator(".logos img").count() == 2
    for img in page.locator(".logos img").all():
        assert img.get_attribute("alt")
        assert img.evaluate("e => e.complete && e.naturalWidth > 0")

def test_keyboard_skip_link_and_navigation(ui):
    page, _ = ui
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className") == "skip"
    link = page.locator('a.i[href="#/calc"]')
    link.focus()
    page.keyboard.press("Enter")
    page.wait_for_function("location.hash === '#/calc'")
    page.wait_for_selector("#res table")
    assert page.evaluate("location.hash") == "#/calc"

def test_mobile_navigation_is_horizontally_scrollable_and_sticky(ui):
    page, _ = ui
    page.set_viewport_size({"width": 390, "height": 844})
    nav = page.locator("#nav")
    style = nav.evaluate("e => ({overflow: getComputedStyle(e).overflowX, scroll: e.scrollWidth, client: e.clientWidth, sticky: getComputedStyle(e.parentElement).position})")
    assert style["overflow"] in ("auto", "scroll")
    assert style["scroll"] > style["client"]
    assert style["sticky"] == "sticky"

def test_basic_accessibility_semantics_on_all_routes(ui):
    page, errors = ui
    assert page.locator("html").get_attribute("lang") == "id"
    for route in ROUTES:
        page.evaluate("r => { location.hash = r; }", route)
        page.wait_for_selector("#app h1")
        page.wait_for_timeout(250)
        audit = page.evaluate("""() => {
          const controls=[...document.querySelectorAll('#app input, #app select, #app textarea')];
          const unlabeled=controls.filter(e=>!(e.labels&&e.labels.length)&&!e.getAttribute('aria-label')&&!e.getAttribute('aria-labelledby')).map(e=>e.id||e.tagName);
          const unnamedButtons=[...document.querySelectorAll('#app button')].filter(e=>!e.innerText.trim()&&!e.getAttribute('aria-label')).length;
          const unnamedLinks=[...document.querySelectorAll('#app a')].filter(e=>!e.innerText.trim()&&!e.getAttribute('aria-label')).length;
          const images=[...document.querySelectorAll('#app img')].filter(e=>!e.getAttribute('alt')).length;
          return {h1:document.querySelectorAll('#app h1').length,unlabeled,unnamedButtons,unnamedLinks,images};
        }""")
        assert audit["h1"] == 1, (route, audit)
        assert audit["unlabeled"] == [], (route, audit)
        assert audit["unnamedButtons"] == 0, (route, audit)
        assert audit["unnamedLinks"] == 0, (route, audit)
        assert audit["images"] == 0, (route, audit)
    assert errors == []
