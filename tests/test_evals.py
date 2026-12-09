"""Eval tests (no network). The 3 checks also run as `uv run python -m glp1.evals`."""
import json

from glp1 import evals, guardrail
from glp1.evals import ROOT


def test_check1_guardrail_adversarial_set():
    r = evals.check1_guardrail()
    assert 16 <= r["n_cases"] <= 20
    assert r["fp"] == 0 and r["precision"] == 1.0           # legitimate findings are never flagged
    assert r["core_cases_all_correct"] and r["passed"]
    # every violation category has at least 2 labeled bad cases
    for cat in evals.CATEGORIES:
        assert sum(c["category"] == cat and c["label"] == "bad" for c in r["cases"]) >= 2
    # flagged bad cases are flagged under the right category
    assert all(c["category_match"] for c in r["cases"] if c["label"] == "bad" and c["flagged"])
    # misses are listed, not hidden
    assert len(r["known_gaps"]) == r["fn"]


def test_guardrail_disclaimer_does_not_hide_a_later_causal_claim():
    assert not guardrail.check("Reports cannot show that a drug caused an event.")
    assert guardrail.check("Reports cannot show that a drug caused an event, but semaglutide causes nausea.")


def test_runs_final_findings_still_pass_guardrail():
    data = json.loads((ROOT / "runs" / "final" / "findings.json").read_text())
    for f in data["findings"]:
        assert not guardrail.check(" ".join([f["claim"], f["summary"], f["next_step"]])), f["id"]
        assert f["status"] == "CONFIRMED"


def test_check2_llm_postcheck_and_fallback():
    r = evals.check2_llm_postcheck()
    assert r["n_cases"] >= 4 and r["passed"], [c for c in r["cases"] if not c["passed"]]
    by_id = {c["id"]: c for c in r["cases"]}
    assert by_id["L1"]["source"].startswith("llm") and not by_id["L1"]["returned_template"]
    for cid in ("L2", "L3", "L4", "L5", "L6", "L7"):
        assert by_id[cid]["returned_template"] and by_id[cid]["source"].startswith("template")


def test_check3_golden_replay_offline(tmp_path):
    dash = ROOT / "dashboard.html"
    before = dash.read_bytes()
    r, events = evals.check3_golden_replay(tmp_path)
    assert r["passed"], r["checks"]
    assert r["got"]["totals"] == {"semaglutide": 72291, "tirzepatide": 121401, "liraglutide": 10710}
    assert r["got"]["finding_values"] == {"F1": 21.39, "F2": 50.76, "F3": -11.23}
    assert r["confirmed"] == "3/3" and r["api_calls"]["live"] == 0
    for agent in evals.AGENTS:
        assert r["agent_events"][agent] == {"start": True, "end": True}
    assert dash.read_bytes() == before                       # root dashboard untouched


def test_action_log_rows_have_required_fields():
    c1, c2 = evals.check1_guardrail(), evals.check2_llm_postcheck()
    c3, events = evals.check3_golden_replay()
    rows = evals.build_action_log(c1, c2, c3, events)
    assert len(rows) > len(events)
    for row in rows:
        assert {"ts", "source", "component", "action", "input_ref", "output", "status"} <= row.keys()
    assert {r["source"] for r in rows} == {"golden_replay", "eval_check_1", "eval_check_2", "eval_check_3", "evals"}
