"""ANALYZE agent: exactly 3 findings. Code computes numbers; templates (or optional LLM) write wording."""
from __future__ import annotations

from .. import llm
from ..audit import Audit
from ..config import age_filter, base_search
from ..models import AnalyzeOutput, Finding, ProcessOutput

AGENT = "analyze"
DOSE_TERM = "INCORRECT DOSE ADMINISTERED"
DENOM_EXTRA = "_exists_:safetyreportid"  # same set as the table, different query shape


def _check(num_extra: list[str], drug: str, den_extra: list[str] | None = None) -> dict:
    return {"numerator": base_search(drug, *num_extra),
            "denominator": base_search(drug, *(den_extra or [DENOM_EXTRA]))}


def _rows(table: list[dict], **match) -> list[dict]:
    return [r for r in table if all(r.get(k) == v for k, v in match.items())]


class AnalyzeAgent:
    def __init__(self, audit: Audit):
        self.audit = audit

    def _wording(self, f: Finding) -> Finding:
        facts = f"{f.claim} | numbers: {f.parts}"
        text, src = llm.rewrite_summary(f.summary, facts)
        f.summary, f.summary_source = text, src
        self.audit.log("llm_step", agent=AGENT, step="summary_rewrite", finding=f.id, source=src, **llm.LAST)
        return f

    def run(self, p: ProcessOutput) -> AnalyzeOutput:
        t = p.tables
        tot = {r["drug"]: r for r in t["totals"]}

        # Finding 1: dosing-error term share for tirzepatide vs others
        rx = {r["drug"]: r for r in t["reactions"] if r["reaction"] == DOSE_TERM}
        parts1 = {f"{d}_pct": rx[d]["pct_of_reports"] for d in rx}
        tz = parts1.get("tirzepatide_pct", 0.0)
        others = ", ".join(f"{d} {v}%" for d, v in
                           ((k.replace("_pct", ""), v) for k, v in parts1.items()) if d != "tirzepatide")
        others = others or "not in the top 25 terms for the other two drugs"
        f1 = Finding(
            id="F1", title="Dosing-error reports stand out for tirzepatide",
            claim=f"'{DOSE_TERM.lower()}' appears in {tz}% of tirzepatide reports ({rx.get('tirzepatide', {}).get('reports', 0):,} of {tot['tirzepatide']['reports']:,}); other drugs: {others}.",
            value=tz, unit="% of reports", parts=parts1,
            evidence={"table": "tables/reactions.csv", "rows": list(rx.values()),
                      "tirzepatide_top5": _rows(t["reactions"], drug="tirzepatide")[:5],
                      "value_rule": "part:tirzepatide_pct",
                      "checks": {k: _check([f'patient.reaction.reactionmeddrapt.exact:"{DOSE_TERM}"'],
                                           k.replace("_pct", "")) for k in parts1}},
            summary=(f"About {round(tz)} in 100 tirzepatide reports list an incorrect dose. "
                     "This is a dosing or device-use signal, not a clinical reaction, and it is worth a review."),
            next_step="Review a sample of these reports by product (pen type, dose step) and reporter type "
                      "to see if dosing instructions or the device need attention.")

        # Finding 2: serious share differs widely across drugs
        parts2 = {f"{d}_serious_pct": r["serious_pct"] for d, r in tot.items()}
        hi = max(tot.values(), key=lambda r: r["serious_pct"])
        lo = min(tot.values(), key=lambda r: r["serious_pct"])
        cons = {r["drug"]: r["pct"] for r in t["reporter"] if r["reporter"] == "consumer"}
        f2 = Finding(
            id="F2", title="The share of serious reports differs a lot by drug",
            claim=(f"The share of reports marked serious ranges from {lo['serious_pct']}% ({lo['drug']}) "
                   f"to {hi['serious_pct']}% ({hi['drug']}), a gap of {round(hi['serious_pct'] - lo['serious_pct'], 2)} points."),
            value=round(hi["serious_pct"] - lo["serious_pct"], 2), unit="percentage points", parts=parts2,
            evidence={"table": "tables/totals.csv", "rows": t["totals"], "consumer_reporter_pct": cons,
                      "value_rule": "range",
                      "checks": {k: _check(["serious:1"], k.replace("_serious_pct", "")) for k in parts2}},
            summary=(f"{hi['drug'].capitalize()} reports are marked serious {hi['serious_pct']}% of the time, "
                     f"against {lo['serious_pct']}% for {lo['drug']}. Consumers file "
                     f"{cons.get(lo['drug'], 0)}% of {lo['drug']} reports and {cons.get(hi['drug'], 0)}% of "
                     f"{hi['drug']} reports, so the gap may reflect who reports, not the drugs."),
            next_step="Split the serious share by reporter type (consumer vs health professional) "
                      "before any drug-to-drug comparison.")

        # Finding 3: age band (65+ vs 18-44) serious share, largest gap
        age = {(r["drug"], r["age_band"]): r for r in t["by_age"]}
        gaps = {d: round(age[(d, "65+")]["serious_pct"] - age[(d, "18-44")]["serious_pct"], 2) for d in tot}
        dmax = max(gaps, key=lambda d: abs(gaps[d]))
        a, b = age[(dmax, "65+")]["serious_pct"], age[(dmax, "18-44")]["serious_pct"]
        same_dir = all(g > 0 for g in gaps.values()) or all(g < 0 for g in gaps.values())
        word = "higher" if gaps[dmax] > 0 else "lower"
        k65, k18 = f"{dmax}_65+_serious_pct", f"{dmax}_18-44_serious_pct"
        f3 = Finding(
            id="F3", title="Serious share by age band differs (65+ vs 18-44)",
            claim=(f"For {dmax}, {a}% of reports for ages 65+ are marked serious vs {b}% for ages 18-44 "
                   f"({gaps[dmax]:+} points). Gaps for all drugs: "
                   + ", ".join(f"{d} {g:+}" for d, g in gaps.items()) + "."),
            value=gaps[dmax], unit="percentage points (65+ minus 18-44)", parts={k65: a, k18: b},
            evidence={"table": "tables/by_age.csv", "rows": t["by_age"], "gaps_pp": gaps,
                      "value_rule": f"diff:{k65}:{k18}",
                      "checks": {k65: _check([age_filter("65+"), "serious:1"], dmax, [age_filter("65+")]),
                                 k18: _check([age_filter("18-44"), "serious:1"], dmax, [age_filter("18-44")])}},
            summary=(f"Reports for people aged 65+ are marked serious {word} than for ages 18-44 "
                     f"({a}% vs {b}% for {dmax})"
                     + ("; the direction is the same for all three drugs." if same_dir else ".")
                     + " This is a pattern in who gets reported, not a measure of risk by age."),
            next_step="Check whether the age gap holds after a split by reporter type and by reaction, "
                      "then review the serious 65+ reports by reaction term.")

        findings = [self._wording(f) for f in (f1, f2, f3)]
        most = max(tot.values(), key=lambda r: r["reports"])
        headline = (f"From 2021 to 2025, {most['drug']} has the most FAERS reports ({most['reports']:,}). "
                    f"The share marked serious ranges from {lo['serious_pct']}% ({lo['drug']}) to "
                    f"{hi['serious_pct']}% ({hi['drug']}), and reports for ages 65+ are marked serious "
                    f"{'more' if gaps[dmax] > 0 else 'less'} often than for 18-44"
                    + (" for all three drugs." if same_dir else f" (largest gap: {dmax}).")
                    + " These are reporting signals to review, not risk rates.")
        self.audit.log("findings_built", agent=AGENT, ids=[f.id for f in findings])
        return AnalyzeOutput(findings=findings, headline=headline)
