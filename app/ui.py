"""Design system for the EV Infra Map app: colours, CSS and HTML components.

Principles: neutral canvas, white tiles, black as the action colour, one lime accent used sparingly,
two data colours (blue = Market, orange = Mandate). No gradients, no emoji, no decorative controls.
"""

INK = "#141414"
LIME = "#d7f25c"
COL = {"Market": "#3f5fbf", "Mandate": "#f26b1d", "Covered": "#c3c7cd",
       "Build now": "#141414", "Depends on assumptions": "#f26b1d", "Wait and watch": "#c3c7cd", "": "#d5d8dd",
       "ours": INK, "naive": "#e03131", "naive_bar": "#c9ccd1",
       "high": "#2b8a3e", "medium": "#f08c00", "low": "#e03131",
       "Low demand": "#e3e5e8", "Fund": INK, "Invite": "#3f5fbf", "Not now": "#f26b1d", "Redesign": "#a61e4d", "Excluded": "#868e96",
       "Stable": "#2b8a3e", "Mostly stable": "#f08c00", "Uncertain": "#e03131", "High": "#e03131", "Medium": "#f08c00"}

FONT = "Manrope, 'Segoe UI', system-ui, sans-serif"
PLOTLY_LAYOUT = dict(font=dict(family=FONT, color="#3d4148", size=12),
                     paper_bgcolor="#ffffff", plot_bgcolor="#ffffff")

