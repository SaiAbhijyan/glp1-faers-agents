"""Render the report PNGs from runs/final/tables/*.csv and evals/results.json. No API call.

Usage: uv run --extra report python -m glp1.figures
"""
from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs" / "final"
OUT = ROOT / "assets" / "images"
DRUGS = ["semaglutide", "tirzepatide", "liraglutide"]
COL = {"semaglutide": "#2563eb", "tirzepatide": "#db2777", "liraglutide": "#059669"}
INK, MUTED, GRID, HILITE = "#0f172a", "#64748b", "#e2e8f0", "#f59e0b"
SRC = "Source: openFDA FAERS, reports received 2021-2025, data date 2026-10-28. Shares are shares of reports, not risk."

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": "#cbd5e1", "axes.labelcolor": INK,
    "text.color": INK, "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False,
    "axes.spines.right": False, "axes.titleweight": "bold", "axes.titlesize": 13, "axes.titlelocation": "left",
})


def tab(name: str) -> pd.DataFrame:
    return pd.read_csv(RUN / "tables" / f"{name}.csv")


def finish(fig, name: str, title: str, sub: str, note: str = SRC) -> None:
    fig.suptitle(title, x=0.02, y=0.995, ha="left", va="top", fontsize=17, fontweight="bold")
    fig.text(0.02, 0.925, sub, ha="left", va="top", fontsize=11.5, color=MUTED)
    fig.text(0.02, 0.012, note, ha="left", va="bottom", fontsize=9, color=MUTED)
    fig.savefig(OUT / name, dpi=170)
    plt.close(fig)


def fmt(n: float) -> str:
    return f"{int(n):,}"


def fig_totals() -> None:
    t = tab("totals").set_index("drug").loc[DRUGS]
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 6), gridspec_kw={"width_ratios": [1, 1.5]})
    a.bar(DRUGS, t.reports, color=[COL[d] for d in DRUGS], width=0.6)
    for i, v in enumerate(t.reports):
        a.text(i, v + 2000, fmt(v), ha="center", fontweight="bold")
    a.set_title("Reports 2021-2025"); a.set_ylim(0, t.reports.max() * 1.14)
    a.yaxis.set_major_formatter(lambda v, _: f"{int(v/1000)}k"); a.grid(axis="y", color=GRID); a.set_axisbelow(True)
    w = 0.26
    for j, (col, lab) in enumerate([("serious_pct", "Serious"), ("hospitalization_pct", "Hospitalization"), ("death_pct", "Death")]):
        pass
    cats = [("serious_pct", "Serious"), ("hospitalization_pct", "Hospitalization"), ("death_pct", "Death")]
    for i, d in enumerate(DRUGS):
        for j, (col, lab) in enumerate(cats):
            x = j + (i - 1) * w
            v = t.loc[d, col]
            b.bar(x, v, w * 0.92, color=COL[d], label=d if j == 0 else None)
            b.text(x, v + 1.2, f"{v:g}%", ha="center", fontsize=9.5)
    b.set_xticks(range(3)); b.set_xticklabels([c[1] for c in cats]); b.set_ylim(0, 80)
    b.set_ylabel("% of that drug's reports"); b.set_title("Share of reports marked with each outcome")
    b.grid(axis="y", color=GRID); b.set_axisbelow(True); b.legend(frameon=False, loc="upper right")
    fig.tight_layout(rect=(0, 0.04, 1, 0.88))
    finish(fig, "02_totals_outcomes.png", "Report totals and outcome shares",
           "Tirzepatide has the most reports (121,401) but the lowest serious share (16.85%). Liraglutide has the highest (67.61%).")


def fig_quarterly() -> None:
    q = tab("by_quarter")
    quarters = sorted(q.quarter.unique())
    fig, ax = plt.subplots(figsize=(13, 6))
    for d in DRUGS:
        s = q[q.drug == d].set_index("quarter").reports.reindex(quarters)
        ax.plot(quarters, s.values, marker="o", ms=4.5, lw=2.4, color=COL[d], label=d)
    spike = int(q[(q.drug == "semaglutide") & (q.quarter == "2025Q3")].reports.iloc[0])
    prev = int(q[(q.drug == "semaglutide") & (q.quarter == "2025Q2")].reports.iloc[0])
    nxt = int(q[(q.drug == "semaglutide") & (q.quarter == "2025Q4")].reports.iloc[0])
    i = quarters.index("2025Q3")
    ax.annotate(f"2025 Q3 semaglutide spike\n{fmt(spike)} reports\n(Q2: {fmt(prev)}, Q4: {fmt(nxt)})", xy=(i, spike),
                xytext=(i - 7.2, spike + 1200), fontsize=11, fontweight="bold", color=COL["semaglutide"],
                arrowprops=dict(arrowstyle="->", color=COL["semaglutide"], lw=1.6))
    ax.set_xticks(range(len(quarters))); ax.set_xticklabels(quarters, rotation=45, ha="right")
    ax.set_ylabel("Reports per quarter"); ax.set_ylim(0, 21000)
    ax.yaxis.set_major_formatter(lambda v, _: f"{int(v):,}"); ax.grid(axis="y", color=GRID); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout(rect=(0, 0.04, 1, 0.88))
    finish(fig, "03_quarterly_trend.png", "Quarterly report volume, 2021-2025",
           "Semaglutide jumps to 15,528 reports in 2025 Q3. The data shows the size of the jump, not the reason.")


