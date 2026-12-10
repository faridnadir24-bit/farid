"""Uji end-to-end (Playwright, Chromium): navigasi keyboard, tanpa error konsol, tanpa overflow mobile, alur ledger lewat UI."""
import os, socket, subprocess, sys, time
import pytest
pw = pytest.importorskip("playwright.sync_api")

@pytest.fixture(scope="module")
def server(tmp_path_factory):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    env = dict(os.environ, REVAL_DB=str(tmp_path_factory.mktemp("e2e") / "e.db"))
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "reval_npk.api:app", "--port", str(port), "--log-level", "warning"], env=env, cwd=os.path.dirname(os.path.dirname(__file__)))
    for _ in range(50):
        try: socket.create_connection(("127.0.0.1", port), 0.2).close(); break
        except OSError: time.sleep(0.2)
    yield f"http://127.0.0.1:{port}"; p.terminate(); p.wait(5)

@pytest.fixture(scope="module")
def browser():
    try:
        with pw.sync_playwright() as p:
            b = p.chromium.launch(**({"executable_path":os.environ["REVAL_CHROMIUM"]} if os.environ.get("REVAL_CHROMIUM") else {})); yield b; b.close()
    except Exception as e: pytest.skip(f"Chromium tidak tersedia: {e}")

ROUTES = ["/", "/dashboard", "/data", "/calc", "/optimize", "/ledger", "/risk", "/evidence", "/roadmap", "/about"]

def test_all_pages_no_errors_and_no_mobile_overflow(server, browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True); pg = ctx.new_page(); errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None); pg.on("pageerror", lambda e: errs.append(str(e)))
    for r in ROUTES:
        pg.goto(f"{server}/#{r}"); pg.wait_for_timeout(900)
        assert "Ditolak / gagal" not in pg.inner_text("#app"), r
        assert pg.evaluate("document.documentElement.scrollWidth") <= 391, f"overflow horizontal di {r}"
    assert errs == []

def test_keyboard_navigation(server, browser):
    pg = browser.new_page(); pg.goto(server + "/#/"); pg.wait_for_timeout(500)
    pg.keyboard.press("Tab"); assert pg.evaluate("document.activeElement.className") == "skip"       # tautan lewati konten
    for _ in range(3): pg.keyboard.press("Tab")
    assert pg.evaluate("document.activeElement.tagName") == "A"; pg.keyboard.press("Enter"); pg.wait_for_timeout(400)
    assert pg.url.split("#")[1] != "/"

def test_calculator_recomputes(server, browser):
    pg = browser.new_page(); pg.goto(server + "/#/calc"); pg.wait_for_selector("#res table")
    pg.fill("#c2", "10"); pg.wait_for_timeout(500); assert "Unsur pembatas: K" in pg.inner_text("#res") or "Unsur pembatas: N" in pg.inner_text("#res")
    pg.fill("#c0", "-1"); pg.wait_for_timeout(500); assert "Ditolak / gagal" in pg.inner_text("#res")                # input negatif ditolak

def test_ledger_ui_rejects_over_budget(server, browser):
    pg = browser.new_page(); pg.goto(server + "/#/ledger"); pg.wait_for_selector("#rq")
    pg.select_option("#rt", "export"); pg.fill("#rm", "1.5"); pg.click("#rq"); pg.wait_for_timeout(400)
    pg.locator("button[data-a='approve']").first.click(); pg.wait_for_timeout(500)
    assert "Pengambilan ditahan" in pg.inner_text("#app")