_CSS = """
<style>
:root { --ink:#141414; --text:#1b1d21; --muted:#6b7079; --faint:#7a7f87; --line:#e7e8eb; --canvas:#eceef0; --tile:#ffffff; --lime:#d7f25c; }
.stApp { background: var(--canvas); }
.block-container { padding-top: 0 !important; padding-bottom: 0 !important; max-width: 1440px; }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stAppDeployButton"],
[data-testid="stDecoration"], footer:not(.appfoot), #MainMenu { display:none !important; }
.stElementContainer:has(style):not(:has(.splash)), .stElementContainer:has(.sk-anchor), .st-key-boot .stElementContainer:has(iframe) { display:none !important; }
div:has(> .st-key-boot), .st-key-boot { position: fixed !important; top: 0; left: 0; width: 0 !important; height: 0 !important; z-index: 10000; gap: 0 !important; }
header[data-testid="stHeader"], [data-testid="stToolbar"] { display: none !important; }  /* Cloud header bar overlapped the page navigation and swallowed clicks */
h1, h2, h3, h4 { color: var(--text); }

/* ---- brand ---- */
.brand { display:flex; align-items:center; gap:10px; white-space: nowrap; }
.brand svg { flex:none; }
.brand b { font-size: 1.02rem; font-weight: 700; letter-spacing: -0.01em; color: var(--ink); display:block; line-height:1.15; }
.brand span { font-size: .78rem; color: var(--muted); }

/* ---- top navigation (segmented control) ---- */
.st-key-topbar [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: 24px !important; }
.st-key-topbar [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child { flex: 0 0 auto !important; width: auto !important; min-width: 0 !important; }
.st-key-topbar [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child { flex: 1 1 0 !important; width: auto !important; min-width: 0 !important; }
.st-key-nav { display:flex; justify-content:flex-end; padding-right: 20px; min-width: 0; }
.st-key-nav [data-testid="stButtonGroup"] { background: transparent; border-radius: 999px; padding: 0; display:flex; gap: 0; width: fit-content !important;
    max-width:100%; min-width:0; margin-left: auto; }
.st-key-nav [role="radiogroup"] { flex-wrap: nowrap !important; overflow-x: auto; scrollbar-width: none; max-width: 100%; }
.st-key-nav [role="radiogroup"]::-webkit-scrollbar { display: none; }
.st-key-nav [data-testid="stButtonGroup"] button { border: 0 !important; border-radius: 999px !important; background: transparent !important; padding: 6px 10px !important;
                     min-height: 0 !important; height: 42px; box-shadow:none !important; flex: none !important; white-space: nowrap; }
.st-key-nav [data-testid="stButtonGroup"] button p { font-weight: 600 !important; font-size: .85rem !important; color: var(--muted) !important; white-space: nowrap; }
@media (max-width: 1500px) { .st-key-nav [data-testid="stButtonGroup"] button { padding: 6px 9px !important; } }
@media (max-width: 1340px) { .st-key-nav [data-testid="stButtonGroup"] button { padding: 6px 7px !important; } .st-key-nav [data-testid="stButtonGroup"] button p { font-size: .82rem !important; }
                             .st-key-nav { padding-right: 12px; } }
@media (max-width: 1100px) { .st-key-nav [data-testid="stButtonGroup"] button { padding: 6px 5px !important; }
                             .st-key-nav [data-testid="stButtonGroup"] button p { font-size: .78rem !important; } .brand span { display: none; } }
.st-key-nav [data-testid="stButtonGroup"] button:hover p { color: var(--ink) !important; }
.st-key-nav [data-testid="stButtonGroup"] button[aria-checked="true"] { background: var(--ink) !important; }
.st-key-nav [data-testid="stButtonGroup"] button[aria-checked="true"] p { color: #fff !important; }
/* all other segmented controls: soft pill group, black active */
[data-testid="stButtonGroup"] [role="radiogroup"] { background: #f0f1f3; border-radius: 999px; padding: 4px; gap: 2px; width: fit-content; }
[data-testid="stButtonGroup"] button { border: 0 !important; border-radius: 999px !important; background: transparent !important; box-shadow:none !important; min-height: 32px; padding: 4px 16px !important; }
[data-testid="stButtonGroup"] button p { font-weight: 600 !important; color: var(--muted) !important; font-size: .86rem !important; }
[data-testid="stButtonGroup"] button[aria-checked="true"] { background: var(--ink) !important; }
[data-testid="stButtonGroup"] button[aria-checked="true"] p { color: #fff !important; }
.st-key-nav [role="radiogroup"] { background: var(--canvas); padding: 5px; }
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

/* ---- app header: full-bleed, attached to the top edge, sticky ---- */
[data-testid="stMain"] { overflow-x: hidden; }
.st-key-topbar { position: sticky; top: 0; z-index: 990; background: #fff; border-bottom: 1px solid var(--line);
    width: 100vw !important; max-width: 100vw !important; margin-left: calc(50% - 50vw); box-sizing: border-box;
    padding: 20px calc(50vw - 50% + 0px) 20px; min-height: 84px; }
.st-key-topbar::after { content:""; position:absolute; left:0; bottom:-1px; height:2px; width:0; background: var(--ink); opacity:0; }
body:has([data-testid="stStatusWidget"]) .st-key-topbar::after { opacity:1; animation: loadbar 1.4s ease-in-out infinite; }
@keyframes loadbar { 0% { left:0; width:0; } 50% { left:20%; width:45%; } 100% { left:100%; width:0; } }
[data-stale="true"] { opacity: .55; transition: opacity .2s ease .25s; }
/* ---- skeletons ---- */
.skel { display:grid; grid-template-columns: repeat(12, minmax(0,1fr)); gap: 14px; }
.sk { background:#fff; border-radius: 22px; padding: 24px; }
.sk i { display:block; height: 12px; border-radius: 6px; margin-bottom: 12px;
        background: #eef0f2; background-image: linear-gradient(90deg, #eef0f2 0, #f7f8f9 40%, #eef0f2 80%); background-size: 600px 100%;
        animation: shimmer 1.3s linear infinite; }
.sk i.big { height: 40px; width: 40%; border-radius: 10px; margin: 18px 0 22px; }
.sk i.blk { height: 100%; min-height: 120px; border-radius: 14px; margin: 0; }
@keyframes shimmer { from { background-position: -600px 0; } to { background-position: 600px 0; } }
.sk-label { color: var(--muted); font-size: .8rem; margin: 0 0 10px; }
@media (prefers-reduced-motion: reduce) { .sk i, .st-key-topbar::after { animation: none !important; } }
/* ---- states ---- */
.state { background:#fff; border-radius: 22px; padding: 34px 32px; text-align:left; }
.state b { display:block; font-size: 1.15rem; margin-bottom: 6px; }
.state p { color: var(--muted); margin: 0; font-size: .9rem; line-height: 1.55; max-width: 620px; }
/* ---- focus (keyboard users) ---- */
button:focus-visible, [role="radio"]:focus-visible, [role="tab"]:focus-visible, a:focus-visible, input:focus-visible,
summary:focus-visible { outline: 2px solid var(--ink) !important; outline-offset: 2px !important; }
/* ---- scenario cards ---- */
.scn .num { margin: 6px 0 4px; }
.scn .cap { color: var(--muted); font-size: .8rem; margin-bottom: 14px; }
.scn.dark .cap, .scn.dark .facts span { color:#9a9ea6; }
.scn.dark .facts div { border-top-color: #2c2c2c; }
.scn .grp { font-size: .72rem; color: var(--faint); font-weight: 700; margin: 16px 0 2px; }
.scn.dark .grp { color: #7a7f87; }
.mtab th, .mtab td { border-left:0 !important; border-right:0 !important; border-bottom:0 !important; }
.mtab thead th { border-top:0 !important; }
.mtab { border:0 !important; width:100%; border-collapse: collapse; font-size: .88rem; font-variant-numeric: tabular-nums; }
.mtab th { text-align:right; font-weight:600; color: var(--muted); font-size:.78rem; padding: 0 12px 10px; }
.mtab th:first-child, .mtab td:first-child { text-align:left; padding-left:0; }
.mtab td { text-align:right; padding: 10px 12px; border-top: 1px solid #f0f1f3; }
.mtab td.cur, .mtab th.cur { background: #f5f6f7; }
.mtab td:first-child { color: var(--text); }
.st-key-chart1, .st-key-chart2, .st-key-chart3 { background:#fff; border-radius: 20px; padding: 14px 10px 4px; }
.chart-h { padding: 4px 12px 0; }
.chart-h b { display:block; font-size: .95rem; }
.chart-h span { color: var(--muted); font-size: .8rem; }

/* ---- data tables: fit the page, wrap text, drop low-priority columns on narrow screens ---- */
.dt-wrap { background:#fff; border-radius: 18px; overflow-y: auto; overflow-x: hidden; }
.dt { width:100% !important; border-collapse: separate !important; border-spacing: 0; font-size: .85rem; border: 0 !important; display: table !important; }
.dt th { position: sticky; top: 0; z-index: 1; background:#fff; text-align:left; font-weight: 600; color: var(--muted); font-size: .76rem;
         padding: 13px 14px !important; border: 0 !important; border-bottom: 1px solid var(--line) !important; white-space: nowrap; }
.dt td { padding: 11px 14px !important; border: 0 !important; border-bottom: 1px solid #f0f1f3 !important; vertical-align: top; line-height: 1.45;
         color: var(--text); overflow-wrap: anywhere; }
.dt tr:last-child td { border-bottom: 0 !important; }
.dt tbody tr:hover td { background: #fafafa; }
.dt .r { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; overflow-wrap: normal; }
.dt td b { font-weight: 600; }
.dt td small { display:block; color: var(--muted); font-size: .75rem; margin-top: 1px; }
.dt .wide { min-width: 220px; }
.cbar { display:flex; align-items:center; gap: 10px; justify-content: flex-end; }
.cbar i { display:block; height: 6px; border-radius: 99px; background: var(--ink); }
.cbar s { text-decoration:none; display:block; width: 70px; height: 6px; border-radius: 99px; background: #eef0f2; overflow:hidden; flex:none; }
.chip2 { display:inline-block; font-size: .74rem; font-weight: 600; padding: 2px 9px; border-radius: 99px; background: var(--canvas); white-space: nowrap; }
.dt-foot { color: var(--muted); font-size: .76rem; padding: 10px 2px 0; }
@media (max-width: 1280px) { .dt .p3 { display:none; } }
@media (max-width: 1020px) { .dt .p2 { display:none; } }
@media (max-width: 720px) {
  .dt thead { display:none; }
  .dt, .dt tbody, .dt tr, .dt td { display:block !important; width:100%; }
  .dt tr { padding: 12px 16px; border-bottom: 1px solid #f0f1f3; }
  .dt td { display:flex !important; justify-content: space-between; gap: 16px; padding: 3px 0 !important; border: 0 !important; text-align: right; }
  .dt td::before { content: attr(data-l); color: var(--muted); font-size: .78rem; text-align:left; flex: none; }
  .dt td:first-child { display:block !important; text-align:left; }
  .dt td:first-child::before { content: none; }
  .dt .p2, .dt .p3 { display:flex !important; }
}
/* ---- in-place loaders: sit behind content that draws in an iframe or canvas ---- */
.st-key-mapwrap { position: relative; min-height: 676px; }
.st-key-mapwrap .stElementContainer:has(.maploader) { position:absolute !important; inset: 8px; z-index: 0; width:auto !important; }
.st-key-mapwrap .stElementContainer:has(iframe) { position: relative; z-index: 1; }
.maploader { position:absolute; inset:0; border-radius: 16px; background: #f4f5f6; overflow:hidden; display:grid; place-items:center; }
.maploader .dots { position:absolute; inset:0;
   background-image: radial-gradient(circle, #c3c7cd 2.2px, transparent 2.8px); background-size: 22px 22px;
   -webkit-mask-image: linear-gradient(100deg, rgba(0,0,0,.25) 30%, #000 50%, rgba(0,0,0,.25) 70%); mask-image: linear-gradient(100deg, rgba(0,0,0,.25) 30%, #000 50%, rgba(0,0,0,.25) 70%);
   -webkit-mask-size: 300% 100%; mask-size: 300% 100%; animation: sweep 2.2s linear infinite; }
@keyframes sweep { from { -webkit-mask-position: 100% 0; mask-position: 100% 0; } to { -webkit-mask-position: 0 0; mask-position: 0 0; } }
.maploader .lbl { position: relative; background:#fff; border-radius: 999px; padding: 10px 18px 10px 14px; font-size: .86rem; font-weight: 600;
   display:flex; align-items:center; gap: 10px; box-shadow: 0 1px 2px rgba(20,20,20,.06); }
.maploader .lbl small { color: var(--muted); font-weight: 500; }
.ring { width: 16px; height: 16px; border-radius: 50%; border: 2px solid #e2e4e7; border-top-color: var(--ink); animation: spin .8s linear infinite; flex:none; }
@keyframes spin { to { transform: rotate(360deg); } }
.st-key-chart1, .st-key-chart2, .st-key-chart3, .st-key-sens, .st-key-sitewrap { position: relative; }
.st-key-chart1::before, .st-key-chart2::before, .st-key-chart3::before, .st-key-sens::before, .st-key-sitewrap::before {
   content:""; position:absolute; left: 24px; right: 24px; bottom: 28px; top: 70px; border-radius: 10px; z-index: 0;
   background: repeating-linear-gradient(0deg, #f0f1f3 0 1px, transparent 1px 48px); }
.st-key-sens::before { top: 24px; }
.st-key-sitewrap::before { top: 0; left: 0; right: 0; bottom: 0; border-radius: 20px; background: #fff; }
.st-key-chart1 .stElementContainer, .st-key-chart2 .stElementContainer, .st-key-chart3 .stElementContainer, .st-key-sens .stElementContainer,
.st-key-sitewrap .stElementContainer { position: relative; z-index: 1; }
@media (prefers-reduced-motion: reduce) { .maploader .dots, .ring { animation: none !important; } }

/* ---- data status: an info badge with a hover / focus card, not a dropdown ---- */
.infob { display:flex; justify-content:flex-end; }
.info { position: relative; display:inline-flex; align-items:center; gap: 8px; padding: 8px 12px 8px 12px; border-radius: 999px;
        background: var(--canvas); font-size: .8rem; font-weight: 600; color: var(--text); cursor: help; outline: none; }
.info .d { width: 8px; height: 8px; border-radius: 50%; background: #2b8a3e; flex:none; }
.info.est .d { background: #f08c00; }
.info .ic { width: 17px; height: 17px; border-radius: 50%; border: 1.5px solid #9a9ea6; color: #6b7079; font-size: 10px; font-weight: 800;
            display:grid; place-items:center; font-style: normal; line-height: 1; }
.info .tip { position:absolute; right: 0; top: calc(100% + 10px); width: 340px; background:#fff; border-radius: 16px; padding: 16px 18px;
             box-shadow: 0 18px 40px rgba(20,20,20,.14), 0 0 0 1px rgba(20,20,20,.05); opacity: 0; visibility: hidden;
             transform: translateY(-4px); transition: opacity .15s ease, transform .15s ease, visibility .15s; z-index: 1001;
             font-weight: 400; cursor: default; text-align: left; }
.info:hover .tip, .info:focus .tip, .info:focus-within .tip { opacity: 1; visibility: visible; transform: none; }
.info:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }
.info .tip b { display:block; font-size: .9rem; margin-bottom: 6px; }
.info .tip p { color: var(--muted); font-size: .82rem; line-height: 1.55; margin: 0 0 10px; }
.info .tip .facts div { font-size: .8rem; }
.st-key-topbar, .st-key-topbar [data-testid="stHorizontalBlock"], .st-key-topbar [data-testid="stColumn"],
.st-key-topbar .stElementContainer, .st-key-topbar .stMarkdown { overflow: visible !important; }
/* ---- popovers (Priorities, Override) ---- */
[data-testid="stPopoverBody"] { padding: 20px 22px 18px !important; border-radius: 18px !important; border: 0 !important; min-width: 380px;
    box-shadow: 0 18px 44px rgba(20,20,20,.16), 0 0 0 1px rgba(20,20,20,.05) !important; }
[data-testid="stPopoverBody"] [data-testid="stVerticalBlock"] { gap: .35rem; }
.pop-h { padding-bottom: 12px; margin-bottom: 6px; border-bottom: 1px solid var(--line); }
.pop-h b { display:block; font-size: 1rem; font-weight: 700; }
.pop-h span { display:block; color: var(--muted); font-size: .8rem; margin-top: 2px; line-height: 1.45; }
.pop-l { margin-top: 14px; padding-bottom: 4px; display:flex; justify-content:space-between; align-items:flex-end; gap: 12px; }
.pop-l .v { flex:none; font-weight: 700; font-size: .82rem; background: var(--canvas); border-radius: 999px; padding: 3px 10px; }
[data-testid="stPopoverBody"] [data-testid="stSliderThumbValue"], [data-testid="stPopoverBody"] [data-testid="stSliderTickBar"] { display:none !important; }
[data-testid="stPopoverBody"] .stMarkdown { margin-bottom: 0 !important; }
[data-testid="stPopoverBody"] [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
.pop-l b { display:block; font-size: .86rem; font-weight: 600; }
.pop-l span { display:block; color: var(--muted); font-size: .76rem; line-height: 1.4; margin-top: 1px; }
.pop-ends { display:flex; justify-content:space-between; color: var(--faint); font-size: .72rem; margin-top: -14px; }
[data-testid="stPopoverBody"] .stButton { margin-top: 12px; }
[data-testid="stPopoverBody"] [data-testid="stSlider"] { padding: 0 4px; }
[data-testid="stPopover"] button p { font-size: .88rem !important; }
/* ---- site finder ---- */
.st-key-finder { background:#fff; border-radius: 22px; padding: 18px 18px 10px; }
.find-h { font-weight: 700; font-size: 1rem; margin-bottom: 2px; }
.find-count { color: var(--muted); font-size: .78rem; margin: 4px 2px 0; }
.st-key-finder [data-testid="stTextInputRootElement"] { border-radius: 12px; background: #f3f4f5; border-color: transparent; }
.st-key-finder [data-testid="stSelectbox"] > div > div { border-radius: 12px; }
.st-key-sitelist { border-top: 1px solid var(--line); padding-top: 6px; }
.st-key-sitelist [data-testid="stRadio"], .st-key-sitelist [role="radiogroup"] { width: 100% !important; }
.st-key-sitelist [role="radiogroup"] { gap: 2px !important; }
.st-key-sitelist [role="radiogroup"] > div { align-self: stretch; box-sizing: border-box; }
.st-key-sitelist [role="radiogroup"] > div { width: 100%; padding: 9px 12px; border-radius: 12px; cursor: pointer; transition: background .12s; }
.st-key-sitelist [role="radiogroup"] > div:hover { background: #f3f4f5; }
/* the whole row is one click target: the name's label is stretched over the row, so a click on the grey line selects too */
.st-key-sitelist [role="radiogroup"] > div { position: relative; }
.st-key-sitelist [data-testid="stRadioOption"] { position: static !important; }
.st-key-sitelist [data-testid="stRadioOption"]::after { content: ""; position: absolute; inset: 0; border-radius: 12px; cursor: pointer; z-index: 1; }
.st-key-sitelist [data-testid="stRadioOption"] { width: 100%; margin: 0 !important; padding: 0 !important; cursor: pointer; }
.st-key-sitelist [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) { display: none !important; }
.st-key-sitelist [data-testid="stRadioOption"] p { font-weight: 600; font-size: .9rem; margin: 0; }
.st-key-sitelist [data-testid="stRadioCaption"] { padding-left: 0 !important; margin: 1px 0 0 !important; }
.st-key-sitelist [data-testid="stRadioCaption"] p { color: var(--muted) !important; font-size: .76rem !important; font-weight: 500 !important; margin: 0; }
.st-key-sitelist [role="radiogroup"] > div[data-selected="true"] { background: var(--ink); }
.st-key-sitelist [role="radiogroup"] > div[data-selected="true"] [data-testid="stRadioOption"] p { color: #fff !important; }
.st-key-sitelist [role="radiogroup"] > div[data-selected="true"] [data-testid="stRadioCaption"] p { color: #b9bcc2 !important; }
.st-key-sitelist [role="radiogroup"] > div:has(input:focus-visible) { outline: 2px solid var(--ink); outline-offset: 2px; }
.site-sum { display:flex; align-items:flex-end; gap: 10px; flex-wrap: wrap; }
.site-sum .meta { color: var(--muted); font-size: .8rem; }
.site-sum h2 { font-size: 1.7rem; font-weight: 600; letter-spacing: -0.03em; margin: 2px 14px 0 0; padding: 0; }
.site-sum .tag { margin-bottom: 6px; }

/* ---- "why ₹0" hover card ---- */
.cmp-top { position: relative; }
.why { position: relative; cursor: help; outline: none; }
.why .ic { display:inline-grid; place-items:center; width: 18px; height: 18px; border-radius: 50%; border: 1.5px solid #6b7079; color:#9a9ea6;
           font-size: 10px; font-weight: 800; font-style: normal; vertical-align: middle; margin-left: 4px; letter-spacing: 0; }
.why:focus-visible { outline: 2px solid var(--lime); outline-offset: 2px; }
.whytip { position:absolute; right: 0; top: calc(100% + 10px); width: min(420px, 90vw); background:#fff; color: var(--text); border-radius: 16px;
          padding: 16px 18px; box-shadow: 0 18px 40px rgba(20,20,20,.18), 0 0 0 1px rgba(20,20,20,.05); z-index: 50; text-align:left;
          opacity: 0; visibility: hidden; transform: translateY(-4px); transition: opacity .15s ease, transform .15s ease, visibility .15s; }
.why:hover .whytip, .why:focus .whytip { opacity: 1; visibility: visible; transform: none; }
.whytip b { color: var(--ink); }
.whytip > b { display:block; font-size: .92rem; margin-bottom: 8px; }
.whytip p { font-size: .82rem; line-height: 1.55; color: #3b3f46; margin: 0 0 8px; }
.whytip p.fine { color: var(--muted); font-size: .78rem; margin: 0; padding-top: 8px; border-top: 1px solid var(--line); }
/* ---- splash: shown once per visit, about 1.5 s ---- */
/* ---- site file: mini map card ---- */
.st-key-sitemap { background:#fff; border-radius: 22px; padding: 16px 16px 14px; margin-top: 4px; }
.loc-h { display:flex; justify-content:space-between; align-items:baseline; margin-bottom: 8px; }
.loc-h b { font-size: 1rem; font-weight: 700; }
.loc-h span { color: var(--muted); font-size: .76rem; }
.st-key-sitemap iframe { border-radius: 14px; }
.loc-f { display:flex; gap: 14px; flex-wrap: wrap; color: var(--muted); font-size: .74rem; margin-top: 8px; }
.loc-f i { display:inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }
.find-row { display:flex; justify-content:space-between; align-items:baseline; }
.find-l { font-size: .76rem; font-weight: 600; color: var(--muted); margin: 8px 2px -6px; }
/* ---- click feedback: set by the busy hook while a rerun is in flight ---- */
body.st-busy .st-key-topbar::after { opacity:1; animation: loadbar 1.1s ease-in-out infinite; }
.stElementContainer:has(.busy-pill) { position: fixed !important; left: 50%; bottom: 22px; width: auto !important; z-index: 1200; pointer-events: none; }
.busy-pill { transform: translate(-50%, 12px); opacity: 0; transition: opacity .15s ease, transform .15s ease; background: var(--ink); color:#fff;
             border-radius: 999px; padding: 9px 16px 9px 14px; display:flex; align-items:center; gap: 10px; font-size: .8rem; font-weight: 600;
             box-shadow: 0 10px 30px rgba(20,20,20,.25); white-space: nowrap; }
body.st-busy .busy-pill { opacity: 1; transform: translate(-50%, 0); transition-delay: .12s; }
.dots3 { display:inline-flex; gap: 4px; }
.dots3 i { width: 6px; height: 6px; border-radius: 50%; background: var(--lime); animation: dot3 .9s ease-in-out infinite; }
.dots3 i:nth-child(2) { animation-delay: .15s; } .dots3 i:nth-child(3) { animation-delay: .3s; }
@keyframes dot3 { 0%, 80%, 100% { opacity: .25; transform: translateY(0); } 40% { opacity: 1; transform: translateY(-3px); } }
.is-pending { position: relative; }
.st-key-sitelist [role="radiogroup"] > div.is-pending { background: #e4e6e9; }
.st-key-sitelist [role="radiogroup"] > div.is-pending::after, [data-testid="stButtonGroup"] button.is-pending::after {
    content:""; position:absolute; right: 14px; top: 50%; width: 22px; height: 6px; margin-top: -3px;
    background: radial-gradient(circle, #6b7079 2.2px, transparent 2.6px) 0 0 / 8px 6px repeat-x; animation: dotpulse .8s ease-in-out infinite; }
[data-testid="stButtonGroup"] button.is-pending::after { right: auto; left: 50%; margin-left: -11px; top: auto; bottom: 2px; margin-top: 0;
    background-image: radial-gradient(circle, #141414 2px, transparent 2.4px); }
@keyframes dotpulse { 0%, 100% { opacity: .3; } 50% { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .dots3 i, .is-pending::after { animation: none !important; } }
/* data status: same height as the nav pill so the centres line up */
.st-key-topbar .stMarkdown { margin: 0 !important; }
.st-key-topbar [data-testid="stColumn"] { align-self: center; }
.infob { height: 38px; align-items: center; }
.st-key-topbar .stElementContainer:has(.infob), .st-key-topbar .stElementContainer:has(.infob) .stMarkdown, .st-key-topbar .stElementContainer:has(.infob) [data-testid=stMarkdownContainer] { height: 38px !important; }
.info { height: 38px; box-sizing: border-box; padding: 0 14px !important; }
/* page is built behind the skeleton and revealed in one go */
body:has(.skel) .st-key-pagebody { visibility: hidden; max-height: 0; overflow: hidden; }
.st-key-pagebody { animation: page-in .2s ease both; }
@keyframes page-in { from { opacity: 0; } to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .st-key-pagebody { animation: none; } }
/* pending dots stay visible on the already-dark selected row */
.st-key-sitelist [role="radiogroup"] > div[data-selected="true"].is-pending::after { background-image: radial-gradient(circle, #d7f25c 2.2px, transparent 2.6px); }
/* ---- footer ---- */
.appfoot { width: 100vw; margin-left: calc(50% - 50vw); background:#fff; border-top: 1px solid var(--line); margin-top: 56px;
        padding: 40px calc(50vw - 50%) 28px; box-sizing: border-box; }
.appfoot .cols { display:grid; grid-template-columns: 1.6fr 1fr 1fr 1fr; gap: 32px; }
.appfoot .fh { font-size: .8rem; color: var(--muted); font-weight: 600; margin: 0 0 10px; padding: 0; }
.appfoot p, .appfoot li { font-size: .84rem; color: var(--text); line-height: 1.6; margin: 0; }
.appfoot ul { list-style: none; padding: 0; margin: 0; }
.appfoot a { color: var(--ink); text-decoration: underline; text-underline-offset: 3px; }
.appfoot .base { display:flex; justify-content:space-between; gap: 16px; flex-wrap: wrap; border-top: 1px solid var(--line);
              margin-top: 28px; padding-top: 16px; font-size: .78rem; color: var(--muted); }
@media (max-width: 1000px) { .appfoot .cols { grid-template-columns: 1fr 1fr; } }
</style>
"""

