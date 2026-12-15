"""Take screenshots of every tab of the running app (needs: streamlit running on :8501)."""
import sys
from playwright.sync_api import sync_playwright
out = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(viewport={"width": 1500, "height": 1000})
    pg.goto("http://localhost:8501", wait_until="networkidle")
    pg.wait_for_selector("text=Same budget, two plans", timeout=90000)
    pg.wait_for_timeout(2000)
    pg.screenshot(path=f"{out}/s_overview.png", full_page=True)
    for name in ["Map", "Budget planner", "Site file", "Data & methods"]:
        pg.get_by_role("tab", name=name).click()
        pg.wait_for_timeout(6000)
        pg.screenshot(path=f"{out}/s_{name.split()[0].lower()}.png", full_page=False)
    b.close()
print("done")
