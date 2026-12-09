"""Standalone Q&A chat page (chat.html). Rule-based engine over verified run files. No model, no network."""
from __future__ import annotations

import json
from pathlib import Path

from .qa import ENGINE_JS

UI_JS = Path(__file__).with_name("chat_ui.js")
LIVE_URL = "https://glp-1-adverse-event-reports-semaglutide-o25g.pages.grok.bot/"

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GLP-1 FAERS Data Q&amp;A Bot</title>
<style>
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,Segoe UI,Roboto,sans-serif;background:#f1f5f9;color:#0f172a}
header{background:#fff;border-bottom:1px solid #e2e8f0;padding:14px 22px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header h1{font-size:18px;margin:0}
.scope{font-size:12.5px;color:#475569;background:#f1f5f9;border:1px solid #e2e8f0;border-radius:999px;padding:5px 12px}
.spacer{flex:1}
button{font:inherit;cursor:pointer}
.clear{border:1px solid #cbd5e1;background:#fff;border-radius:8px;padding:6px 12px;font-size:13px}
.nav a{color:#2563eb;font-size:13px;margin-left:12px}
.nav a.live{font-weight:600}
.main{display:grid;grid-template-columns:minmax(0,1fr) 290px;gap:18px;max-width:1240px;margin:0 auto;padding:18px}
.pane{background:#fff;border:1px solid #e2e8f0;border-radius:14px;display:flex;flex-direction:column;height:calc(100vh - 110px);min-height:520px}
.thread{flex:1;overflow-y:auto;padding:18px;display:flex;flex-direction:column;gap:12px}
.row{display:flex}
.row.user{justify-content:flex-end}
.bubble{background:#e0e7ff;border-radius:14px 14px 4px 14px;padding:10px 14px;max-width:75%}
.card{background:#f8fafc;border:1px solid #e2e8f0;border-radius:14px 14px 14px 4px;padding:12px 16px;max-width:86%}
.card.oos{background:#fffbeb;border-color:#fcd34d}
.who{font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.06em}
.head{display:flex;align-items:center;gap:10px;margin-bottom:4px}
.badge{font-size:11px;font-weight:700;padding:3px 9px;border-radius:999px}
.b-in{background:#dcfce7;color:#166534}.b-oos{background:#fef3c7;color:#92400e}
p{margin:5px 0;font-size:14px;line-height:1.5}
.lead{font-weight:700;margin-top:9px}
.sorry{font-weight:700;color:#b45309;margin-top:9px}
.srch{margin-top:10px;font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.06em}
.src{margin:3px 0 0;padding-left:18px}
.src li{font-size:12px;color:#475569;word-break:break-all}
a{color:#2563eb}
.bottom{border-top:1px solid #e2e8f0;padding:12px 16px}
.grp{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-bottom:6px}
.gl{font-size:11.5px;font-weight:700;color:#64748b;margin-right:4px}
.chip{border:1px solid #cbd5e1;background:#fff;border-radius:999px;padding:5px 11px;font-size:12.5px}
.chip-oos{border-color:#fcd34d;background:#fffbeb}
.ask{display:flex;gap:8px;margin-top:6px}
.ask input{flex:1;padding:10px 12px;border:1px solid #cbd5e1;border-radius:9px;font-size:14px}
.ask button{padding:10px 20px;border:0;border-radius:9px;background:#0f172a;color:#fff;font-size:14px}
aside{background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:16px;align-self:start;font-size:13px}
aside h2{font-size:14px;margin:0 0 8px}
aside h3{font-size:12px;margin:14px 0 4px;color:#64748b;text-transform:uppercase;letter-spacing:.06em}
aside ul{margin:4px 0;padding-left:18px}
aside li{margin:3px 0;word-break:break-word}
@media(max-width:860px){.main{grid-template-columns:1fr}.pane{height:75vh}}
</style></head><body>
<header>
<h1>GLP-1 FAERS Data Q&amp;A Bot</h1>
<span class="scope">openFDA FAERS 2021&ndash;2025 &middot; Data date __DATE__ &middot; __TOTAL__ reports &middot; Signal-only</span>
<span class="spacer"></span>
<button class="clear" id="ch-clear">Clear chat</button>
<span class="nav"><a class="live" href="__LIVE__" target="_blank" rel="noopener">Live Interactive Dashboard &amp; Q&amp;A Bot</a><a href="__DASH__">Dashboard</a><a href="__REPORT__">Full report</a></span>
</header>
<div class="main">
<div class="pane">
<div class="thread" id="ch-thread"></div>
<div class="bottom">
<div class="grp"><span class="gl">In-scope examples</span><span id="ch-in"></span></div>
<div class="grp"><span class="gl">Out-of-scope tests</span><span id="ch-out"></span></div>
<div class="ask"><input id="ch-q" type="text" placeholder="Ask about reports, findings, reactions, validation, agents, evals..."><button id="ch-go">Ask</button></div>
</div>
</div>
<aside>
<h2>Verified data scope</h2>
<h3>Drugs</h3><ul><li>Semaglutide (Ozempic, Wegovy, Rybelsus)</li><li>Tirzepatide (Mounjaro, Zepbound)</li><li>Liraglutide (Victoza, Saxenda)</li></ul>
<h3>Window</h3><ul><li>Reports received<br>2021-01-01 to 2025-12-31</li><li>Data date __DATE__ (API meta last_updated)</li><li>Run __RUN__</li></ul>
<h3>Source files</h3><ul>
<li>runs/final/tables/totals.csv, by_quarter.csv</li><li>runs/final/tables/by_sex.csv, by_age.csv</li><li>runs/final/tables/reactions.csv, reporter.csv</li><li>runs/final/tables/missing_fields.csv</li><li>runs/final/findings.json</li><li>runs/final/audit.jsonl</li><li>evals/results.json</li><li>notes/api-probe.md</li>
</ul>
<h3>Rules</h3><ul><li>Shares of reports, not risk.</li><li>No advice, no cause, no incidence.</li><li>Every answer cites its source.</li></ul>
</aside>
</div>
<script>var QA_FACTS=__FACTS__;
__ENGINE__
__UI__</script>
</body></html>
"""


def render_chat(facts: dict, prefix: str = "") -> str:
    """Standalone chat page. prefix points at the run folder (for the report link)."""
    total = sum(v["reports"] for v in facts["totals"].values())
    data = json.dumps(facts, separators=(",", ":")).replace("</", "<\\/")
    return (PAGE.replace("__DATE__", facts["meta"]["data_date"])
            .replace("__RUN__", facts["meta"]["run_id"])
            .replace("__TOTAL__", f"{total:,}")
            .replace("__LIVE__", LIVE_URL)
            .replace("__DASH__", "dashboard.html")
            .replace("__REPORT__", prefix + "report.md")
            .replace("__FACTS__", data)
            .replace("__ENGINE__", ENGINE_JS.read_text())
            .replace("__UI__", UI_JS.read_text()))
