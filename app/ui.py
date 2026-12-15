"""Design system for the EV Infra Map app: colours, CSS and small HTML components."""

COL = {"Market": "#3b6fd9", "Mandate": "#f08c00", "Covered": "#a3adbb",
       "Build now": "#0f9d74", "Depends on assumptions": "#e8a317", "Wait and watch": "#a3adbb", "": "#cbd5e0",
       "ours": "#0f9d74", "naive": "#e5484d", "high": "#0f9d74", "medium": "#e8a317", "low": "#e5484d"}

FONT = "Inter, 'Segoe UI', system-ui, -apple-system, sans-serif"
PLOTLY_LAYOUT = dict(font=dict(family=FONT, color="#334155", size=12),
                     paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")

CSS = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
:root { --ink:#0b1f3a; --text:#0f172a; --muted:#64748b; --line:#e6e9ef; --bg:#f6f7f9; --brand:#0f9d74; --card:#ffffff; }
html, body, [class*="css"], .stApp, button, input, textarea, select { font-family: Inter, 'Segoe UI', system-ui, sans-serif !important; }
.stApp { background: var(--bg); }
.block-container { padding-top: 1.1rem; padding-bottom: 3rem; max-width: 1480px; }
[data-testid="stAppDeployButton"], [data-testid="stDecoration"], footer, #MainMenu { display:none !important; }
header[data-testid="stHeader"] { background: transparent; }
h1, h2, h3 { letter-spacing: -0.02em; color: var(--text); }

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] { background: #fff; border-right: 1px solid var(--line); }
section[data-testid="stSidebar"] .block-container, section[data-testid="stSidebar"] > div { padding-top: .6rem; }
.sb-brand { display:flex; gap:10px; align-items:center; padding: 4px 0 14px; border-bottom:1px solid var(--line); margin-bottom: 6px; }
.sb-brand b { display:block; font-size: 1.02rem; color: var(--text); }
.sb-brand small { color: var(--muted); font-size: .78rem; }
.logo { width:36px; height:36px; border-radius:10px; display:grid; place-items:center; font-size:18px;
        background: linear-gradient(135deg, #0f9d74, #0b1f3a); color:#fff; box-shadow: 0 4px 12px rgba(15,157,116,.3); }
.sb-h { font-size:.7rem; text-transform:uppercase; letter-spacing:.09em; color: var(--muted); font-weight:700; margin: 18px 0 2px; }
.sb-foot { color: var(--muted); font-size:.75rem; margin-top: 22px; padding-top: 12px; border-top:1px solid var(--line); }

/* ---------- header ---------- */
.topbar { display:flex; justify-content:space-between; align-items:center; gap:16px; flex-wrap:wrap; margin-bottom: 12px; }
.topbar h1 { font-size: 1.55rem; font-weight: 800; margin: 0; line-height:1.2; }
.topbar .sub { color: var(--muted); font-size: .92rem; margin-top: 2px; }
.chips { display:flex; gap:8px; flex-wrap:wrap; }
.chip { display:inline-flex; align-items:center; gap:6px; border-radius: 999px; padding: 4px 11px; font-size:.78rem; font-weight:600;
        background:#fff; border:1px solid var(--line); color: var(--text); margin-right: 6px; }
.chip i { width:7px; height:7px; border-radius:50%; display:inline-block; }
.chip.solid { color:#fff; border-color: transparent; }

/* ---------- banners ---------- */
.banner { display:flex; gap:10px; align-items:flex-start; border-radius: 12px; padding: 10px 14px; font-size: .86rem; line-height:1.5;
          margin-bottom: 12px; border:1px solid; }
.banner.warn { background:#fffaf0; border-color:#fde3b4; color:#7a4a00; }
.banner.info { background:#eef8f4; border-color:#c4eadb; color:#0b5a44; }
.banner .ic { font-size: 1rem; line-height:1.3; }

/* ---------- tabs ---------- */
div[role="tablist"] { gap: 4px !important; background: #e9edf2; padding: 4px; border-radius: 12px; width: fit-content; border: 0 !important; margin-bottom: 18px; }
[data-testid="stTab"] { height: 38px; padding: 0 18px !important; border-radius: 9px; display:flex; align-items:center; cursor:pointer; transition: background .15s; }
[data-testid="stTab"]:hover { background: rgba(255,255,255,.55); }
[data-testid="stTab"] p { font-weight: 600 !important; color: var(--muted) !important; font-size: .9rem !important; margin: 0 !important; }
[data-testid="stTab"][aria-selected="true"] { background: #fff !important; box-shadow: 0 1px 3px rgba(15,23,42,.14); }
[data-testid="stTab"][aria-selected="true"] p { color: var(--text) !important; }
.react-aria-SelectionIndicator { display:none !important; }
/* ---------- hero ---------- */
.hero { position:relative; overflow:hidden; border-radius: 18px; padding: 28px 32px; color:#fff; margin-bottom: 16px;
        background: radial-gradient(1200px 400px at 85% -20%, rgba(15,157,116,.55), transparent 60%),
                    linear-gradient(135deg, #0b1f3a 0%, #102a4c 60%, #0d3b4f 100%);
        display:grid; grid-template-columns: 1.6fr 1fr; gap: 28px; box-shadow: 0 10px 30px rgba(11,31,58,.18); }
.hero .eyebrow { font-size:.72rem; letter-spacing:.14em; text-transform:uppercase; color:#7fe0bf; font-weight:700; }
.hero .big { font-size: 3rem; font-weight: 800; line-height: 1.05; letter-spacing:-.03em; margin: 8px 0 10px; }
.hero .big span { color:#ffb648; }
.hero p { margin:0; color:#cbd5e1; font-size: 1.02rem; line-height:1.55; max-width: 640px; }
.hero p b { color:#fff; }
.hero .stats { display:grid; grid-template-columns: 1fr 1fr; gap: 12px; align-content:center; }
.hero .stat { background: rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.12); border-radius: 14px; padding: 14px 16px; }
.hero .stat small { color:#94a3b8; font-size:.74rem; display:block; }
.hero .stat b { font-size: 1.7rem; font-weight:800; display:block; margin-top: 2px; }
.hero .stat.accent b { color:#5ee0b4; }
@media (max-width: 1000px) { .hero { grid-template-columns: 1fr; } .hero .big { font-size: 2.3rem; } }

/* ---------- cards & KPIs ---------- */
.kpis { display:grid; gap: 12px; margin-bottom: 18px; }
.kpi { background: var(--card); border:1px solid var(--line); border-radius: 14px; padding: 14px 16px; position:relative; overflow:hidden; }
.kpi .bar { position:absolute; left:0; top:0; bottom:0; width:4px; }
.kpi small { color: var(--muted); font-size:.78rem; font-weight:500; display:block; }
.kpi b { font-size: 1.65rem; font-weight: 800; color: var(--text); display:block; margin: 4px 0 2px; letter-spacing:-.02em; }
.kpi span { color: var(--muted); font-size: .76rem; }
.card { background: var(--card); border:1px solid var(--line); border-radius: 14px; padding: 14px 16px; margin-bottom: 12px; }
.card-h { font-size:.72rem; text-transform:uppercase; letter-spacing:.08em; color: var(--muted); font-weight:700; margin-bottom: 8px; }
.muted { color: var(--muted); font-size: .86rem; line-height: 1.55; margin: 0; }
.small { font-size: .78rem; }
.sec { margin: 8px 0 10px; }
.sec h3 { font-size: 1.08rem; font-weight: 700; margin: 0; padding: 0 !important; }
.sec { line-height: 1.3; }
.sec div { color: var(--muted); font-size: .84rem; margin-top: 1px; }

/* ---------- compare table ---------- */
.cmp { width:100% !important; table-layout: fixed; display: table !important; border-collapse: separate; border-spacing: 0; background:#fff; border:1px solid var(--line); border-radius: 14px; overflow:hidden; font-size:.9rem; }
.cmp th { border-left:0 !important; border-right:0 !important; border-top:0 !important; white-space: nowrap; text-align:left; font-size:.74rem; text-transform:uppercase; letter-spacing:.07em; color: var(--muted); padding: 12px 14px; background:#fafbfc; border-bottom:1px solid var(--line); }
.cmp th.ours { color: #0b6e52; background:#ecf8f3; }
.cmp td:first-child { width: 48%; color:#334155; }
.cmp td { border-left:0 !important; border-right:0 !important; padding: 11px 14px; border-bottom:1px solid #f0f2f5; color: var(--text); }
.cmp tr:last-child td { border-bottom: 0; }
.cmp td.v { font-variant-numeric: tabular-nums; text-align:right; white-space:nowrap; }
.cmp td.ours { background:#f6fcf9; font-weight: 700; }
.cmp td.bad { color:#c9353a; font-weight:700; }
.cmp .tag { font-size:.68rem; background:#0f9d74; color:#fff; padding: 2px 7px; border-radius:99px; margin-left:6px; vertical-align:middle; }

/* ---------- groups / legend ---------- */
.groups { display:grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.grp { background:#fff; border:1px solid var(--line); border-radius: 14px; padding: 12px 14px; }
.grp b { font-size:1.5rem; font-weight:800; display:block; }
.grp small { color: var(--muted); font-size:.76rem; }
.grp .t { display:flex; align-items:center; gap:7px; font-weight:600; font-size:.86rem; }
.legend { display:flex; flex-wrap:wrap; gap: 6px 16px; margin: 0 0 14px; font-size:.8rem; color: var(--muted); }
.legend b { color: var(--text); font-weight:600; }
.dot { width:10px; height:10px; border-radius:50%; display:inline-block; flex: none; }
.leg-row { display:flex; align-items:center; gap:9px; padding: 6px 0; font-size:.88rem; border-bottom:1px dashed #eef0f3; }
.leg-row:last-child { border-bottom: 0; }
.leg-row span:nth-child(2) { flex:1; }
.top-row { display:flex; justify-content:space-between; gap:8px; padding: 7px 0; border-bottom:1px dashed #eef0f3; font-size:.86rem; }
.top-row:last-child { border-bottom:0; }
.top-row small { display:block; color: var(--muted); font-size:.72rem; font-weight:400; }
.top-row b { text-align:right; }

/* ---------- steps ---------- */
.steps { display:grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin-bottom: 20px; }
.step { background:#fff; border:1px solid var(--line); border-radius: 14px; padding: 14px; }
.step .n { width:26px; height:26px; border-radius: 8px; background:#ecf8f3; color:#0b6e52; font-weight:800; display:grid; place-items:center; font-size:.82rem; }
.step b { display:block; margin: 10px 0 4px; font-size:.92rem; }
.step p { margin:0; color: var(--muted); font-size:.8rem; line-height:1.5; }
@media (max-width: 1100px) { .steps { grid-template-columns: 1fr 1fr; } }

/* ---------- site summary ---------- */
.site-name { font-size: 1.3rem; font-weight: 800; margin: 2px 0 8px; letter-spacing:-.02em; }
.mini-grid { display:grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 14px; }
.mini-grid div { background:#f8fafc; border-radius: 10px; padding: 10px 12px; }
.mini-grid small { display:block; color: var(--muted); font-size:.72rem; }
.mini-grid b { display:block; font-size: 1.2rem; font-weight: 800; margin: 2px 0; }

/* ---------- widgets ---------- */
.stButton button, .stDownloadButton button { border-radius: 10px; font-weight: 600; }
[data-testid="stDataFrame"] { border:1px solid var(--line); border-radius: 12px; overflow:hidden; background:#fff; }
[data-testid="stExpander"] { background:#fff; border-radius: 12px; }
iframe { border-radius: 14px; border: 1px solid var(--line) !important; background:#fff; }
[data-testid="stCaptionContainer"] { color: var(--muted); }
</style>
"""


def chip(text, colour=None):
    if colour:
        return f"<span class='chip solid' style='background:{colour}'>{text}</span>"
    return f"<span class='chip'>{text}</span>"


def header(budget, sc, proxy):
    status = ("<span class='chip'><i style='background:#e8a317'></i>District EVs estimated</span>" if proxy
              else "<span class='chip'><i style='background:#0f9d74'></i>VAHAN district data</span>")
    return (f"<div class='topbar'><div><h1>Market vs Mandate</h1>"
            f"<div class='sub'>Where public EV charging money should — and shouldn't — go · Uttar Pradesh</div></div>"
            f"<div class='chips'><span class='chip'><i style='background:#0b1f3a'></i>Budget ₹{budget} cr</span>"
            f"<span class='chip'><i style='background:#3b6fd9'></i>{sc.title()} scenario</span>{status}</div></div>")


def banner(html, kind="warn"):
    icon = "ⓘ" if kind == "warn" else "✓"
    return f"<div class='banner {kind}'><span class='ic'>{icon}</span><div>{html}</div></div>"


def section(title, sub=""):
    return f"<div class='sec'><h3>{title}</h3><div>{sub}</div></div>"


def kpi_row(items):
    cards = "".join(
        f"<div class='kpi'>{f'<div class=bar style=background:{c}></div>' if c else ''}<small>{lbl}</small><b>{val}</b><span>{sub}</span></div>"
        for lbl, val, sub, c in items)
    return f"<div class='kpis' style='grid-template-columns: repeat({len(items)}, 1fr)'>{cards}</div>"


def hero(x100, budget, res, sc):
    return f"""<div class='hero'>
      <div>
        <div class='eyebrow'>The headline · ₹{budget} crore · {sc} scenario</div>
        <div class='big'><span>₹{x100}</span> of every ₹100</div>
        <p>that a conventional ratio-based plan spends would land where the private market <b>already serves or will build anyway</b>.
        Market vs Mandate puts the same money only where operators won't go.</p>
      </div>
      <div class='stats'>
        <div class='stat accent'><small>Sites funded</small><b>{res['ours_sites']}</b></div>
        <div class='stat accent'><small>Towns the ratio plan misses</small><b>{res['new_towns']}</b></div>
        <div class='stat'><small>Extra charging / day</small><b>{res['ours_extra_kwh']/1000:,.1f}k kWh</b></div>
        <div class='stat'><small>New EV owners served</small><b>{res['ours_new_access']/1000:,.0f}k</b></div>
      </div></div>"""


def compare_table(res):
    rows = [
        ("Sites funded", f"{res['naive_sites']}", f"{res['ours_sites']}", False),
        ("Public money spent", f"₹{res['naive_spent_cr']:.1f} cr", f"₹{res['ours_spent_cr']:.1f} cr", False),
        ("…spent where the market builds anyway", f"₹{res['naive_wasted_cr']:.1f} cr", "₹0.0 cr", True),
        ("Extra charging created (kWh/day)", f"{res['naive_extra_kwh']:,.0f}", f"{res['ours_extra_kwh']:,.0f}", False),
        ("EV owners gaining first nearby access", f"{res['naive_new_access']:,.0f}", f"{res['ours_new_access']:,.0f}", False),
        ("Share of money in Aspirational Districts", f"{100*res['naive_aspirational_share']:.0f}%",
         f"{100*res['ours_aspirational_share']:.0f}%", False),
    ]
    body = "".join(f"<tr><td>{k}</td><td class='v{' bad' if bad else ''}'>{a}</td><td class='v ours'>{b}</td></tr>"
                   for k, a, b, bad in rows)
    return (f"<table class='cmp'><colgroup><col style='width:54%'><col style='width:22%'><col style='width:24%'></colgroup><thead><tr><th></th><th style='text-align:right'>Ratio plan</th>"
            f"<th class='ours' style='text-align:right'><span class='dot' style='background:#0f9d74;width:8px;height:8px;margin-right:6px'></span>Our plan</th></tr></thead>"
            f"<tbody>{body}</tbody></table>")


def group_cards(now, dep, wait):
    def g(name, n, sub):
        return (f"<div class='grp'><div class='t'><span class='dot' style='background:{COL[name]}'></span>{name}</div>"
                f"<b>{n}</b><small>{sub}</small></div>")
    return ("<div class='groups'>" + g("Build now", now, "recommended in all 3 scenarios")
            + g("Depends on assumptions", dep, "2 of 3 scenarios") + g("Wait and watch", wait, "1 of 3 scenarios") + "</div>")


def legend(items):
    return "<div class='legend'>" + "".join(
        f"<span><span class='dot' style='background:{COL[k]}'></span> <b>{k}</b> {d}</span>" for k, d in items) + "</div>"


def steps_html(items):
    return "<div class='steps'>" + "".join(
        f"<div class='step'><div class='n'>{i}</div><b>{t}</b><p>{d}</p></div>" for i, (t, d) in enumerate(items, 1)) + "</div>"

# Markdown ends an HTML block at a blank line, so strip them (otherwise the CSS renders as text).
CSS = "\n".join(line for line in CSS.splitlines() if line.strip())
