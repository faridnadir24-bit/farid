"""Mengambil screenshot AKTUAL dari aplikasi yang berjalan di http://localhost:8765 (jalankan server dahulu)."""
import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT = Path(__file__).parent / "screenshots"; BASE = os.environ.get("REVAL_URL", "http://localhost:8765") + "/#"
PAGES = {"01-beranda": "/", "02-dashboard": "/dashboard", "03-dataset": "/data", "04-kalkulator-npk": "/calc", "05-optimization-lab": "/optimize", "07-risk-simulation": "/risk", "08-evidence": "/evidence", "09-roadmap": "/roadmap", "10-about": "/about"}
with sync_playwright() as p:
    b = p.chromium.launch(**({"executable_path":os.environ["REVAL_CHROMIUM"]} if os.environ.get("REVAL_CHROMIUM") else {}))
    for tag, vp in (("desktop", {"width": 1366, "height": 900}), ("mobile", {"width": 390, "height": 844})):
        ctx = b.new_context(viewport=vp, device_scale_factor=1 if tag == "desktop" else 2, is_mobile=tag == "mobile"); pg = ctx.new_page()
        if tag == "desktop":                                                  # alur ledger dijalankan sekali lewat UI
            pg.goto(BASE + "/ledger"); pg.wait_for_selector("#rq"); pg.click("#rs"); pg.wait_for_selector("#rq")
            def act(label, nth=0):
                pg.locator(f"button[data-a='{label}']").nth(nth).click(); pg.wait_for_timeout(350)
            pg.fill("#rm", "0.3"); pg.select_option("#rt", "biochar"); pg.click("#rq"); pg.wait_for_timeout(350)
            for a in ("approve", "dispatch", "processing", "return-pending", "return"): act(a)
            pg.click("#rok"); pg.wait_for_timeout(350); act("verify")
            pg.fill("#rm", "1.0"); pg.select_option("#rt", "export"); pg.click("#rq"); pg.wait_for_timeout(350); act("approve")   # ditolak: melebihi saldo
            pg.wait_for_timeout(300)
        for name, route in PAGES.items():
            pg.goto(BASE + route); pg.wait_for_timeout(1500 if route == "/risk" else 800)
            if route == "/risk": pg.click("#mc"); pg.wait_for_selector("#mco table", timeout=60000); pg.wait_for_timeout(500)
            pg.screenshot(path=str(OUT / f"{tag}-{name}.png"), full_page=True)
        pg.goto(BASE + "/ledger"); pg.wait_for_selector("#rq"); pg.wait_for_timeout(600)
        pg.screenshot(path=str(OUT / f"{tag}-06-verified-ledger.png"), full_page=True)
        ctx.close()
    b.close()
print(sorted(x.name for x in OUT.glob("*.png")))