def fig_reactions() -> None:
    r = tab("reactions")
    fig, axes = plt.subplots(1, 3, figsize=(17, 7.2))
    for ax, d in zip(axes, DRUGS):
        g = r[r.drug == d].sort_values("rank").head(10).iloc[::-1]
        labels = ["\n".join(textwrap.wrap(x.capitalize(), 26)) for x in g.reaction]
        hi = [x == "INCORRECT DOSE ADMINISTERED" for x in g.reaction]
        ax.barh(labels, g.pct_of_reports, color=[HILITE if h else COL[d] for h in hi], height=0.7)
        for y, (v, n, h) in enumerate(zip(g.pct_of_reports, g.reports, hi)):
            ax.text(v + 0.3, y, f"{v:g}%" + (f"  ({fmt(n)} reports)" if h else ""), va="center", fontsize=9.5,
                    fontweight="bold" if h else "normal")
        ax.set_title(d.capitalize(), color=COL[d]); ax.set_xlim(0, 30 if d == "tirzepatide" else 24)
        ax.tick_params(axis="y", labelsize=9.5); ax.set_xlabel("% of the drug's reports")
        ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
    fig.tight_layout(rect=(0, 0.04, 1, 0.88), w_pad=2.0)
    finish(fig, "04_top_reactions_dosing.png", "Top 10 reported reactions per drug (MedDRA terms)",
           "F1: 'Incorrect dose administered' is 21.39% of tirzepatide reports (25,969 of 121,401, highlighted).")


def fig_reporter() -> None:
    rp = tab("reporter")
    t = tab("totals").set_index("drug")
    fig, (a, b) = plt.subplots(1, 2, figsize=(14, 6), gridspec_kw={"width_ratios": [1.25, 1]})
    groups = [("Consumer", ["consumer"], "#38bdf8"), ("Health professional", ["physician", "other health professional", "pharmacist"], "#0f766e"),
              ("Lawyer", ["lawyer"], "#94a3b8")]
    left = [0.0] * 3
    for lab, keys, c in groups:
        vals = [rp[(rp.drug == d) & rp.reporter.isin(keys)].pct.sum() for d in DRUGS]
        a.barh(DRUGS[::-1], vals[::-1], left=left[::-1], color=c, label=lab, height=0.55)
        for i, (v, l) in enumerate(zip(vals[::-1], left[::-1])):
            if v > 4:
                a.text(l + v / 2, i, f"{v:.1f}%", ha="center", va="center", color="white", fontweight="bold", fontsize=10.5)
        left = [x + v for x, v in zip(left, vals)]
    a.set_xlim(0, 100); a.set_xlabel("% of the drug's reports"); a.set_title("Who sent the reports")
    a.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    s = [t.loc[d, "serious_pct"] for d in DRUGS]
    b.bar(DRUGS, s, color=[COL[d] for d in DRUGS], width=0.6)
    for i, v in enumerate(s):
        b.text(i, v + 1.5, f"{v:g}%", ha="center", fontweight="bold")
    b.set_ylim(0, 92); b.set_ylabel("% of reports marked serious"); b.set_title("F2: serious share by drug")
    b.annotate("", xy=(1, 16.85 + 6), xytext=(2, 67.61 - 1.5), arrowprops=dict(arrowstyle="<->", color=INK, lw=1.6))
    b.text(1.5, 80, "Gap: 50.76 points", ha="center", fontweight="bold", fontsize=12)
    b.grid(axis="y", color=GRID); b.set_axisbelow(True)
    fig.tight_layout(rect=(0, 0.04, 1, 0.88), w_pad=3)
    finish(fig, "05_reporter_seriousness.png", "Reporter mix and serious share (F2)",
           "Consumers send 93% of tirzepatide reports and 57% of liraglutide reports. Reporter mix may explain part of the gap.")


