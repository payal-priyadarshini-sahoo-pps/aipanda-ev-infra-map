"""Design system for the EV Infra Map app: colours, CSS and HTML components.

Principles: neutral canvas, white tiles, black as the action colour, one lime accent used sparingly,
two data colours (blue = Market, orange = Mandate). No gradients, no emoji, no decorative controls.
"""

INK = "#141414"
LIME = "#d7f25c"
COL = {"Market": "#3f5fbf", "Mandate": "#f26b1d", "Covered": "#c3c7cd",
       "Build now": "#141414", "Depends on assumptions": "#f26b1d", "Wait and watch": "#c3c7cd", "": "#d5d8dd",
       "ours": INK, "naive": "#e03131", "naive_bar": "#c9ccd1",
       "high": "#2b8a3e", "medium": "#f08c00", "low": "#e03131"}

FONT = "Manrope, 'Segoe UI', system-ui, sans-serif"
PLOTLY_LAYOUT = dict(font=dict(family=FONT, color="#3d4148", size=12),
                     paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")

_CSS = """
<style>
:root { --ink:#141414; --text:#1b1d21; --muted:#6b7079; --faint:#9a9ea6; --line:#e7e8eb; --canvas:#eceef0; --tile:#ffffff; --lime:#d7f25c; }
.stApp { background: var(--canvas); }
.block-container { padding-top: 1.4rem; padding-bottom: 4rem; max-width: 1440px; }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stAppDeployButton"],
[data-testid="stDecoration"], footer, #MainMenu { display:none !important; }
header[data-testid="stHeader"] { background: transparent; height: 0; }
h1, h2, h3, h4 { color: var(--text); }

/* ---- brand ---- */
.brand { display:flex; align-items:center; gap:10px; }
.brand svg { flex:none; }
.brand b { font-size: 1.02rem; font-weight: 700; letter-spacing: -0.01em; color: var(--ink); display:block; line-height:1.15; }
.brand span { font-size: .78rem; color: var(--muted); }

/* ---- top navigation (segmented control) ---- */
.st-key-nav { display:flex; justify-content:center; }
.st-key-nav [data-testid="stButtonGroup"] { background: #fff; border-radius: 999px; padding: 5px; display:inline-flex; gap: 2px; width:auto; }
.st-key-nav button { border: 0 !important; border-radius: 999px !important; background: transparent !important; padding: 7px 18px !important;
                     min-height: 0 !important; height: 38px; box-shadow:none !important; }
.st-key-nav button p { font-weight: 600 !important; font-size: .88rem !important; color: var(--muted) !important; }
.st-key-nav button:hover p { color: var(--ink) !important; }
.st-key-nav button[aria-checked="true"] { background: var(--ink) !important; }
.st-key-nav button[aria-checked="true"] p { color: #fff !important; }
/* all other segmented controls: soft pill group, black active */
[data-testid="stButtonGroup"] [role="radiogroup"] { background: #f0f1f3; border-radius: 999px; padding: 4px; gap: 2px; width: fit-content; }
[data-testid="stButtonGroup"] button { border: 0 !important; border-radius: 999px !important; background: transparent !important; box-shadow:none !important; min-height: 32px; padding: 4px 16px !important; }
[data-testid="stButtonGroup"] button p { font-weight: 600 !important; color: var(--muted) !important; font-size: .86rem !important; }
[data-testid="stButtonGroup"] button[aria-checked="true"] { background: var(--ink) !important; }
[data-testid="stButtonGroup"] button[aria-checked="true"] p { color: #fff !important; }
.st-key-nav [role="radiogroup"] { background: #fff; padding: 5px; }
/* ---- toolbar ---- */
.st-key-toolbar { background: #fff; border-radius: 20px; padding: 14px 20px 8px; margin: 6px 0 22px; }
.st-key-toolbar label p { font-size: .78rem !important; color: var(--muted) !important; font-weight: 600 !important; }
[data-testid="stPopover"] button, .stDownloadButton button, .stButton button {
    border-radius: 999px !important; font-weight: 600 !important; border: 1px solid var(--line) !important; background:#fff !important;
    color: var(--ink) !important; box-shadow: none !important; }
[data-testid="stPopover"] button:hover, .stDownloadButton button:hover { border-color: var(--ink) !important; }
.stDownloadButton button[kind="primary"], .stDownloadButton button[data-testid="stBaseButton-primary"] {
    background: var(--ink) !important; color:#fff !important; border-color: var(--ink) !important; }
.stDownloadButton button[kind="primary"] p, .stDownloadButton button[data-testid="stBaseButton-primary"] p { color:#fff !important; }

/* ---- page heading ---- */
.page { display:grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 40px; align-items:end; margin: 6px 0 18px; }
.page h1 { text-wrap: balance; font-size: 2.35rem; font-weight: 500; line-height: 1.12; letter-spacing: -0.035em; margin: 0; padding: 0; }
.page h1 em { font-style: normal; background: var(--lime); padding: 0 .18em; border-radius: 8px; }
.page .note { margin-top: 12px; color: var(--muted); font-size: .84rem; display:flex; gap:8px; align-items:baseline; }
.page .note i { width:7px; height:7px; border-radius:50%; background:#f08c00; display:inline-block; flex:none; transform: translateY(-1px); }
.headstats { display:flex; justify-content:flex-end; gap: 30px; }
.headstats b { display:block; font-size: 2rem; font-weight: 600; letter-spacing: -0.03em; color: var(--ink); line-height:1; }
.headstats span { display:block; color: var(--muted); font-size: .78rem; margin-top: 6px; max-width: 130px; line-height:1.35; }
@media (max-width: 1100px) { .page { grid-template-columns: 1fr; } .headstats { justify-content:flex-start; } }

/* ---- bento tiles ---- */
.bento { display:grid; grid-template-columns: repeat(12, minmax(0,1fr)); gap: 14px; }
.tile { background: var(--tile); border-radius: 22px; padding: 22px 24px; min-width: 0; }
.s4 { grid-column: span 4; } .s5 { grid-column: span 5; } .s6 { grid-column: span 6; } .s7 { grid-column: span 7; } .s8 { grid-column: span 8; } .s12 { grid-column: span 12; }
@media (max-width: 1100px) { .s4, .s5, .s6, .s7, .s8 { grid-column: span 12; } }
.tile h3 { font-size: 1rem; font-weight: 700; margin: 0; padding: 0; letter-spacing: -0.01em; }
.tile .sub { color: var(--muted); font-size: .8rem; margin-top: 3px; }
.tile .th { display:flex; justify-content:space-between; align-items:flex-start; gap: 12px; margin-bottom: 18px; }
.pill { display:inline-block; font-size: .74rem; font-weight: 600; padding: 4px 10px; border-radius: 999px; background: var(--canvas); color: var(--text); white-space:nowrap; }
.dark { background: var(--ink); color: #fff; display:flex; flex-direction:column; }
.dark .foot { margin-top: auto !important; padding-top: 14px; }
.dark h3, .dark b, .dark div { color: #fff; }
.dark .sub, .dark small, .dark .num small { color: #9a9ea6 !important; }
.limet { background: var(--lime); }
.limet .sub { color: #4d5a17; }
.num { font-size: 2.6rem; font-weight: 600; letter-spacing: -0.04em; line-height: 1; }
.num small { font-size: 1rem; font-weight: 500; letter-spacing: 0; color: var(--muted); margin-left: 6px; }

/* compare */
.cmp-top { display:grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 18px; }
.cmp-top > div { border-radius: 16px; padding: 16px 18px; background: #f3f4f5; }
.cmp-top > div.us { background: var(--ink); }
.cmp-top small { display:block; font-size: .78rem; color: var(--muted); margin-bottom: 10px; }
.cmp-top .us small, .cmp-top .us .cap { color:#9a9ea6; }
.cmp-top .big { font-size: 2.1rem; font-weight: 600; letter-spacing: -0.035em; line-height:1; color: var(--ink); }
.cmp-top .us .big { color: var(--lime); }
.cmp-top .cap { font-size: .78rem; color: var(--muted); margin-top: 8px; }
.brow { display:grid; grid-template-columns: 190px 1fr; gap: 14px; align-items:center; padding: 10px 0; border-top: 1px solid #f0f1f3; }
.brow .lbl { font-size: .84rem; color: var(--text); font-weight: 500; line-height:1.3; }
.bars { display:grid; gap: 5px; }
.bar { display:flex; align-items:center; gap: 10px; font-size: .8rem; font-variant-numeric: tabular-nums; }
.bar i { display:block; height: 10px; border-radius: 99px; }
.bar span { color: var(--muted); white-space:nowrap; }
.bar span b { color: var(--ink); font-weight: 700; }
.keys { display:flex; gap: 18px; font-size: .76rem; color: var(--muted); margin-top: 12px; }
.keys i { display:inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }

/* class split */
.split { display:flex; gap: 4px; height: 44px; margin: 18px 0 18px; }
.split div { border-radius: 10px; }
.lrow { display:grid; grid-template-columns: 12px 1fr auto; gap: 12px; align-items:baseline; padding: 10px 0; border-top: 1px solid #2c2c2c; font-size: .88rem; }
.lrow i { width: 10px; height: 10px; border-radius: 3px; display:inline-block; }
.lrow small { display:block; font-size: .76rem; margin-top: 3px; line-height:1.4; }
.lrow b { font-size: 1.15rem; font-weight: 600; font-variant-numeric: tabular-nums; }

/* certainty */
.crow { display:grid; grid-template-columns: 1fr auto; gap: 6px 12px; padding: 11px 0; border-top: 1px solid #f0f1f3; align-items:end; }
.crow:first-of-type { border-top: 0; padding-top: 0; }
.crow .n { font-size: .88rem; font-weight: 600; }
.crow .n small { display:block; color: var(--muted); font-weight: 500; font-size: .76rem; margin-top: 2px; }
.crow b { font-size: 1.5rem; font-weight: 600; letter-spacing: -0.03em; line-height: 1; }
.crow .track { grid-column: 1 / -1; height: 6px; background: #f0f1f3; border-radius: 99px; overflow:hidden; }
.crow .track i { display:block; height: 100%; border-radius: 99px; }

/* cells (reality check) */
.cells { display:grid; grid-template-columns: repeat(20, 1fr); gap: 4px; margin: 16px 0 12px; }
.cells i { height: 24px; border-radius: 5px; background: #eceef0; }
.cells i.on { background: var(--ink); }
.facts div { display:flex; justify-content:space-between; gap: 12px; padding: 8px 0; border-top: 1px solid #f0f1f3; font-size: .82rem; }
.facts span { color: var(--muted); }
.facts b { font-variant-numeric: tabular-nums; white-space:nowrap; }

/* list rows */
.srow { display:flex; justify-content:space-between; gap: 12px; padding: 10px 0; border-top: 1px solid rgba(20,20,20,.12); font-size: .9rem; font-weight: 600; }
.srow:first-of-type { border-top: 0; padding-top: 0; }
.srow small { display:block; font-size: .74rem; color: #4d5a17; font-weight: 500; margin-top: 1px; }
.srow b { white-space:nowrap; font-variant-numeric: tabular-nums; }
.srow b small { display:inline; margin-left: 3px; }

/* KPI strip */
.strip { display:grid; gap: 14px; margin-bottom: 14px; }
.strip > div { background:#fff; border-radius: 20px; padding: 18px 20px; }
.strip small { display:block; color: var(--muted); font-size: .78rem; }
.strip b { display:block; font-size: 1.9rem; font-weight: 600; letter-spacing: -0.035em; margin: 10px 0 6px; color: var(--ink); line-height:1; }
.strip span { color: var(--muted); font-size: .76rem; }
.strip > div.inv { background: var(--ink); } .strip > div.inv b { color: var(--lime); } .strip > div.inv small, .strip > div.inv span { color:#9a9ea6; }

/* method steps */
.steps { display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); }
.steps > div { padding: 0 18px; border-left: 1px solid var(--line); }
.steps > div:first-child { padding-left: 0; border-left: 0; }
.steps .k { font-size: .76rem; color: var(--faint); font-weight: 600; font-variant-numeric: tabular-nums; }
.steps b { display:block; margin: 8px 0 6px; font-size: .95rem; }
.steps p { margin:0; color: var(--muted); font-size: .82rem; line-height: 1.55; }
@media (max-width: 1100px) { .steps { grid-template-columns: 1fr 1fr; gap: 18px; } .steps > div { border-left: 0; padding: 0; } }

/* side panel (map) */
.side { background:#fff; border-radius: 20px; padding: 18px 20px; margin-bottom: 14px; }
.side h4 { font-size: .92rem; font-weight: 700; margin: 0 0 8px; padding: 0; }
.side p { color: var(--muted); font-size: .84rem; line-height: 1.55; margin: 0; }
.legrow { display:grid; grid-template-columns: 12px 1fr auto; gap: 10px; align-items:center; padding: 8px 0; border-top: 1px solid #f0f1f3; font-size: .86rem; }
.legrow:first-of-type { border-top: 0; }
.legrow i { width: 10px; height: 10px; border-radius: 50%; display:inline-block; }
.legrow b { font-variant-numeric: tabular-nums; }
.side .srow { border-top-color: #f0f1f3; font-weight: 500; font-size: .86rem; }
.side .srow small { color: var(--muted); }

/* site card */
.site h2 { font-size: 1.6rem; font-weight: 600; letter-spacing: -0.03em; margin: 6px 0 12px; padding: 0; }
.site .meta { color: var(--muted); font-size: .8rem; }
.tag { display:inline-block; font-size: .74rem; font-weight: 700; padding: 4px 11px; border-radius: 999px; color:#fff; margin-right: 6px; }
.grid2 { display:grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 16px; }
.grid2 div { background: #f3f4f5; border-radius: 14px; padding: 12px 14px; }
.grid2 small { display:block; color: var(--muted); font-size: .74rem; }
.grid2 b { display:block; font-size: 1.25rem; font-weight: 600; letter-spacing: -0.02em; margin-top: 4px; }

/* widgets */
.st-key-mapwrap { background:#fff; border-radius: 22px; padding: 8px; overflow:hidden; }
.st-key-mapwrap iframe { border-radius: 16px; }
.st-key-sens { background:#fff; border-radius: 20px; padding: 12px 8px 4px; }
[data-testid="stDataFrame"] { background:#fff; border-radius: 16px; overflow:hidden; }
[data-testid="stExpander"] details { background:#fff; border-radius: 18px !important; border: 0 !important; }
[data-testid="stExpander"] summary p { font-weight: 600; }
iframe { border-radius: 20px; background:#fff; }
[data-testid="stCaptionContainer"] p { color: var(--faint) !important; font-size: .76rem !important; }
.sec { display:flex; justify-content:space-between; align-items:baseline; gap: 16px; margin: 26px 0 12px; }
.sec .h { font-size: 1.12rem !important; font-weight: 700 !important; margin: 0; padding: 0 !important; letter-spacing: -0.01em; line-height: 1.3; }
.sec span { color: var(--muted); font-size: .8rem; }
</style>
"""

# Markdown ends an HTML block at a blank line, so strip blank lines (otherwise the CSS renders as text).
CSS = "\n".join(line for line in _CSS.splitlines() if line.strip())

LOGO = ("<svg width='34' height='34' viewBox='0 0 34 34' xmlns='http://www.w3.org/2000/svg'>"
        "<rect width='34' height='34' rx='11' fill='#141414'/>"
        "<path d='M18.6 7.5 10.5 19h6l-1.3 7.5L23.5 15h-6.1l1.2-7.5Z' fill='#d7f25c'/></svg>")


def brand():
    return f"<div class='brand'>{LOGO}<div><b>EV Infra Map</b><span>Uttar Pradesh pilot</span></div></div>"


def page_head(title_html, stats, note=""):
    st_html = "".join(f"<div><b>{v}</b><span>{k}</span></div>" for k, v in stats)
    note_html = f"<div class='note'><i></i><span>{note}</span></div>" if note else ""
    return f"<div class='page'><div><h1>{title_html}</h1>{note_html}</div><div class='headstats'>{st_html}</div></div>"


def section(title, right=""):
    return f"<div class='sec'><div class='h'>{title}</div><span>{right}</span></div>"


def strip(items, invert_first=False):
    cells = "".join(
        f"<div class='{'inv' if invert_first and i == 0 else ''}'><small>{k}</small><b>{v}</b><span>{s}</span></div>"
        for i, (k, v, s) in enumerate(items))
    return f"<div class='strip' style='grid-template-columns: repeat({len(items)}, minmax(0,1fr))'>{cells}</div>"


def compare_tile(res, budget, sc):
    rows = [("Sites funded", res["ours_sites"], res["naive_sites"], ""),
            ("Extra charging, kWh per day", res["ours_extra_kwh"], res["naive_extra_kwh"], ""),
            ("EV owners gaining a first nearby charger", res["ours_new_access"], res["naive_new_access"], ""),
            ("Money in Aspirational Districts", 100 * res["ours_aspirational_share"], 100 * res["naive_aspirational_share"], "%")]
    body = ""
    for lbl, a, b, unit in rows:
        mx = max(a, b, 1e-9)
        body += (f"<div class='brow'><div class='lbl'>{lbl}</div><div class='bars'>"
                 f"<div class='bar'><i style='width:{max(a / mx * 78, 1):.1f}%;background:{COL['ours']}'></i><span><b>{a:,.0f}{unit}</b></span></div>"
                 f"<div class='bar'><i style='width:{max(b / mx * 78, 1):.1f}%;background:{COL['naive_bar']}'></i><span>{b:,.0f}{unit}</span></div>"
                 f"</div></div>")
    return f"""<div class='tile s7'>
<div class='th'><div><h3>Same ₹{budget} crore, two ways to spend it</h3><div class='sub'>Ratio plan: biggest towns in the districts with the most EVs per charger</div></div><span class='pill'>{sc.title()} scenario</span></div>
<div class='cmp-top'>
<div><small>Ratio plan: spent where the market builds anyway</small><div class='big'>₹{res['naive_wasted_cr']:.1f} cr</div><div class='cap'>of ₹{res['naive_spent_cr']:.1f} cr spent</div></div>
<div class='us'><small>Market vs Mandate: spent where the market builds anyway</small><div class='big'>₹0.0 cr</div><div class='cap'>of ₹{res['ours_spent_cr']:.1f} cr spent, all on Mandate sites</div></div>
</div>
{body}
<div class='keys'><span><i style='background:{COL['ours']}'></i>Market vs Mandate</span><span><i style='background:{COL['naive_bar']}'></i>Ratio plan</span></div>
</div>"""


def split_tile(n_market, n_mandate, n_covered, total_vgf_cr):
    total = n_market + n_mandate + n_covered
    segs = "".join(f"<div style='flex:{n};background:{COL[k]}'></div>" for k, n in
                   (("Market", n_market), ("Mandate", n_mandate), ("Covered", n_covered)))
    rows = [("Market", n_market, "An operator profits. Enable with permits, land and grid, no subsidy."),
            ("Mandate", n_mandate, "Needed, but loses money over 10 years. Fund through a reverse auction."),
            ("Covered", n_covered, "Already served by chargers nearby.")]
    lr = "".join(f"<div class='lrow'><i style='background:{COL[k]}'></i><div>{k}<small>{d}</small></div><b>{n}</b></div>"
                 for k, n, d in rows)
    return f"""<div class='tile s5 dark'>
<div class='th'><div><h3>Who should build where</h3><div class='sub'>Each site tested on 10-year operator profit</div></div></div>
<div class='num'>{total}<small>sites assessed</small></div>
<div class='split'>{segs}</div>
{lr}
<div class='sub foot'>Funding every Mandate site would cost ₹{total_vgf_cr:,.1f} crore in total.</div>
</div>"""


def certainty_tile(now, dep, wait):
    mx = max(now, dep, wait, 1)
    rows = [("Build now", now, "Recommended in all 3 demand scenarios"),
            ("Depends on assumptions", dep, "Recommended in 2 of 3"),
            ("Wait and watch", wait, "Recommended in 1 of 3")]
    body = "".join(f"<div class='crow'><div class='n'>{k}<small>{d}</small></div><b>{n}</b>"
                   f"<div class='track'><i style='width:{n / mx * 100:.0f}%;background:{COL[k]}'></i></div></div>"
                   for k, n, d in rows)
    return f"""<div class='tile s4'>
<div class='th'><div><h3>How certain is each site</h3><div class='sub'>Tested under low, base and high EV growth</div></div></div>
{body}</div>"""


def reality_tile(lb):
    pct = 100 * lb["fame2_up_operational"] / lb["fame2_up_approved"]
    on = round(pct / 5)
    cells = "".join(f"<i class='{'on' if i < on else ''}'></i>" for i in range(20))
    return f"""<div class='tile s4'>
<div class='th'><div><h3>What happened last time</h3><div class='sub'>FAME-II public chargers approved for UP</div></div></div>
<div class='num'>{pct:.0f}%<small>actually working</small></div>
<div class='cells'>{cells}</div>
<div class='facts'>
<div><span>Approved / working</span><b>{lb['fame2_up_approved']} / {lb['fame2_up_operational']}</b></div>
<div><span>Today's chargers in Market or Covered areas</span><b>{100 * lb['share_in_market_or_covered']:.0f}%</b></div>
<div><span>Mandate sites with no working charger</span><b>{lb['mandate_sites_without_working_charger']} of {lb['mandate_sites']}</b></div>
</div></div>"""


def first_sites_tile(rows, budget):
    body = "".join(f"<div class='srow'><div>{n}<small>{d}</small></div><b>₹{s:,.1f}<small>lakh</small></b></div>"
                   for n, d, s in rows)
    return f"""<div class='tile s4 limet'>
<div class='th'><div><h3>Cheapest sites to unlock first</h3><div class='sub'>From the ₹{budget} crore plan, by support needed</div></div></div>
{body}
<div class='sub' style='margin-top:10px'>Full list, auction ceilings and CSV in Budget planner.</div>
</div>"""


def steps_html(items):
    return "<div class='tile' style='margin-bottom:14px'><div class='steps'>" + "".join(
        f"<div><div class='k'>0{i}</div><b>{t}</b><p>{d}</p></div>" for i, (t, d) in enumerate(items, 1)) + "</div></div>"


def side(title, inner):
    return f"<div class='side'><h4>{title}</h4>{inner}</div>"


def legend_rows(items):
    return "".join(f"<div class='legrow'><i style='background:{c}'></i><span>{n}</span><b>{v}</b></div>" for n, c, v in items)