# Markdown ends an HTML block at a blank line, so strip blank lines (otherwise the CSS renders as text).
CSS = "\n".join(line for line in _CSS.splitlines() if line.strip())

LOGO = ("<svg width='34' height='34' viewBox='0 0 34 34' xmlns='http://www.w3.org/2000/svg'>"
        "<rect width='34' height='34' rx='11' fill='#141414'/>"
        "<path d='M18.6 7.5 10.5 19h6l-1.3 7.5L23.5 15h-6.1l1.2-7.5Z' fill='#d7f25c'/></svg>")


_IC = ("<svg viewBox='0 0 64 64' width='{s}' height='{s}' fill='none' stroke='#141414' stroke-width='2.2' "
       "stroke-linecap='round' stroke-linejoin='round' role='img' aria-label='{a}'>{b}</svg>")
_CHARGER_SVG = {
    # Slow AC point: IEC 60309 industrial socket face (the connector of Bharat AC-001 boxes), with an AC wave
    "ac": ("Slow AC socket",
           "<rect x='14' y='5' width='36' height='54' rx='9'/>"
           "<circle cx='32' cy='27' r='13' fill='#d7f25c'/>"
           "<circle cx='32' cy='19.5' r='2.9' fill='#141414' stroke='none'/>"
           "<circle cx='25.4' cy='31' r='2.2' fill='#141414' stroke='none'/>"
           "<circle cx='38.6' cy='31' r='2.2' fill='#141414' stroke='none'/>"
           "<path d='M23 49.5c2.25-3.6 4.5-3.6 6.75 0s4.5 3.6 6.75 0 4.5-3.6 6.75 0'/>"),
    # Fast DC: CCS2 connector face, Type 2 head (7 pins) above two large DC pins
    "dc": ("CCS2 fast DC connector",
           "<path d='M24.5 6.5h15a15.5 15.5 0 1 1-15 0z' fill='#d7f25c'/>"
           "<circle cx='28.6' cy='12.6' r='1.7' fill='#141414' stroke='none'/><circle cx='35.4' cy='12.6' r='1.7' fill='#141414' stroke='none'/>"
           "<circle cx='25' cy='20' r='2.1' fill='#141414' stroke='none'/><circle cx='32' cy='20' r='2.1' fill='#141414' stroke='none'/>"
           "<circle cx='39' cy='20' r='2.1' fill='#141414' stroke='none'/>"
           "<circle cx='28.6' cy='27.4' r='2.1' fill='#141414' stroke='none'/><circle cx='35.4' cy='27.4' r='2.1' fill='#141414' stroke='none'/>"
           "<rect x='16' y='40' width='32' height='17' rx='8.5'/>"
           "<circle cx='25' cy='48.5' r='3.6' fill='#141414' stroke='none'/><circle cx='39' cy='48.5' r='3.6' fill='#141414' stroke='none'/>"),
    # Expressway: canopy bay with a fast charger and cable, by the road
    "hw": ("Expressway fast-charging bay",
           "<rect x='6' y='7' width='52' height='7' rx='2.5' fill='#d7f25c'/>"
           "<path d='M12 14v38M52 14v38'/>"
           "<rect x='22' y='22' width='16' height='28' rx='3'/>"
           "<rect x='25.5' y='26' width='9' height='6' rx='1.2'/>"
           "<path d='M31.5 36l-3 5h4l-3 5' stroke-width='2'/>"
           "<path d='M38 30c6 0 8 3 8 8v6'/><rect x='43' y='44' width='6' height='8' rx='1.8'/>"
           "<path d='M4 52h56'/><path d='M8 58h7M21 58h7M34 58h7M47 58h7' stroke-width='2.6'/>"),
    # Battery swap: cabinet of packs (charged = lime, one empty slot) and a pack being swapped
    "swap": ("Battery-swap cabinet",
             "<rect x='6' y='5' width='30' height='54' rx='4'/>"
             "<rect x='10.5' y='10' width='9' height='10' rx='1.8' fill='#d7f25c'/><rect x='22.5' y='10' width='9' height='10' rx='1.8' fill='#d7f25c'/>"
             "<rect x='10.5' y='24' width='9' height='10' rx='1.8' fill='#d7f25c'/><rect x='22.5' y='24' width='9' height='10' rx='1.8'/>"
             "<rect x='10.5' y='38' width='9' height='10' rx='1.8' fill='#d7f25c'/><rect x='22.5' y='38' width='9' height='10' rx='1.8' stroke-dasharray='2.5 2.5'/>"
             "<rect x='43' y='30' width='15' height='24' rx='3' fill='#d7f25c'/><path d='M47.5 30v-3h6v3'/>"
             "<path d='M51.5 35l-3 6h4.2l-3 6' stroke-width='2'/>"
             "<path d='M39 19c5.5-5 13-4 16.5 2'/><path d='M55.8 15.8l-.3 5.4-5.3-.6'/>"),
}


