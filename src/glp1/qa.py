"""Data-grounded Q&A bot: builds the FACTS object from verified run files.

The bot has no model and no network. It answers only from FACTS, and every answer
names the file, table or query that holds the numbers (see qa_engine.js).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote_plus, urlencode

import pandas as pd

DRUGS = ["semaglutide", "tirzepatide", "liraglutide"]
ENGINE_JS = Path(__file__).with_name("qa_engine.js")
UI_JS = Path(__file__).with_name("qa_ui.js")
API = "https://api.fda.gov/drug/event.json"


def _url(query: str) -> str:
    return API + "?" + urlencode({"limit": 1, "search": query}, quote_via=quote_plus)


def _read(run_dir: Path, name: str) -> pd.DataFrame:
    return pd.read_csv(run_dir / "tables" / f"{name}.csv")


def build_facts(root: Path, run_dir: Path) -> dict:
    """Read only files already in the repo. No API call."""
    fj = json.loads((run_dir / "findings.json").read_text())
    t = _read(run_dir, "totals")
    q = _read(run_dir, "by_quarter")
    sx = _read(run_dir, "by_sex")
    ag = _read(run_dir, "by_age")
    rc = _read(run_dir, "reactions")
    rp = _read(run_dir, "reporter")
    ms = _read(run_dir, "missing_fields")
    sq = _read(run_dir, "sample_quality")

    facts: dict = {
        "drugs": DRUGS,
        "meta": {"data_date": fj["data_date"], "run_id": fj["run_id"], "window": "2021-01-01 to 2025-12-31",
                 "years": [2021, 2025]},
        "headline": fj["headline"],
        "limits": fj["limits"],
    }
    facts["totals"] = {r.drug: {"reports": int(r.reports), "serious": int(r.serious), "serious_pct": r.serious_pct,
                                "hosp": int(r.hospitalization), "hosp_pct": r.hospitalization_pct,
                                "death": int(r.death), "death_pct": r.death_pct} for r in t.itertuples()}
    q = q.assign(year=q.quarter.str[:4])
    facts["yearly"] = {d: {y: int(n) for y, n in g.groupby("year").reports.sum().items()}
                       for d, g in q.groupby("drug")}
    facts["quarters"] = {d: {r.quarter: int(r.reports) for r in g.itertuples()} for d, g in q.groupby("drug")}
    facts["sex"] = {d: {r.sex: [int(r.reports), r.serious_pct] for r in g.itertuples()} for d, g in sx.groupby("drug")}
    facts["age"] = {d: {r.age_band: [int(r.reports), r.serious_pct] for r in g.itertuples()}
                    for d, g in ag.groupby("drug")}
    facts["reactions"] = {d: [[r.reaction, int(r.reports), r.pct_of_reports] for r in g.sort_values("rank").head(10).itertuples()]
                          for d, g in rc.groupby("drug")}
    facts["reporter"] = {d: {r.reporter: [int(r.reports), r.pct] for r in g.itertuples()} for d, g in rp.groupby("drug")}
    facts["missing"] = {d: {r.field.split(".")[-1]: [int(r.missing), int(r.of), r.pct] for r in g.itertuples()}
                        for d, g in ms[ms.source.str.startswith("API")].groupby("drug")}
    facts["sample"] = {str(r["drug"]): {"kept": int(r.get("kept", 0)), "dropped_incomplete": int(r.get("dropped_incomplete", 0)),
                                        "dropped_duplicate_id": int(r.get("dropped_duplicate_id", 0))}
                       for r in sq.to_dict("records") if "drug" in r}

    finds = []
    for f in fj["findings"]:
        checks = f["validation"]["checks"]
        finds.append({
            "id": f["id"], "title": f["title"], "claim": f["claim"], "value": f["value"], "unit": f["unit"],
            "status": f["status"], "summary": f["summary"], "next_step": f["next_step"],
            "table": f["evidence"].get("table"), "parts": f["parts"],
            "max_rel_diff": max(c["relative_diff"] for c in checks),
            "tolerance": f["validation"].get("tolerance"),
            "urls": [[c["part"], _url(c["numerator_query"]), _url(c["denominator_query"])] for c in checks],
        })
    facts["findings"] = finds

    audit = [json.loads(x) for x in (run_dir / "audit.jsonl").read_text().splitlines() if x.strip()]
    ends = {e["agent"]: e for e in audit if e.get("event") == "agent_end"}
    facts["agents"] = {a: {"seconds": e["seconds"]} for a, e in ends.items()}
    calls = [e for e in audit if e.get("event") == "api_call"]
    facts["audit"] = {"events": len(audit), "api_calls": len(calls),
                      "llm_steps": sum(1 for e in audit if e.get("event") == "llm_step"),
                      "models": sorted({e["model"] for e in audit if e.get("model")})}
    facts["spike"] = {d: facts["quarters"][d] for d in DRUGS if d in facts["quarters"]}

    res = root / "evals" / "results.json"
    if res.exists():
        r = json.loads(res.read_text())["checks"]
        g = r["adversarial_guardrail"]
        facts["evals"] = {
            "tests": sum(len(re.findall(r"^def test_", p.read_text(), re.M)) for p in (root / "tests").glob("test_*.py")),
            "guard": {k: g[k] for k in ("n_cases", "tp", "fp", "fn", "tn", "precision", "recall", "f1")},
            "known_gaps": len(g.get("known_gaps", [])),
            "llm": r["llm_numeric_postcheck_and_fallback"],
            "golden": r["offline_golden_replay"],
        }
    return facts


def qa_html(facts: dict, prefix: str = "") -> str:
    """HTML block with chips, question box and the inline engine. Works offline."""
    engine = ENGINE_JS.read_text()
    ui = UI_JS.read_text()
    data = json.dumps(facts, separators=(",", ":")).replace("</", "<\\/")
    return (QA_SECTION + f"<script>var QA_FACTS={data};\n{engine}\n{ui}</script>")


QA_SECTION = """<div class="box" id="qa"><b>Ask the data</b>
<p class="small" style="margin:6px 0 10px">Answers come only from the verified files of this run. No model, no network. Every answer lists its source. If the data cannot answer, the bot says so.</p>
<div id="qa-chips"></div>
<div style="display:flex;gap:8px;margin-top:10px"><input id="qa-q" type="text" placeholder="Ask about reports, findings, reactions, validation, agents, evals..." style="flex:1;padding:9px 12px;border:1px solid #cbd5e1;border-radius:8px;font-size:14px"><button id="qa-go" style="padding:9px 16px;border:0;border-radius:8px;background:#0f172a;color:#fff;font-size:14px;cursor:pointer">Ask</button></div>
<div id="qa-out" style="margin-top:14px"></div></div>
"""
