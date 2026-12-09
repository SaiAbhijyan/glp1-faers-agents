"""VALIDATE agent: re-derive each number with separate API queries, apply guardrail rules."""
from __future__ import annotations

from .. import guardrail, llm
from ..api import OpenFDA
from ..models import AnalyzeOutput, Finding, ValidateOutput

AGENT = "validate"
TOLERANCE = 0.02  # 2% relative

LIMITS = [
    "FAERS counts reports, not patients. There is no exposure data (no prescription counts), so these are shares of reports, not rates or risks.",
    "A report does not show that the drug caused the event. Reports are unverified (openFDA disclaimer).",
    "Reporting is voluntary and uneven: media attention, lawsuits, manufacturer programs and consumer reporting change the counts.",
    "Drug matching: the brief's field openfda.generic_name finds 0 tirzepatide reports and misses most Wegovy reports. We match on generic name OR active substance OR brand name.",
    "A report can name more than one of the three drugs; it then counts for each one.",
    "The liraglutide group includes the insulin degludec + liraglutide combination product.",
    "receivedate is the date of the first version of a report; openFDA serves only the latest version.",
    "Age is missing in about a third of reports or more, and sex in 6-18%; splits by age or sex use only reports that have the field.",
    "The record sample (up to 999 reports per drug per year) is the first page the API returns, not a random sample. We use it only for data-quality checks and extrapolate nothing.",
    "Duplicate cases sent by different sources cannot be reliably found with these fields.",
]


def status_for(rel_diffs: list[float], guard_hits: list) -> str:
    if guard_hits:
        return "REJECTED"
    if all(d <= TOLERANCE for d in rel_diffs):
        return "CONFIRMED"
    return "ADJUSTED"


def apply_value_rule(rule: str, parts: dict[str, float]) -> float:
    if rule.startswith("part:"):
        return parts[rule[5:]]
    if rule == "range":
        return round(max(parts.values()) - min(parts.values()), 2)
    if rule.startswith("diff:"):
        _, a, b = rule.split(":", 2)
        return round(parts[a] - parts[b], 2)
    raise ValueError(rule)


class ValidateAgent:
    def __init__(self, api: OpenFDA | None, audit=None):
        self.api = api
        self.audit = audit

    def check_finding(self, f: Finding) -> Finding:
        text = " ".join([f.claim, f.summary, f.next_step])
        hits = guardrail.check(text)
        checks, diffs, new_parts = [], [], dict(f.parts)
        for key, q in (f.evidence.get("checks") or {}).items():
            if self.api is None:
                break
            num = self.api.total(q["numerator"], f"{f.id} re-derive {key} numerator", AGENT)
            den = self.api.total(q["denominator"], f"{f.id} re-derive {key} denominator", AGENT)
            api_val = round(100.0 * num / den, 2) if den else 0.0
            table_val = f.parts[key]
            rel = abs(api_val - table_val) / abs(table_val) if table_val else (0.0 if api_val == 0 else 1.0)
            diffs.append(rel)
            new_parts[key] = api_val
            checks.append({"part": key, "table_value": table_val, "api_value": api_val,
                           "api_numerator": num, "api_denominator": den, "relative_diff": round(rel, 4),
                           "numerator_query": q["numerator"], "denominator_query": q["denominator"]})
        f.status = status_for(diffs, hits)
        note = ""
        if f.status == "ADJUSTED":
            old = f.value
            f.parts = new_parts
            f.value = apply_value_rule(f.evidence["value_rule"], new_parts)
            note = f"Re-derived value differs by more than {TOLERANCE:.0%}; value changed from {old} to {f.value} (API value used)."
        elif f.status == "REJECTED":
            note = "Rejected by guardrail rules: " + "; ".join(f"{h['category']} ('{h['match']}')" for h in hits)
        opinion = llm.second_opinion(text)
        if self.audit:
            self.audit.log("llm_step", agent=AGENT, step="guardrail_second_opinion", finding=f.id,
                           enabled=opinion is not None, opinion=opinion, **llm.LAST)
        f.validation = {"checks": checks, "guardrail_hits": hits, "note": note, "llm_second_opinion": opinion,
                        "llm_meta": dict(llm.LAST), "tolerance": TOLERANCE}
        return f

    def run(self, a: AnalyzeOutput) -> ValidateOutput:
        return ValidateOutput(findings=[self.check_finding(f) for f in a.findings], limits=LIMITS)