def charger_icon(kind, size=56):
    """Inline SVG for a charger type: ac, dc, hw (expressway) or swap."""
    a, body = _CHARGER_SVG[kind]
    return _IC.format(s=size, a=a, b=body)


def brand():
    return f"<div class='brand'>{LOGO}<div><b>EV Infra Map</b><span>UP pilot · India screen</span></div></div>"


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


def compare_tile(ours, flat, budget, sc, pe):
    """ours / flat: rows of plan.comparison() (same eligible sites, same site-specific costs, same private-entry assumption)."""
    rows = [("Sites funded", ours["sites"], flat["sites"], ""),
            ("Extra charging, kWh per day (2028)", ours["additional_energy"], flat["additional_energy"], ""),
            ("EV owners gaining a first nearby charger", ours["additional_access"], flat["additional_access"], ""),
            ("Sites in Aspirational Districts", ours["asp_sites"], flat["asp_sites"], "")]
    body = ""
    for lbl, a, b, unit in rows:
        mx = max(a, b, 1e-9)
        body += (f"<div class='brow'><div class='lbl'>{lbl}</div><div class='bars'>"
                 f"<div class='bar'><i style='width:{max(a / mx * 78, 1):.1f}%;background:{COL['ours']}'></i><span><b>{a:,.0f}{unit}</b></span></div>"
                 f"<div class='bar'><i style='width:{max(b / mx * 78, 1):.1f}%;background:{COL['naive_bar']}'></i><span>{b:,.0f}{unit}</span></div>"
                 f"</div></div>")
    return f"""<div class='tile s7'>
<div class='th'><div><h3>Same ₹{budget} crore, two ways to spend it</h3><div class='sub'>Flat-grant rule: ₹45 lakh per town, biggest towns of the districts with most EVs per listed charger</div></div><span class='pill'>{sc.title()} scenario</span></div>
<div class='cmp-top'>
<div><small>Flat grants: spent on sites already profitable or served</small><div class='big'>₹{flat['to_market_or_served_cr']:.1f} cr</div><div class='cap'>of ₹{flat['spent_cr']:.1f} cr spent</div></div>
<div class='us why' tabindex='0' aria-describedby='why0'><small>Market vs Mandate: spent on sites already profitable or served</small><div class='big'>₹{ours['to_market_or_served_cr']:.1f} cr <i class='ic'>i</i></div><div class='cap'>of ₹{ours['spent_cr']:.1f} cr spent. Hover to see why.</div><div class='whytip' id='why0' role='tooltip'><b>Why this is ₹0 by design</b><p>The plan only pays <b>Mandate</b> sites, each up to its own shortfall. <b>Market</b> sites get land, permits and grid help instead of cash; <b>Covered</b> sites get nothing.</p><p>The comparison is fair: both rules use the same candidate sites and costs, and assume a profitable site is built anyway with {pe:.0%} probability (slider in Overview).</p><p class='fine'>If EVs grow faster, a funded site may become profitable on its own: support is paid by reverse auction, so it bids close to zero.</p></div></div>
</div>
{body}
<div class='keys'><span><i style='background:{COL['ours']}'></i>Market vs Mandate</span><span><i style='background:{COL['naive_bar']}'></i>Flat-grant rule</span></div>
</div>"""


