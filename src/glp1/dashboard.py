"""Single-file HTML dashboard (Plotly inlined, opens offline) and markdown report."""
from __future__ import annotations

import html

import pandas as pd
import plotly.express as px
import plotly.io as pio
from jinja2 import Template

from .models import Finding
from .qa import qa_html

COLORS = {"semaglutide": "#2563eb", "tirzepatide": "#db2777", "liraglutide": "#059669"}
STATUS = {"CONFIRMED": "#059669", "ADJUSTED": "#d97706", "REJECTED": "#dc2626", "PENDING": "#6b7280"}

TPL = Template("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>GLP-1 adverse event reports, 2021-2025</title>
<style>
body{font-family:-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f8fafc;color:#0f172a}
.wrap{max-width:1150px;margin:0 auto;padding:28px}
h1{font-size:15px;text-transform:uppercase;letter-spacing:.08em;color:#64748b;margin:0 0 8px}
.headline{font-size:24px;line-height:1.35;font-weight:600;margin:0 0 6px}
.q{color:#475569;margin:0 0 22px}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:24px}
.card{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:18px}
.num{font-size:34px;font-weight:700}.unit{font-size:13px;color:#64748b}
.badge{display:inline-block;color:#fff;font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px}
.card h3{font-size:15px;margin:10px 0 6px}.card p{font-size:14px;margin:6px 0;line-height:1.45}
.next{color:#334155}.small{font-size:12px;color:#64748b}
.charts{display:grid;grid-template-columns:1fr 1fr;gap:16px}.chart{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:8px}
.full{grid-column:1/3}
.box{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:18px;margin-top:24px}
.box li{margin:4px 0;font-size:14px}
table{border-collapse:collapse;font-size:13px}td,th{padding:4px 10px;border-bottom:1px solid #e2e8f0;text-align:right}th:first-child,td:first-child{text-align:left}
a{color:#2563eb}
</style></head><body><div class="wrap">
<h1>GLP-1 adverse event reports &middot; openFDA FAERS &middot; 2021-2025</h1>
<p class="headline">{{ headline }}</p>
<p class="q">Question: How do reported adverse events compare across semaglutide, tirzepatide and liraglutide, and do the patterns differ by sex or age group?</p>
<div class="cards">
{% for f in findings %}
<div class="card">
<span class="badge" style="background:{{ status_color[f.status] }}">{{ f.status }}</span>
<span class="small">&nbsp;{{ f.id }}</span>
<div class="num">{{ f.value }}<span class="unit"> {{ f.unit }}</span></div>
<h3>{{ f.title }}</h3>
<p>{{ f.summary }}</p>
<p class="next"><b>Next step:</b> {{ f.next_step }}</p>
<p class="small">{{ f.validation.note or ("Re-derived with separate API queries; within " ~ (f.validation.tolerance*100)|round|int ~ "%.") }}</p>
</div>
{% endfor %}
</div>
{{ qa_block }}
<div class="charts">
<div class="chart">{{ chart1 }}</div>
<div class="chart">{{ chart2 }}</div>
<div class="chart full">{{ chart3 }}</div>
</div>
<div class="box"><b>Report counts (matched reports, receivedate 2021-01-01 to 2025-12-31)</b>
{{ totals_html }}</div>
<div class="box"><b>What this data can't tell us</b><ul>
{% for l in limits %}<li>{{ l }}</li>{% endfor %}
</ul></div>
<div class="box small">
<b>Data source:</b> openFDA Drug Adverse Event API (FAERS), <a href="https://api.fda.gov/drug/event.json">api.fda.gov/drug/event.json</a>.
<b>Data date (API meta last_updated):</b> {{ data_date }}. <b>Run:</b> {{ run_id }}.
<b>API calls this run:</b> {{ api_live }} live, {{ api_cache }} from cache.
<br><a href="{{ chat_href }}"><b>Open standalone Q&amp;A chat &rarr;</b></a><br><a href="{{ audit_href }}">Audit log (audit.jsonl)</a> &middot; <a href="{{ report_href }}">Full report (report.md)</a> &middot; <a href="{{ findings_href }}">findings.json</a>
<br>openFDA disclaimer: do not rely on openFDA to make decisions about medical care; the data is unvalidated.
</div></div></body></html>""")


def charts(tables: dict) -> tuple[str, str, str]:
    tot = pd.DataFrame(tables["totals"])
    long = tot.melt(id_vars="drug", value_vars=["serious_pct", "hospitalization_pct", "death_pct"],
                    var_name="flag", value_name="pct")
    long["flag"] = long["flag"].str.replace("_pct", "")
    c1 = px.bar(long, x="flag", y="pct", color="drug", barmode="group", color_discrete_map=COLORS,
                title="Share of reports by seriousness flag (%)", labels={"pct": "% of reports", "flag": ""})
    age = pd.DataFrame(tables["by_age"])
    c2 = px.bar(age, x="age_band", y="serious_pct", color="drug", barmode="group", color_discrete_map=COLORS,
                title="Share of reports marked serious, by age band (%)",
                labels={"serious_pct": "% serious", "age_band": "age at onset (years)"},
                category_orders={"age_band": ["<18", "18-44", "45-64", "65+"]}, hover_data=["reports"])
    q = pd.DataFrame(tables["by_quarter"])
    c3 = px.line(q, x="quarter", y="reports", color="drug", markers=True, color_discrete_map=COLORS,
                 title="Reports per quarter (by date first received)")
    out = []
    for i, fig in enumerate((c1, c2, c3)):
        fig.update_layout(height=360, margin=dict(l=40, r=20, t=50, b=40), legend_title_text="")
        out.append(pio.to_html(fig, full_html=False, include_plotlyjs="inline" if i == 0 else False))
    return tuple(out)


def render_dashboard(*, headline, findings: list[Finding], tables, limits, data_date, run_id,
                     api_live, api_cache, prefix: str = "", qa_facts: dict | None = None, chat_prefix: str = "") -> str:
    c1, c2, c3 = charts(tables)
    tot = pd.DataFrame(tables["totals"])
    sex = pd.DataFrame(tables["by_sex"]).pivot(index="drug", columns="sex", values="serious_pct")
    sex.columns = [f"serious % ({c})" for c in sex.columns]
    tot = tot.set_index("drug").join(sex).reset_index()
    qa_block = qa_html(qa_facts) if qa_facts else ""
    return TPL.render(qa_block=qa_block, headline=headline, findings=findings, status_color=STATUS, chart1=c1, chart2=c2,
                      chart3=c3, totals_html=tot.to_html(index=False, border=0), limits=limits,
                      data_date=data_date, run_id=run_id, api_live=api_live, api_cache=api_cache,
                      audit_href=prefix + "audit.jsonl", report_href=prefix + "report.md",
                      findings_href=prefix + "findings.json", chat_href=chat_prefix + "chat.html")


def render_report(*, headline, findings: list[Finding], tables, missing, quality, limits, data_date,
                  run_id, api_live, api_cache) -> str:
    L = [f"# GLP-1 adverse event reports (openFDA FAERS, 2021-2025): run {run_id}", "",
         f"**Headline:** {headline}", "",
         f"Data date (API meta last_updated): {data_date}. API calls: {api_live} live, {api_cache} cache.", ""]
    for f in findings:
        L += [f"## {f.id}: {f.title} [{f.status}]", "", f"- **Claim:** {f.claim}",
              f"- **Key number:** {f.value} {f.unit}", f"- **Summary:** {f.summary}",
              f"- **Recommended next step:** {f.next_step}",
              f"- **Table:** `{f.evidence.get('table')}`", f"- **Summary source:** {f.summary_source}",
              f"- **Validation:** {f.validation.get('note') or 'all parts within tolerance'}", ""]
        L.append("| part | table value | API re-derived | relative diff | numerator query |")
        L.append("|---|---|---|---|---|")
        for c in f.validation.get("checks", []):
            L.append(f"| {c['part']} | {c['table_value']} | {c['api_value']} ({c['api_numerator']:,}/{c['api_denominator']:,}) "
                     f"| {c['relative_diff']:.2%} | `{c['numerator_query']}` |")
        L.append("")
    L += ["## Missing fields", "", pd.DataFrame(missing).to_markdown(index=False) if _md() else
          pd.DataFrame(missing).to_string(index=False), "",
          "## Record sample quality (sample, not extrapolated)", "",
          pd.DataFrame(quality).to_string(index=False), "", "## Limits", ""]
    L += [f"- {x}" for x in limits]
    L += ["", "Audit log: `audit.jsonl` in this folder (every agent step and every API call, live or cache)."]
    return "\n".join(L)


def _md() -> bool:
    try:
        import tabulate  # noqa: F401
        return True
    except ImportError:
        return False