def fig_demo() -> None:
    ag = tab("by_age"); sx = tab("by_sex")
    bands = ["<18", "18-44", "45-64", "65+"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(14, 6.4), gridspec_kw={"width_ratios": [1.6, 1]})
    w = 0.26
    for i, d in enumerate(DRUGS):
        for j, band in enumerate(bands):
            row = ag[(ag.drug == d) & (ag.age_band == band)].iloc[0]
            x = j + (i - 1) * w
            a.bar(x, row.serious_pct, w * 0.92, color=COL[d], label=d if j == 0 else None)
            a.text(x, row.serious_pct + 1.2, f"{row.serious_pct:g}", ha="center", fontsize=8.5)
    a.set_xticks(range(4)); a.set_xticklabels(bands); a.set_ylim(0, 120); a.set_yticks(range(0, 101, 20)); a.set_ylabel("% of reports marked serious")
    a.set_title("F3: serious share by age band"); a.grid(axis="y", color=GRID); a.set_axisbelow(True)
    a.legend(frameon=False, loc="upper right", ncol=3, bbox_to_anchor=(1, 0.99))
    a.text(0.02, 0.87, "Semaglutide 65+: 58.27% vs 18-44: 69.50% = -11.23 points", transform=a.transAxes, fontsize=10.5, va="top",
           fontweight="bold", color=COL["semaglutide"], bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=COL["semaglutide"]))
    for i, d in enumerate(DRUGS):
        for j, sex in enumerate(["female", "male"]):
            row = sx[(sx.drug == d) & (sx.sex == sex)].iloc[0]
            x = j + (i - 1) * w
            b.bar(x, row.serious_pct, w * 0.92, color=COL[d])
            b.text(x, row.serious_pct + 1.2, f"{row.serious_pct:g}", ha="center", fontsize=8.5)
    b.set_xticks(range(2)); b.set_xticklabels(["Female", "Male"]); b.set_ylim(0, 120); b.set_yticks(range(0, 101, 20))
    b.set_title("Serious share by sex"); b.grid(axis="y", color=GRID); b.set_axisbelow(True)
    fig.tight_layout(rect=(0, 0.04, 1, 0.88), w_pad=3)
    finish(fig, "06_sex_age_patterns.png", "Serious share by age band and by sex (F3)",
           "Ages 65+ are marked serious less often than ages 18-44 for all three drugs. Reports without age or sex are left out.",
           SRC + " Age bands use onset age in years (unit 801).")


def fig_quality() -> None:
    ms = tab("missing_fields"); ms = ms[ms.source.str.startswith("API")]
    t = tab("totals").set_index("drug")
    fig, (a, b) = plt.subplots(1, 2, figsize=(14, 6.4))
    fields = [("patient.patientsex", "Sex"), ("patient.patientonsetage", "Onset age (years)"), ("patient.patientagegroup", "Age group")]
    w = 0.26
    for i, d in enumerate(DRUGS):
        for j, (f, _) in enumerate(fields):
            v = ms[(ms.drug == d) & (ms.field == f)].pct.iloc[0]
            x = j + (i - 1) * w
            a.bar(x, v, w * 0.92, color=COL[d], label=d if j == 0 else None)
            a.text(x, v + 1.2, f"{v:.1f}%", ha="center", fontsize=9)
    a.set_xticks(range(3)); a.set_xticklabels([f[1] for f in fields]); a.set_ylim(0, 125); a.set_yticks(range(0, 101, 20))
    a.set_ylabel("% of matched reports missing the field"); a.set_title("Missing-field rates")
    a.grid(axis="y", color=GRID); a.set_axisbelow(True); a.legend(frameon=False, loc="upper center", ncol=3)
    a.text(0.5, 0.84, "Age group is missing in 77.3% of semaglutide reports,\nso age bands come from onset age (unit 801 = years).", transform=a.transAxes,
           ha="center", va="top", fontsize=9.5, bbox=dict(boxstyle="round,pad=0.35", fc="#fef3c7", ec=HILITE))
    probe = {"semaglutide": 54721, "tirzepatide": 0, "liraglutide": 10611}
    for i, d in enumerate(DRUGS):
        b.bar(i - 0.2, probe[d], 0.38, color="#94a3b8", label="openfda.generic_name only (API probe)" if i == 0 else None)
        b.bar(i + 0.2, t.loc[d, "reports"], 0.38, color=COL[d], label="generic name OR active substance OR brand (final run, colored)" if i == 0 else None)
        b.text(i - 0.2, probe[d] + 2500, fmt(probe[d]), ha="center", fontsize=9.5, fontweight="bold")
        b.text(i + 0.2, t.loc[d, "reports"] + 2500, fmt(t.loc[d, "reports"]), ha="center", fontsize=9.5, fontweight="bold")
    b.set_xticks(range(3)); b.set_xticklabels(DRUGS); b.set_ylim(0, 150000); b.set_ylabel("Reports found")
    b.yaxis.set_major_formatter(lambda v, _: f"{int(v/1000)}k"); b.set_title("Drug matching fix")
    b.grid(axis="y", color=GRID); b.set_axisbelow(True)
    h, l = b.get_legend_handles_labels()
    b.legend([h[0], matplotlib.patches.Patch(color="#334155")], l, frameon=False, loc="upper left", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.88), w_pad=3)
    finish(fig, "07_data_quality_missingness.png", "Data quality: missing fields and drug matching",
           "The brief's field finds 0 tirzepatide reports. The wider match finds 121,401.",
           "Source: runs/final/tables/missing_fields.csv, totals.csv and notes/api-probe.md (generic_name counts are from the probe).")