def split_tile(n_market, n_mandate, n_covered, total_vgf_cr, n_low=0, n_elig=None):
    total = n_market + n_mandate + n_covered + n_low
    segs = "".join(f"<div style='flex:{n};background:{COL[k]}'></div>" for k, n in
                   (("Market", n_market), ("Mandate", n_mandate), ("Covered", n_covered), ("Low demand", n_low)))
    rows = [("Market", n_market, "An operator profits. Enable with permits, land and grid, no subsidy."),
            ("Mandate", n_mandate, "Needed, but loses money over 10 years. Fund through a reverse auction."),
            ("Covered", n_covered, "Already served by chargers nearby.")] + (
            [("Low demand", n_low, "No charger in reach, but too little demand for a station yet.")] if n_low else [])
    lr = "".join(f"<div class='lrow'><i style='background:{COL[k]}'></i><div>{k}<small>{d}</small></div><b>{n}</b></div>"
                 for k, n, d in rows)
    return f"""<div class='tile s5 dark'>
<div class='th'><div><h3>Who should build where</h3><div class='sub'>Each site tested on 10-year operator profit</div></div></div>
<div class='num'>{total}<small>sites assessed</small></div>
<div class='split'>{segs}</div>
{lr}
<div class='sub foot'>Supporting every capital-eligible Mandate site{f" ({n_elig})" if n_elig is not None else ""} would cost ₹{total_vgf_cr:,.1f} crore in total.</div>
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
<div class='num'>{pct:.0f}%<small>reported operational (MHI, 1 Mar 2026)</small></div>
<div class='cells'>{cells}</div>
<div class='facts'>
<div><span>Approved / working</span><b>{lb['fame2_up_approved']} / {lb['fame2_up_operational']}</b></div>
<div><span>Official stations in Market or Covered areas</span><b>{(lb['in_market_sites'] + lb['in_covered_sites']) / lb['official_total'] * 100:.0f}%</b></div>
<div><span>Mandate sites with no working charger</span><b>{lb['mandate_sites_without_working_charger']} of {lb['mandate_sites']}</b></div>
</div></div>"""


