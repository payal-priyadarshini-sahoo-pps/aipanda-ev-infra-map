"""Instant splash screen.

Streamlit can only draw what the script sends, and the script starts a few hundred ms after the page loads, so
Streamlit shows its own grey skeleton first. The fix used by production apps is a splash in the HTML page itself:
it paints before any JavaScript runs, then fades out after about 1.5 s.

Streamlit has no setting for this, so install() adds the splash to the index.html Streamlit serves. It is
idempotent (marked with SPLASH_MARK), touches nothing else, and fails quietly on a read-only install, in which
case the app falls back to its in-app splash (ui.splash).
"""
from pathlib import Path

SPLASH_MARK = "<!-- ev-infra-map splash -->"

_HEAD = SPLASH_MARK + """
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@500;700&display=swap" rel="stylesheet">
<style>
#ev-splash{position:fixed;inset:0;z-index:100000;background:#eceef0;display:grid;place-items:center;
  font-family:Manrope,"Segoe UI",system-ui,sans-serif;animation:evs-out .4s ease 1.4s forwards}
#ev-splash .in{display:flex;flex-direction:column;align-items:center;gap:14px;animation:evs-in .35s ease both}
#ev-splash .mk{width:56px;height:56px;border-radius:16px;background:#141414;display:grid;place-items:center}
#ev-splash .mk svg{width:26px;height:26px}
#ev-splash .nm{font-size:18px;font-weight:700;letter-spacing:-.02em;color:#141414}
#ev-splash .sb{font-size:13px;font-weight:500;color:#6b7079;margin-top:-10px}
#ev-splash .bar{width:160px;height:3px;border-radius:3px;background:#d9dce0;overflow:hidden;margin-top:4px}
#ev-splash .bar i{display:block;height:100%;background:#141414;transform-origin:left;animation:evs-bar 1.35s cubic-bezier(.4,0,.2,1) both}
#ev-splash .st{font-size:12px;color:#7a7f87}
@keyframes evs-in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@keyframes evs-bar{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes evs-out{to{opacity:0;visibility:hidden;pointer-events:none}}
@media (prefers-reduced-motion:reduce){#ev-splash{animation:evs-out .01s linear .6s forwards}#ev-splash .in,#ev-splash .bar i{animation:none}}
</style>
"""

_BODY = """<div id="ev-splash" role="status" aria-label="Loading EV Infra Map"><div class="in">
<div class="mk"><svg viewBox="0 0 24 24" fill="#d7f25c" aria-hidden="true"><path d="M13 2 4 14h7l-1 8 9-12h-7z"/></svg></div>
<div class="nm">EV Infra Map</div><div class="sb">Uttar Pradesh pilot</div><div class="bar"><i></i></div>
<div class="st">Loading sites and chargers</div></div></div>
"""

_installed = None


def install():
    """Add the splash to Streamlit's index.html once per process. Returns True when the served page carries it."""
    global _installed
    if _installed is not None:
        return _installed
    try:
        import streamlit
        index = Path(streamlit.__file__).parent / "static" / "index.html"
        html = index.read_text(encoding="utf-8")
        if SPLASH_MARK not in html and "</head>" in html and "<body>" in html:
            html = html.replace("</head>", _HEAD + "</head>", 1).replace("<body>", "<body>\n" + _BODY, 1)
            index.write_text(html, encoding="utf-8")
        _installed = SPLASH_MARK in index.read_text(encoding="utf-8")
    except Exception:  # read-only install or unexpected file: keep the in-app splash
        _installed = False
    return _installed