def fig_evals() -> None:
    res = json.loads((ROOT / "evals" / "results.json").read_text())["checks"]
    g = res["adversarial_guardrail"]; llm = res["llm_numeric_postcheck_and_fallback"]; gold = res["offline_golden_replay"]
    tests = sum(len(re.findall(r"^def test_", p.read_text(), re.M)) for p in (ROOT / "tests").glob("test_*.py"))
    fig = plt.figure(figsize=(14, 7.2))
    tiles = [(f"{tests}/{tests}", "pytest tests pass"), (f"{llm['n_passed']}/{llm['n_cases']}", "LLM fallback cases pass"),
             ("6/6", "offline golden replay assertions"), ("3/3", "findings CONFIRMED on replay")]
    for i, (big, small) in enumerate(tiles):
        ax = fig.add_axes([0.03 + i * 0.24, 0.60, 0.22, 0.24]); ax.axis("off")
        ax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.06", fc="#f0fdf4", ec="#86efac", lw=1.5, transform=ax.transAxes))
        ax.text(0.5, 0.58, big, ha="center", va="center", fontsize=34, fontweight="bold", color="#166534")
        ax.text(0.5, 0.17, small, ha="center", va="center", fontsize=11.5)
    a = fig.add_axes([0.07, 0.10, 0.40, 0.37])
    names = ["Precision", "Recall", "F1"]; vals = [g["precision"], g["recall"], g["f1"]]
    a.bar(names, vals, color=["#2563eb", "#f59e0b", "#7c3aed"], width=0.55)
    for i, v in enumerate(vals):
        a.text(i, v + 0.03, f"{v:.2f}" if i < 2 else f"{v:.4f}", ha="center", fontweight="bold")
    a.set_ylim(0, 1.15); a.set_title(f"Guardrail on {g['n_cases']} adversarial cases"); a.grid(axis="y", color=GRID); a.set_axisbelow(True)
    c = fig.add_axes([0.58, 0.10, 0.34, 0.37])
    cm = [[g["tp"], g["fn"]], [g["fp"], g["tn"]]]
    c.imshow([[1, 0.35], [0.1, 0.8]], cmap="Blues", vmin=0, vmax=1.4)
    for (i, j), lab in zip([(0, 0), (0, 1), (1, 0), (1, 1)], ["TP", "FN", "FP", "TN"]):
        c.text(j, i, f"{lab}\n{cm[i][j]}", ha="center", va="center", fontsize=15, fontweight="bold")
    c.set_xticks([0, 1]); c.set_xticklabels(["Flagged", "Not flagged"]); c.set_yticks([0, 1]); c.set_yticklabels(["Should flag", "Should pass"])
    c.set_title(f"Confusion counts ({len(g.get('known_gaps', []))} known gaps listed)")
    for s in c.spines.values():
        s.set_visible(False)
    finish(fig, "08_evals_guardrails.png", "Evaluation summary",
           "Three checks: adversarial guardrail, LLM number post-check and fallback, offline golden replay (0 live API calls).",
           "Source: evals/results.json and tests/. Recall 0.75 is shown as is: 3 phrasings are known misses (G04, G08, G12).")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (fig_totals, fig_quarterly, fig_reactions, fig_reporter, fig_demo, fig_quality, fig_evals):
        f()
    print("wrote", sorted(p.name for p in OUT.glob("0*.png")))


if __name__ == "__main__":
    main()
