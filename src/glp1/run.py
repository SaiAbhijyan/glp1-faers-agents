"""SUPERVISOR: runs GATHER -> PROCESS -> ANALYZE -> VALIDATE, then writes report and dashboard.

Usage: uv run python -m glp1.run [--offline] [--sample-limit N]
"""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

from . import llm
from .agents.analyze import AnalyzeAgent
from .agents.gather import GatherAgent
from .agents.process import ProcessAgent
from .agents.validate import ValidateAgent
from .api import OpenFDA
from .audit import Audit
from .chat import render_chat
from .dashboard import render_dashboard, render_report
from .qa import build_facts

ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true", help="replay cached responses only (0 API calls)")
    ap.add_argument("--sample-limit", type=int, default=999, help="records per drug per year (max 999)")
    ap.add_argument("--cache-dir", default=None,
                    help="cache folder (default data/raw; with --offline and no data/raw, data/cache_counts)")
    ap.add_argument("--runs-dir", default=None, help="folder for run outputs (default: runs/)")
    ap.add_argument("--no-root-dashboard", action="store_true",
                    help="do not overwrite the root dashboard.html (used by evals and tests)")
    args = ap.parse_args(argv)
    if args.cache_dir is None:
        raw = ROOT / "data" / "raw"
        small = ROOT / "data" / "cache_counts"
        args.cache_dir = str(small if args.offline and not (raw / "manifest.jsonl").exists() else raw)

    run_id = time.strftime("%Y%m%d-%H%M%S") + ("-offline" if args.offline else "")
    run_dir = Path(args.runs_dir or ROOT / "runs") / run_id
    audit = Audit(run_dir / "audit.jsonl")
    audit.log("run_start", agent="supervisor", run_id=run_id, offline=args.offline,
              llm="enabled" if llm.enabled() else "disabled", llm_base_url=llm.BASE_URL,
              llm_model=llm.MODEL, llm_guard_model=llm.GUARD_MODEL)
    print(f"run {run_id} | offline={args.offline} | cache={args.cache_dir} | llm: {'enabled' if llm.enabled() else 'disabled'}")
    api = OpenFDA(Path(args.cache_dir), audit, offline=args.offline)

    def step(name, fn, *a):
        audit.log("agent_start", agent=name)
        t0 = time.time()
        out = fn(*a)
        audit.log("agent_end", agent=name, seconds=round(time.time() - t0, 2),
                  api_live=audit.counts["api_live"], api_cache=audit.counts["api_cache"])
        print(f"  {name}: done in {time.time() - t0:.1f}s (api live {audit.counts['api_live']}, cache {audit.counts['api_cache']})")
        return out

    g = step("gather", GatherAgent(api, args.sample_limit).run)
    p = step("process", ProcessAgent(Path(args.cache_dir), run_dir, audit).run, g)
    a = step("analyze", AnalyzeAgent(audit).run, p)
    v = step("validate", ValidateAgent(api, audit).run, a)
    for f in v.findings:
        audit.log("finding", agent="validate", id=f.id, status=f.status, value=f.value, note=f.validation["note"])

    common = dict(headline=a.headline, findings=v.findings, tables=p.tables, limits=v.limits,
                  data_date=api.data_date, run_id=run_id, api_live=audit.counts["api_live"],
                  api_cache=audit.counts["api_cache"])
    (run_dir / "findings.json").write_text(json.dumps(
        {"run_id": run_id, "data_date": api.data_date, "headline": a.headline,
         "findings": [f.model_dump() for f in v.findings], "limits": v.limits}, indent=2))
    (run_dir / "report.md").write_text(render_report(missing=p.missing_fields, quality=p.sample_quality, **common))
    qa_facts = build_facts(ROOT, run_dir)
    (run_dir / "dashboard.html").write_text(render_dashboard(**common, qa_facts=qa_facts))
    (run_dir / "chat.html").write_text(render_chat(qa_facts))
    if not args.no_root_dashboard:
        (ROOT / "chat.html").write_text(render_chat(qa_facts, prefix=f"runs/{run_id}/"))
        (ROOT / "dashboard.html").write_text(render_dashboard(**common, prefix=f"runs/{run_id}/", qa_facts=qa_facts))
    audit.log("run_end", agent="supervisor", **audit.counts)
    print(f"done: {run_dir}")
    for f in v.findings:
        print(f"  {f.id} [{f.status}] {f.value} {f.unit} :: {f.claim}")
    return run_dir


if __name__ == "__main__":
    main()
