"""Opens every page of a running platform in a headless browser and fails on console or page errors.

Usage: python platform/web/tests/smoke_pages.py http://localhost:8765 <project-id>
Needs: pip install playwright && python -m playwright install chromium
"""
import sys

from playwright.sync_api import sync_playwright

base, pid = sys.argv[1].rstrip("/"), sys.argv[2]
pages = ["/", "/tasks", f"/p/{pid}", f"/p/{pid}/dev", f"/p/{pid}/files", f"/p/{pid}/settings",
         "/library", "/profiles", "/setup", "/admin"]
failed = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1400, "height": 900})
    cur = {"u": ""}
    pg.on("console", lambda m: failed.append((cur["u"], m.text[:200])) if m.type == "error" else None)
    pg.on("pageerror", lambda e: failed.append((cur["u"], str(e)[:200])))
    pg.goto(base + "/")
    pg.evaluate(f"localStorage.setItem('ksb-open-project', '{pid}')")
    for u in pages:
        cur["u"] = u
        pg.goto(base + u)
        pg.wait_for_timeout(1500)
        if len(pg.inner_text("body").strip()) < 50:
            failed.append((u, "page is (almost) empty"))
    b.close()
for u, e in failed:
    print(f"FAIL {u}: {e}")
print("OK: all pages render without errors" if not failed else f"{len(failed)} problem(s)")
sys.exit(1 if failed else 0)
