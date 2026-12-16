"""Backup demo: screenshots of each step of the live app (local, port 8517) assembled into a PDF walkthrough."""
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
IMG = OUT / "walk"
IMG.mkdir(exist_ok=True)
STEPS = [("India", 0, "National screen: 29,277 stations; UP has the most 2024 EV registrations → deep pilot."),
         ("Overview", 0, "Headline for the chosen budget: sites funded, energy, first-time access; profitable sites left to private bids."),
         ("Overview", 700, "Same money, two ways: flat grants go to places the market already serves."),
         ("Map", 0, "Map coloured by action: fund, invite private bid, needs support, redesign; click a site for its reasons."),
         ("Planner", 0, "The funded list with support per site, stability and verify-first flags; CSV export."),
         ("Scenarios", 0, "Low / base / high side by side: what the same budget buys in each."),
         ("Stress", 0, "If the list is committed today: cost under 7 stress cases; robust costing keeps it within budget."),
         ("Requirements", 0, "Charger requirement estimates 2026/2027/2030 by district and expressway."),
         ("Site file", 0, "One-page site file for the active scenario and plan, with a record inspector."),
         ("Evidence", 0, "Validation V1-V3, record and placement tests, verify-first queue."),
         ("Method", 0, "Method, data cleaning, scaling roadmap, provenance and assumptions with sources.")]
DECK = {"India": "tab0", "Overview": "tab1", "Map": "tab2", "Stress": "tab4", "Site file": "tab6", "Evidence": "tab7"}  # images used by make_deck.py
shots = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1440, "height": 860})
    pg.goto("http://localhost:8517", wait_until="networkidle"); pg.wait_for_timeout(40000)
    for i, (t, sc, cap) in enumerate(STEPS):
        pg.locator(f"[data-testid='stButtonGroup'] button:has-text('{t}')").first.click()
        pg.wait_for_timeout(14000 if t in ("Map", "India", "Scenarios") else 8000)
        pg.mouse.move(900, 500)
        if sc:
            pg.mouse.wheel(0, sc); pg.wait_for_timeout(1500)
        f = IMG / f"step{i:02d}.png"; pg.screenshot(path=str(f)); shots.append((f, cap))
        if t in DECK and not sc:
            pg.screenshot(path=str(OUT / "img" / f"{DECK[t]}.png"))
        if sc:
            pg.mouse.wheel(0, -3000)
    body = "".join(f"<section><div class='c'>{i+1}. {c}</div><img src='data:image/png;base64,{base64.b64encode(f.read_bytes()).decode()}'></section>" for i, (f, c) in enumerate(shots))
    html = ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>@page{size:1280px 820px;margin:0}body{margin:0;font-family:'Segoe UI',Arial}"
            "section{width:1280px;height:820px;page-break-after:always;padding:14px 20px;box-sizing:border-box}.c{font-size:20px;font-weight:600;color:#141414;margin-bottom:8px}"
            "img{width:100%;border:1px solid #ccc}</style></head><body>" + body + "</body></html>")
    (OUT / "AIPANDA_Backup_Walkthrough.html").write_text(html, encoding="utf-8")
    pg2 = b.new_page(); pg2.goto((OUT / "AIPANDA_Backup_Walkthrough.html").as_uri())
    pg2.pdf(path=str(OUT / "AIPANDA_Backup_Walkthrough.pdf"), width="1280px", height="820px", print_background=True)
    b.close()
print("walkthrough saved", len(shots))
