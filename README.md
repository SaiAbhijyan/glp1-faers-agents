# GLP-1 adverse event reports: a multi-agent pipeline (openFDA FAERS)

**[Live Interactive Dashboard & Q&A Bot](https://glp-1-adverse-event-reports-semaglutide-o25g.pages.grok.bot/)** | [Full report](MASTER_REPORT.md) | [Standalone chat](chat.html) | [Dashboard](dashboard.html) | [Build decisions](build-decisions/README.md) | [14 diagrams](#architecture--decision-diagrams-14-diagrams)

**Summary report.** The full deep dive is in [MASTER_REPORT.md](MASTER_REPORT.md).

**Question:** How do reported adverse events compare across semaglutide, tirzepatide and liraglutide (2021-2025), and do the patterns differ by sex or age group?

**Answer:** Tirzepatide has the most reports (121,401). The serious share runs from 16.85% (tirzepatide) to 67.61% (liraglutide). For all three drugs, reports for ages 65+ are marked serious less often than reports for ages 18-44. All 3 findings are CONFIRMED by separate API queries. These are signals in reports. They are not risk rates, and they do not show cause.

> **Important data finding.** The field in the brief, `patient.drug.openfda.generic_name`, returns **0 reports for tirzepatide** and misses most Wegovy reports. The pipeline matches a drug on **generic name OR active substance OR brand name**. See [MASTER_REPORT.md section 2](MASTER_REPORT.md#2-data-acquisition-api-probe-rate-limits-and-offline-strategy).

Data: openFDA Drug Adverse Event API, receive dates 2021-01-01 to 2025-12-31, data date 2026-10-28. FAERS counts reports, not patients.

**Drugs and brand names in this dataset**

| generic drug | brand names included |
|---|---|
| Semaglutide | Ozempic / Wegovy / Rybelsus |
| Tirzepatide | Mounjaro / Zepbound |
| Liraglutide | Victoza / Saxenda (plus the insulin degludec + liraglutide / Xultophy combo, tagged separately) |

All brand names are rolled up into their 3 generic drug totals, so reports with a blank `openfda.generic_name` are not missed. The summary tables do not split counts by individual brand. Ask the Q&A bot "What brands are included?" for the cited breakdown.

---

## 1. Architecture

<table><tr>
<td width="56%" valign="top"><img src="assets/images/01_architecture.png" alt="Multi-agent architecture" width="100%"/></td>
<td width="44%" valign="top">

<ul>
<li>A plain-Python <b>supervisor</b> runs 4 agents in a fixed order: Gather, Process, Analyze, Validate.</li>
<li><b>Code decides every number</b> and the final guardrail. The optional LLM only rewrites words.</li>
<li>Typed hand-offs (pydantic) and an append-only <code>audit.jsonl</code> (108 events).</li>
<li>Details: <a href="MASTER_REPORT.md#3-multi-agent-architecture-and-deterministic-vs-llm-boundaries">section 3</a>, <a href="build-decisions/README.md">build-decisions/</a>.</li>
</ul>

</td>
</tr></table>

## 2. Totals and outcomes

<table><tr>
<td width="56%" valign="top"><img src="assets/images/02_totals_outcomes.png" alt="Report totals and outcome shares" width="100%"/></td>
<td width="44%" valign="top">

<ul>
<li>Reports: semaglutide <b>72,291</b>, tirzepatide <b>121,401</b>, liraglutide <b>10,710</b>.</li>
<li>Serious: 52.65% / 16.85% / 67.61%.</li>
<li>Hospitalization: 21.14% / 6.17% / 30.64%. Death: 1.8% / 0.55% / 4.44%.</li>
<li>Shares of reports, not risks. Source: <code>runs/final/tables/totals.csv</code>.</li>
</ul>

</td>
</tr></table>

## 3. Quarterly trend

<table><tr>
<td width="56%" valign="top"><img src="assets/images/03_quarterly_trend.png" alt="Quarterly report volume" width="100%"/></td>
<td width="44%" valign="top">

<ul>
<li>Semaglutide jumps to <b>15,528</b> reports in 2025 Q3 (Q2: 3,826; Q4: 4,294).</li>
<li>Tirzepatide grows each year, to 17,812 in 2025 Q3.</li>
<li>The data shows the size of the spike, not the reason.</li>
<li>Source: <code>runs/final/tables/by_quarter.csv</code>.</li>
</ul>

</td>
</tr></table>

## 4. F1: dosing errors in tirzepatide reports

<table><tr>
<td width="56%" valign="top"><img src="assets/images/04_top_reactions_dosing.png" alt="Top reactions per drug" width="100%"/></td>
<td width="44%" valign="top">

<ul>
<li>"Incorrect dose administered" is <b>21.39%</b> of tirzepatide reports (25,969 of 121,401).</li>
<li>Other drugs: nausea is rank 1 (14.55% semaglutide, 11.07% liraglutide).</li>
<li>Status: CONFIRMED. A dosing-error report does not show cause.</li>
<li>Next step: review by pen type, dose step and reporter type.</li>
</ul>

</td>
</tr></table>

## 5. F2: serious share and reporter mix

<table><tr>
<td width="56%" valign="top"><img src="assets/images/05_reporter_seriousness.png" alt="Reporter mix and serious share" width="100%"/></td>
<td width="44%" valign="top">

<ul>
<li>Serious share: liraglutide <b>67.61%</b>, tirzepatide <b>16.85%</b>. Gap: <b>50.76 points</b>.</li>
<li>Consumers send 92.73% of tirzepatide reports and 56.93% of liraglutide reports.</li>
<li>Reporter mix may explain part of the gap.</li>
<li>Status: CONFIRMED (diff 0.00%).</li>
</ul>

</td>
</tr></table>

## 6. F3: age and sex patterns

<table><tr>
<td width="56%" valign="top"><img src="assets/images/06_sex_age_patterns.png" alt="Serious share by age band and sex" width="100%"/></td>
<td width="44%" valign="top">

<ul>
<li>Semaglutide: 65+ is <b>58.27%</b> serious, 18-44 is <b>69.50%</b> (-11.23 points).</li>
<li>Same direction: tirzepatide -2.76, liraglutide -4.6 points.</li>
<li>Male reports are serious more often than female reports for all three drugs.</li>
<li>Status: CONFIRMED (diff 0.05% and 0.03%).</li>
</ul>

</td>
</tr></table>

## 7. Data quality and drug matching

<table><tr>
<td width="56%" valign="top"><img src="assets/images/07_data_quality_missingness.png" alt="Missing fields and drug matching" width="100%"/></td>
<td width="44%" valign="top">

<ul>
<li><code>patientagegroup</code> is missing in up to 77.34% of reports, so age bands use <code>patientonsetage</code> (unit 801, years).</li>
<li><code>openfda.generic_name</code> finds 0 tirzepatide reports. The wider match finds 121,401.</li>
<li>Sex is missing in 6.36% to 18.2% of reports.</li>
<li>Source: <code>runs/final/tables/missing_fields.csv</code>, <a href="notes/api-probe.md">notes/api-probe.md</a>.</li>
</ul>

</td>
</tr></table>

## 8. Evaluations

<table><tr>
<td width="56%" valign="top"><img src="assets/images/08_evals_guardrails.png" alt="Evaluation summary" width="100%"/></td>
<td width="44%" valign="top">

<ul>
<li>14 of 14 tests pass. 6 of 6 offline golden-replay assertions pass (0 live calls).</li>
<li>Guardrail on 20 adversarial cases: precision <b>1.00</b>, recall <b>0.75</b>, F1 <b>0.8571</b>. Three known misses are listed.</li>
<li>LLM number post-check and fallback: 9 of 9 cases pass.</li>
<li>Details: <a href="evals/report.md">evals/report.md</a>.</li>
</ul>

</td>
</tr></table>

---

## Architecture & Decision Diagrams (14 diagrams)

All 14 Mermaid diagrams from [build-decisions/](build-decisions/README.md) are rendered as PNGs in [assets/images/diagrams/](assets/images/diagrams/) (sources in [assets/diagrams/build-decisions/](assets/diagrams/build-decisions/)). Each one has a full explanation next to it in the [MASTER_REPORT.md](MASTER_REPORT.md). With the 8 data images, the report has 22 visuals.

| # | Diagram | What it shows | Explanation in MASTER_REPORT | Source |
|---|---|---|---|---|
| D01 | [End-to-end system flow](assets/images/diagrams/d01_end_to_end_system_flow.png) | Supervisor, 4 agents, API, cache, optional LLM, audit log | [section](MASTER_REPORT.md#33-architecture-and-decision-diagrams) | [build-decisions/01-high-level-architecture.md](build-decisions/01-high-level-architecture.md) |
| D02 | [Handoffs and shared state](assets/images/diagrams/d02_handoffs_and_shared_state.png) | Typed pydantic handoffs; run folder and audit log are the only shared state | [section](MASTER_REPORT.md#33-architecture-and-decision-diagrams) | [build-decisions/01-high-level-architecture.md](build-decisions/01-high-level-architecture.md) |
| D03 | [Plain pipeline vs workflow engine](assets/images/diagrams/d03_plain_pipeline_vs_workflow_engine.png) | What we built vs when a graph or durable engine is needed | [section](MASTER_REPORT.md#33-architecture-and-decision-diagrams) | [build-decisions/01-high-level-architecture.md](build-decisions/01-high-level-architecture.md) |
| D04 | [Supervisor internal flow](assets/images/diagrams/d04_supervisor_internal_flow.png) | Args, cache choice, step(), fail-fast, outputs | [section](MASTER_REPORT.md#341-supervisor) | [build-decisions/02-agents-and-functions.md](build-decisions/02-agents-and-functions.md) |
| D05 | [Gather internal flow](assets/images/diagrams/d05_gather_internal_flow.png) | 72-call query plan, cache/offline/retry client | [section](MASTER_REPORT.md#342-gather-agent) | [build-decisions/02-agents-and-functions.md](build-decisions/02-agents-and-functions.md) |
| D06 | [Process internal flow](assets/images/diagrams/d06_process_internal_flow.png) | Tables from counts, sample cleaning, dedupe | [section](MASTER_REPORT.md#343-process-agent) | [build-decisions/02-agents-and-functions.md](build-decisions/02-agents-and-functions.md) |
| D07 | [Analyze internal flow](assets/images/diagrams/d07_analyze_internal_flow.png) | F1, F2, F3 in code; LLM wording with 5 fallbacks | [section](MASTER_REPORT.md#344-analyze-agent) | [build-decisions/02-agents-and-functions.md](build-decisions/02-agents-and-functions.md) |
| D08 | [Validate internal flow](assets/images/diagrams/d08_validate_internal_flow.png) | Guardrail, API re-derive, 2% tolerance, CONFIRMED / ADJUSTED / REJECTED | [section](MASTER_REPORT.md#345-validate-agent) | [build-decisions/02-agents-and-functions.md](build-decisions/02-agents-and-functions.md) |
| D09 | [Dashboard renderer flow](assets/images/diagrams/d09_dashboard_internal_flow.png) | 3 charts, single-file HTML, report.md | [section](MASTER_REPORT.md#346-dashboard-renderer) | [build-decisions/02-agents-and-functions.md](build-decisions/02-agents-and-functions.md) |
| D10 | [Roadmap overview V1 to V5](assets/images/diagrams/d10_roadmap_overview.png) | Five stages and their triggers | [section](MASTER_REPORT.md#84-production-roadmap-diagrams) | [build-decisions/03-scope-and-future-features.md](build-decisions/03-scope-and-future-features.md) |
| D11 | [Cyclic agent loops](assets/images/diagrams/d11_cyclic_agent_loops.png) | REJECTED goes back to Analyze with a retry budget, then human review | [section](MASTER_REPORT.md#84-production-roadmap-diagrams) | [build-decisions/03-scope-and-future-features.md](build-decisions/03-scope-and-future-features.md) |
| D12 | [Durable distributed execution](assets/images/diagrams/d12_distributed_execution.png) | Per-drug fan-out, checkpoints, shared rate-limit token bucket | [section](MASTER_REPORT.md#84-production-roadmap-diagrams) | [build-decisions/03-scope-and-future-features.md](build-decisions/03-scope-and-future-features.md) |
| D13 | [Full-population record processing](assets/images/diagrams/d13_full_population_processing.png) | Bulk FAERS to DuckDB/Parquet for per-entry checks and random sample | [section](MASTER_REPORT.md#84-production-roadmap-diagrams) | [build-decisions/03-scope-and-future-features.md](build-decisions/03-scope-and-future-features.md) |
| D14 | [Continuous monitoring and drift alerts](assets/images/diagrams/d14_continuous_monitoring.png) | Quarterly refresh, spike and regression checks, alert | [section](MASTER_REPORT.md#84-production-roadmap-diagrams) | [build-decisions/03-scope-and-future-features.md](build-decisions/03-scope-and-future-features.md) |

Function-level action maps for each agent are in [MASTER_REPORT.md section 3.4](MASTER_REPORT.md#34-agent-internals-and-function-level-action-maps). The high-level action map is in [section 3.3](MASTER_REPORT.md#high-level-action-map).

## Ask the data (Q&A bot)

**Live, public, no account needed: [Live Interactive Dashboard & Q&A Bot](https://glp-1-adverse-event-reports-semaglutide-o25g.pages.grok.bot/).** [dashboard.html](dashboard.html) has an "Ask the data" box with 10 quick questions. For a separate chat space, open the standalone chat: [chat.html](chat.html) (copy in [runs/final/chat.html](runs/final/chat.html)). It keeps a multi-turn thread, shows an in-scope or out-of-scope badge on each reply, and lists the sources.

- The bot is rule-based. It uses no model, no key and no network.
- Every answer lists its sources: the file, the table, or the openFDA validation query.
- If the data cannot answer (advice, cause, incidence or risk rates, prices, other drugs, years outside 2021-2025), it shows the closest verified facts. Then it says: "Sorry, the information asked is out of scope for this dataset."
- Code: `src/glp1/qa.py`, `qa_engine.js`, `qa_ui.js`.

## Quickstart

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/). No API key is needed.

```bash
uv sync                                          # make the project venv (.venv)
uv run python -m glp1.run                        # live run: calls openFDA, caches every response
uv run python -m glp1.run --offline              # replay the cache: 0 API calls, same numbers
uv run pytest -q                                 # unit tests and eval tests (no network)
uv run python -m glp1.evals                      # 3 agent evals; rewrites the files in evals/
uv run python -m glp1.rerender                   # re-render dashboards from runs/final, no API call
uv run --extra report python -m glp1.figures     # re-render the 7 chart PNGs in assets/images/
open dashboard.html                              # dashboard with the Q&A bot
```

Diagram `01_architecture.png` comes from `assets/diagrams/01_architecture.mmd` (Mermaid CLI). The 14 decision diagrams `d01` to `d14` come from `assets/diagrams/build-decisions/*.mmd` (same Mermaid blocks as `build-decisions/*.md`, rendered with `mmdc -b white -s 2`).

### Optional LLM wording step

By default every summary comes from a template that code fills with the computed numbers. To let an LLM rewrite the wording, set an OpenAI-compatible endpoint:

```bash
export LLM_BASE_URL=https://router.huggingface.co/v1     # default
export LLM_MODEL=meta-llama/Llama-3.3-70B-Instruct       # default
export LLM_API_KEY=...                                   # or HF_TOKEN; put it in .env, never in git
```

The LLM never makes a number. Code checks the rewrite for new numbers and guardrail hits. If a check fails, the template stays and the reason is logged. `LLM_DISABLE=1` turns the step off. The code rules always make the final decision.

## Where to look

| what | where |
|---|---|
| Full report with all images and details | [MASTER_REPORT.md](MASTER_REPORT.md) |
| Dashboard (open offline) | [dashboard.html](dashboard.html) |
| Live Interactive Dashboard & Q&A Bot | [public link](https://glp-1-adverse-event-reports-semaglutide-o25g.pages.grok.bot/) |
| Standalone Q&A chat | [chat.html](chat.html) |
| Final run outputs, tables, audit log | [runs/final/](runs/final/) |
| Evals and agent action log | [evals/](evals/) |
| Build decisions, diagrams, roadmap | [build-decisions/](build-decisions/README.md) |
| Data source, cache files, table columns | [data/README.md](data/README.md) |
| API probe with exact URLs | [notes/api-probe.md](notes/api-probe.md) |
| Earlier README versions | [readme-history/](readme-history/README.md) |

## Layout

```
src/glp1/  config.py api.py audit.py models.py guardrail.py llm.py evals.py dashboard.py run.py
src/glp1/  qa.py qa_engine.js qa_ui.js rerender.py figures.py
src/glp1/agents/  gather.py process.py analyze.py validate.py
tests/     test_pipeline.py test_evals.py
assets/    images/ (8 report PNGs), images/diagrams/ (14 diagram PNGs), diagrams/ (Mermaid sources)
evals/     results.json report.md agent_actions_audit.jsonl
runs/final/  tables/ findings.json report.md audit.jsonl dashboard.html
notes/  build-decisions/  readme-history/  data/
```

Disclaimer (openFDA): do not rely on openFDA to make decisions about medical care. The data is not validated.
