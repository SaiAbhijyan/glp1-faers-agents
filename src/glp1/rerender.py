"""Re-render the dashboards from a finished run folder. No openFDA call, no model call.

Usage: uv run python -m glp1.rerender [--run runs/final]
Writes <run>/dashboard.html (relative links) and the root dashboard.html (links into <run>/).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .dashboard import render_dashboard
from .models import Finding
from .chat import render_chat
from .qa import build_facts

ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", default="runs/final")
    args = ap.parse_args(argv)
    run_dir = (ROOT / args.run).resolve()
    fj = json.loads((run_dir / "findings.json").read_text())
    tables = {p.stem: pd.read_csv(p).to_dict("records") for p in (run_dir / "tables").glob("*.csv")}
    audit = [json.loads(x) for x in (run_dir / "audit.jsonl").read_text().splitlines() if x.strip()]
    end = [e for e in audit if e.get("event") == "run_end"][-1]
    common = dict(headline=fj["headline"], findings=[Finding(**f) for f in fj["findings"]], tables=tables,
                  limits=fj["limits"], data_date=fj["data_date"], run_id=fj["run_id"],
                  api_live=end["api_live"], api_cache=end["api_cache"])
    facts = build_facts(ROOT, run_dir)
    rel = run_dir.relative_to(ROOT).as_posix() + "/"
    (run_dir / "dashboard.html").write_text(render_dashboard(**common, qa_facts=facts))
    (ROOT / "dashboard.html").write_text(render_dashboard(**common, prefix=rel, qa_facts=facts, chat_prefix=""))
    (run_dir / "chat.html").write_text(render_chat(facts))
    (ROOT / "chat.html").write_text(render_chat(facts, prefix=rel))
    print(f"re-rendered dashboards and chat.html in {run_dir} and {ROOT} (no API calls)")


if __name__ == "__main__":
    main()
