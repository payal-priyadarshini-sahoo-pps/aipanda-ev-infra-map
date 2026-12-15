"""Explore the VAHAN dashboard form (state level) and dump the result table."""
import sys, time
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]
URL = "https://vahan.parivahan.gov.in/vahan4dashboard/vahan/view/reportview.xhtml"

def pick(pg, widget_id, text):
    pg.click(f"#{widget_id}")
    pg.wait_for_timeout(600)
    pg.locator(f"#{widget_id}_items li", has_text=text).first.click()
    pg.wait_for_timeout(1500)

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(viewport={"width": 1600, "height": 1200})
    pg.goto(URL, wait_until="networkidle", timeout=90000)
    pick(pg, "j_idt39", "Uttar Pradesh")
    rto_items = pg.locator("#selectedRto_items li").all_inner_texts()
    print("RTO options:", len(rto_items), rto_items[:6], rto_items[-3:])
    pick(pg, "yaxisVar", "Vehicle Category")
    pick(pg, "xaxisVar", "Fuel")
    pick(pg, "selectedYearType", "Calendar Year")
    pick(pg, "selectedYear", "Till Today")
    pg.click("#j_idt72")
    pg.wait_for_load_state("networkidle")
    pg.wait_for_timeout(4000)
    open(f"{OUT}/vahan_result.html", "w", encoding="utf-8").write(pg.content())
    pg.screenshot(path=f"{OUT}/vahan_result.png", full_page=False)
    b.close()
print("ok")
