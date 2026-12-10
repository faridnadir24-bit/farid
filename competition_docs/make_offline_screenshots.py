"""Render all REVAL-NPK pages without opening a network URL.

Uses FastAPI TestClient as an intercepted API transport and Playwright set_content,
so it also works in browser sandboxes that block localhost navigation.
"""
from __future__ import annotations
import json, os, sys, tempfile
from pathlib import Path
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
OUT = ROOT / "competition_docs" / "screenshots_v04"
ROUTES = [
    ("beranda", "/"), ("dashboard", "/dashboard"), ("dataset", "/data"),
    ("kalkulator-npk", "/calc"), ("optimization-lab", "/optimize"),
    ("verified-ledger", "/ledger"), ("risk-simulation", "/risk"),
    ("scientific-evidence", "/evidence"), ("roadmap", "/roadmap"), ("about", "/about"),
]

sys.path.insert(0, str(ROOT))
from reval_npk.api import app


def build_html() -> str:
    html = (WEB / "index.html").read_text(encoding="utf-8")
    css = (WEB / "style.css").read_text(encoding="utf-8")
    js = (WEB / "app.js").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="style.css">', '<base href="http://reval.test/"><style>' + css + '</style>')
    html = html.replace('<script src="app.js"></script>', '<script>' + js + '</script>')
    return html


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    html = build_html()
    audit = []
    temp_db = tempfile.TemporaryDirectory(prefix="reval-npk-visual-")
    os.environ["REVAL_DB"] = str(Path(temp_db.name) / "ledger.db")
    with sync_playwright() as p:
        launch = {"executable_path": os.environ["REVAL_CHROMIUM"]} if os.environ.get("REVAL_CHROMIUM") else {}
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--no-proxy-server"], **launch)
        try:
            for viewport, width, height in (("desktop", 1440, 1000), ("mobile", 390, 844)):
                client = TestClient(app)
                page = browser.new_page(viewport={"width": width, "height": height})
                page.set_default_timeout(8000)
                errors: list[str] = []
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
                page.set_content(html, wait_until="domcontentloaded")
                page.wait_for_selector("#app h1")
                for index, (slug, route_name) in enumerate(ROUTES, 1):
                    page.evaluate("r => { location.hash = r; }", route_name)
                    page.wait_for_selector("#app h1")
                    page.wait_for_timeout(180)
                    dims = page.evaluate("({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth,inner:innerWidth})")
                    imgs = page.locator("#app img").evaluate_all("els => els.map(e=>({alt:e.alt,loaded:e.complete&&e.naturalWidth>0}))")
                    entry = {
                        "viewport": viewport, "route": route_name,
                        "document_width": dims["client"], "document_scroll_width": dims["scroll"],
                        "horizontal_overflow": dims["scroll"] > dims["client"],
                        "h1_count": page.locator("#app h1").count(),
                        "image_assets": imgs, "console_errors_so_far": len(errors),
                    }
                    audit.append(entry)
                    filename = f"{viewport}-{index:02d}-{slug}.png"
                    page.screenshot(path=str(OUT / filename), full_page=True)
                    if entry["horizontal_overflow"] or entry["h1_count"] != 1 or any(not im["loaded"] for im in imgs):
                        raise RuntimeError(f"Visual audit failed: {entry}")
                if errors:
                    raise RuntimeError(f"Console errors at {viewport}: {errors}")
                page.close()
                client.close()
        finally:
            browser.close()
    temp_db.cleanup()
    (OUT / "visual-audit.json").write_text(json.dumps({"screenshots": len(audit), "results": audit}, indent=2), encoding="utf-8")
    (OUT / "README.txt").write_text(
        "REVAL-NPK v0.3.0 — screenshot aktual hasil render browser.\n"
        "20 PNG: 10 halaman desktop (1440 px) dan 10 halaman mobile (390 px).\n"
        "Dibuat melalui Playwright + FastAPI TestClient dengan API yang diintersepsi;\n"
        "tidak memerlukan navigasi jaringan ke localhost. visual-audit.json berisi\n"
        "lebar dokumen, jumlah H1, status pemuatan gambar, dan ringkasan console.\n"
        "Seluruh tampilan adalah prototipe demonstrasi, bukan bukti implementasi lapangan.\n",
        encoding="utf-8",
    )
    print(f"Berhasil membuat {len(audit)} screenshot di {OUT}")

if __name__ == "__main__":
    main()