def first_sites_tile(rows, budget):
    body = "".join(f"<div class='srow'><div>{n}<small>{d}</small></div><b>₹{s:,.1f}<small>lakh</small></b></div>"
                   for n, d, s in rows)
    return f"""<div class='tile s4 limet'>
<div class='th'><div><h3>Cheapest sites to unlock first</h3><div class='sub'>From the ₹{budget} crore plan, by support needed</div></div></div>
{body}
<div class='sub' style='margin-top:10px'>Full list, stability and CSV in Budget planner.</div>
</div>"""


def steps_html(items):
    return "<div class='tile' style='margin-bottom:14px'><div class='steps'>" + "".join(
        f"<div><div class='k'>0{i}</div><b>{t}</b><p>{d}</p></div>" for i, (t, d) in enumerate(items, 1)) + "</div></div>"


def side(title, inner):
    return f"<div class='side'><h4>{title}</h4>{inner}</div>"


def legend_rows(items):
    return "".join(f"<div class='legrow'><i style='background:{c}'></i><span>{n}</span><b>{v}</b></div>" for n, c, v in items)


def skeleton(kind="page", label="Loading"):
    """Placeholder with the same footprint as the content it stands in for, so nothing jumps when it arrives."""
    line = lambda w: f"<i style='width:{w}%'></i>"  # noqa: E731
    tile = lambda span, inner, h="": f"<div class='sk' style='grid-column: span {span};{h}'>{inner}</div>"  # noqa: E731
    if kind == "map":
        body = (tile(12, line(35) + line(20)) + tile(9, "<i class='blk' style='min-height:640px'></i>", "padding:8px;")
                + tile(3, line(50) + line(90) + line(80) + line(85) + line(70) + line(60)))
    elif kind == "table":
        body = ("".join(tile(3, line(45) + "<i class='big' style='width:60%'></i>" + line(70)) for _ in range(4))
                + tile(12, "".join(line(w) for w in (30, 100, 96, 100, 92, 100, 97, 94, 100, 90))))
    elif kind == "site":
        body = (tile(4, line(40) + "<i class='big'></i>" + "<i class='blk' style='min-height:180px'></i>")
                + tile(8, line(25) + "<i class='big' style='width:30%'></i>" + "".join(line(w) for w in (95, 90, 100, 85, 92, 88, 96, 80, 94, 70))))
    elif kind == "chart":
        body = (tile(12, line(20) + "".join(line(w) for w in (90, 80, 85, 70)))
                + tile(12, line(30) + "<i class='blk' style='min-height:300px;margin-top:14px'></i>"))
    elif kind == "cards":
        body = ("".join(tile(4, line(40) + "<i class='big'></i>" + line(90) + line(80) + line(85) + line(75) + line(90) + line(70)) for _ in range(3))
                + "".join(tile(6, line(30) + "<i class='blk' style='min-height:240px;margin-top:14px'></i>") for _ in range(2)))
    else:
        body = (tile(7, line(45) + line(70) + "<i class='big'></i>" + line(95) + line(90) + line(85) + line(92))
                + tile(5, line(40) + "<i class='big'></i>" + line(90) + line(80) + line(85))
                + "".join(tile(4, line(50) + line(90) + line(80) + line(70)) for _ in range(3)))
    return f"<div role='status' aria-live='polite'><p class='sk-label'>{label}…</p><div class='skel'>{body}</div></div>"


def state(title, text):
    return f"<div class='state'><b>{title}</b><p>{text}</p></div>"


def footer(built, data_status, n_points, n_official):
    return f"""<footer class='appfoot'>
<div class='cols'>
<div>{brand()}<p style='margin-top:14px;color:#6b7079;max-width:360px'>Decision support for public EV charging: where the market will build on its own, and where public money is needed, how much and until when.</p></div>
<div><div class='fh'>Data</div><ul><li>VAHAN registrations</li><li>Ministry of Power charger counts</li><li>OpenStreetMap, Open Charge Map</li><li>Census 2011</li></ul></div>
<div><div class='fh'>This build</div><ul><li>Pipeline run {built}</li><li>{data_status}</li><li>{n_points} mapped of {n_official:,} official chargers</li></ul></div>
<div><div class='fh'>Project</div><ul><li>Team AIPANDA, IIT Bombay</li><li><a href='https://github.com/payal-priyadarshini-sahoo-pps/aipanda-ev-infra-map' target='_blank' rel='noopener'>Source code</a></li><li>Method and assumptions: Method page</li><li>Built with AI assistance (Claude)</li></ul></div>
</div>
<div class='base'><span>Model outputs for planning. Verify land, grid connection and costs on site before tendering.</span><span>© 2026 Team AIPANDA</span></div>
</footer>"""


def scenario_card(name, desc, current, rows_main, rows_plan, cost_cr):
    def facts(rows):
        return "<div class='facts'>" + "".join(f"<div><span>{k}</span><b>{v}</b></div>" for k, v in rows) + "</div>"
    pill = "<span class='pill'>Selected</span>" if current else ""
    return (f"<div class='tile s4 scn{' dark' if current else ''}'>"
            f"<div class='th'><div><h3>{name}</h3><div class='sub'>{desc}</div></div>{pill}</div>"
            f"<div class='num'>₹{cost_cr:,.1f}<small>crore</small></div><div class='cap'>to fund every Mandate site</div>"
            f"<div class='grp'>Demand and sites</div>{facts(rows_main)}<div class='grp'>With the current budget</div>{facts(rows_plan)}</div>")


def map_loader(n_sites):
    return (f"<div class='maploader' role='status' aria-live='polite'><div class='dots'></div>"
            f"<div class='lbl'><i class='ring'></i>Plotting {n_sites} sites<small>· districts, chargers, demand</small></div></div>")


def dtable(cols, rows, max_height=520, foot=""):
    """cols: list of (label, kind, priority) with kind in {'t' text, 'r' right/number, 'w' wide text}; rows: lists of cell HTML."""
    cls = lambda k, p: " ".join(c for c in ({"r": "r", "w": "wide"}.get(k, ""), f"p{p}" if p > 1 else "") if c)  # noqa: E731
    head = "".join(f"<th class='{cls(k, p)}'>{lbl}</th>" for lbl, k, p in cols)
    body = "".join("<tr>" + "".join(f"<td class='{cls(k, p)}' data-l='{lbl}'>{v}</td>" for (lbl, k, p), v in zip(cols, r)) + "</tr>"
                   for r in rows)
    f = f"<div class='dt-foot'>{foot}</div>" if foot else ""
    return (f"<div class='dt-wrap' style='max-height:{max_height}px'><table class='dt'><thead><tr>{head}</tr></thead>"
            f"<tbody>{body}</tbody></table></div>{f}")


def cbar(value, vmax, text):
    w = 0 if vmax <= 0 else max(2, min(100, value / vmax * 100))
    return f"<div class='cbar'><s><i style='width:{w:.0f}%'></i></s><span>{text}</span></div>"


def info_badge(label, estimated, text, facts):
    rows = "".join(f"<div><span>{k}</span><b>{v}</b></div>" for k, v in facts)
    return (f"<div class='infob'><div class='info{' est' if estimated else ''}' tabindex='0' role='button' aria-label='Data status: {label}'>"
            f"<i class='d'></i><span>{label}</span><i class='ic'>i</i>"
            f"<div class='tip' role='tooltip'><b>Data status</b><p>{text}</p><div class='facts'>{rows}</div></div></div></div>")


def pop_head(title, sub):
    return f"<div class='pop-h'><b>{title}</b><span>{sub}</span></div>"


def pop_label(title, sub, value=None):
    v = f"<span class='v'>{value}</span>" if value is not None else ""
    return f"<div class='pop-l'><div><b>{title}</b><span>{sub}</span></div>{v}</div>"


def pop_ends(left, right):
    return f"<div class='pop-ends'><span>{left}</span><span>{right}</span></div>"


def site_row_caption(site_id, district, cls, vgf, in_plan):
    money = (f"needs ₹{vgf / 1e5:,.1f} lakh" if cls == "Mandate" else "profitable, no money needed" if cls == "Market"
             else "already has chargers" if cls == "Covered" else "demand too low for now")
    return f"{district} · {money}{' · in plan' if in_plan else ''}"


SPLASH_CSS = '.stElementContainer:has(.splash) { position: fixed !important; inset: 0; z-index: 10000; width: 100vw !important; height: 100vh; pointer-events: none; } .splash { position: fixed; inset: 0; background: #eceef0; display:grid; place-items:center; z-index: 10000; pointer-events: auto;           animation: splash-out .4s ease 1.3s forwards; } .splash .in { display:flex; flex-direction:column; align-items:center; gap: 14px; animation: splash-in .35s ease both; } .splash .mk { width: 56px; height: 56px; border-radius: 16px; background: #141414; display:grid; place-items:center; } .splash .mk svg { width: 26px; height: 26px; } .splash .nm { font-size: 1.15rem; font-weight: 700; letter-spacing: -0.02em; color: #141414; } .splash .sb { font-size: .8rem; color: #6b7079; margin-top: -10px; } .splash .bar { width: 160px; height: 3px; border-radius: 3px; background: #d9dce0; overflow: hidden; margin-top: 4px; } .splash .bar i { display:block; height: 100%; width: 100%; background: #141414; transform-origin: left; animation: splash-bar 1.25s cubic-bezier(.4,0,.2,1) both; } .splash .st { font-size: .74rem; color: #7a7f87; height: 1em; } @keyframes splash-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } } @keyframes splash-bar { from { transform: scaleX(0); } to { transform: scaleX(1); } } @keyframes splash-out { to { opacity: 0; visibility: hidden; pointer-events: none; } } @media (prefers-reduced-motion: reduce) { .splash { animation: splash-out .01s linear .6s forwards; } .splash .bar i, .splash .in { animation: none; } } '


def splash():
    bolt = ("<svg viewBox='0 0 24 24' fill='#d7f25c' aria-hidden='true'><path d='M13 2 4 14h7l-1 8 9-12h-7z'/></svg>")
    return (f"<style>{SPLASH_CSS}</style><div class='splash' role='status' aria-label='Loading EV Infra Map'><div class='in'><div class='mk'>{bolt}</div>"
            f"<div class='nm'>EV Infra Map</div><div class='sb'>Uttar Pradesh pilot</div>"
            f"<div class='bar'><i></i></div><div class='st'>Loading sites and chargers</div></div></div>")


def busy_pill():
    return "<div class='busy-pill' role='status' aria-live='polite'><span class='dots3'><i></i><i></i><i></i></span>Updating</div>"


# Click feedback. Runs in a 1 px same-origin frame and listens on the app page: when a control that reruns the app is
# used, the clicked item gets .is-pending and <body> gets .st-busy until the page has stopped changing.
BUSY_JS = r"""<script>
(function () {
  const d = window.parent.document, body = d.body;
  if (d.__busy) { for (const [ev, fn] of d.__busy) d.removeEventListener(ev, fn, true); }
  if (d.__busyObs) d.__busyObs.disconnect();
  let poll = null, cap = null, started = 0, sawStale = false;
  const clear = () => { clearInterval(poll); body.classList.remove('st-busy'); d.querySelectorAll('.is-pending').forEach(e => e.classList.remove('is-pending')); };
  // Done when Streamlit has replaced every faded (stale) element and no page skeleton is up. Map tiles and
  // other iframes keep loading on their own, with their own loaders.
  const check = () => {
    const pending = d.querySelector('[data-stale=true], [data-testid=stStatusWidget], .skel');
    if (pending) { sawStale = true; return; }
    const t = performance.now() - started;
    if ((sawStale && t > 350) || t > 1500) clear();
  };
  const busy = (el) => {
    clear(); if (el) el.classList.add('is-pending');
    body.classList.add('st-busy'); started = performance.now(); sawStale = false;
    poll = setInterval(check, 120);
    clearTimeout(cap); cap = setTimeout(clear, 15000);
  };
  const target = (e) => {
    const t = e.target && e.target.closest ? e.target : null;
    if (!t || t.closest('[data-testid=stPopoverButton], [data-testid=stDownloadButton], [data-testid=stTooltipIcon]')) return null;
    const row = t.closest('.st-key-sitelist [role=radiogroup] > div');
    if (row) return row.dataset.selected === 'true' ? null : row;
    const sb = t.closest('[data-testid=stButtonGroup] button');
    if (sb) return sb.getAttribute('aria-checked') === 'true' ? null : sb;
    return t.closest('[data-testid=stBaseButton-secondary]:not([disabled]), [data-testid=stBaseButton-primary]:not([disabled]), '
                   + '[role=option], [data-testid=stCheckbox] label, label[data-baseweb=checkbox], [data-testid=stRadioOption]');
  };
  const onClick = (e) => { const el = target(e); if (el) busy(el); };
  const onKey = (e) => {
    if (e.key === 'Enter' && e.target.matches && e.target.matches('input[type=text]')) return busy(null);
    if (e.key === 'Enter' || e.key === ' ') { const el = target(e); if (el) busy(el); }
  };
  const onUp = (e) => { if (e.target.closest && e.target.closest('[data-testid=stSlider]')) busy(null); };
  d.__busy = [['click', onClick], ['keydown', onKey], ['pointerup', onUp]];
  for (const [ev, fn] of d.__busy) d.addEventListener(ev, fn, true);
})();
</script>"""
