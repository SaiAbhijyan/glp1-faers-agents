# GLP-1 adverse event reports: a multi-agent pipeline (openFDA FAERS)

**Question:** How do reported adverse events compare across semaglutide, tirzepatide and liraglutide (2021-2025), and do the patterns differ by sex or age group?

The pipeline has a supervisor and four agents (gather, process, analyze, validate). It writes 3 validated findings, a report, an audit log and one HTML dashboard that opens offline.

> **Important data finding.** The field in the brief, `patient.drug.openfda.generic_name`, returns **0 reports for tirzepatide**. The `openfda` block is empty on MOUNJARO and ZEPBOUND drug entries. The same field also misses most WEGOVY reports, because openFDA stores semaglutide as `"ORAL SEMAGLUTIDE"` and does not annotate Wegovy entries. This pipeline matches a drug on **generic name OR active substance OR brand name**. See `notes/api-probe.md` for the probe, with the exact query URL for each number.

## How to run

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/). No API key is needed.

```bash
uv sync                                  # make the project venv (.venv)
uv run python -m glp1.run                # live run: calls openFDA, caches every response
uv run python -m glp1.run --offline      # replay the cache: 0 API calls, same numbers
uv run pytest -q                         # unit tests and eval tests (no network)
uv run python -m glp1.evals              # 3 agent evals; rewrites the files in evals/
open dashboard.html                      # latest dashboard (also in runs/<run_id>/)
```

**Data:** see [data/README.md](data/README.md) for the source, the cache files, the table columns and the missing-field rates. A fresh clone can run `uv run python -m glp1.run --offline` with no network. It uses the small committed cache `data/cache_counts/` (about 1 MB) and gives the same 3 findings, but skips the large record sample.

Options: `--sample-limit N` sets the record sample size per drug per year (max 999). `--cache-dir PATH` lets you point the run at a folder of cached JSON (for example, files that were given to you).

Outputs per run, in `runs/<run_id>/`:
- `audit.jsonl`: every agent start and end, and every API call (URL, sha256, status, live or cache)
- `findings.json`: the 3 findings with evidence and validation detail
- `report.md`: the final report
- `dashboard.html`: the executive dashboard
- `tables/*.csv|parquet`: clean tables (totals, by_quarter, by_sex, by_age, reactions, reactions_by_sex, reporter, missing_fields, sample_quality, sample_reports)

The raw cache is in `data/raw/<sha256>.json.gz`, plus `data/raw/manifest.jsonl` (url, params, status, time, sha256). `data/raw` is not committed because it is large (about 90 MB). `data/cache_counts/` (about 1 MB) is committed. The final run's outputs and clean tables are committed in `runs/final/`.

### Optional LLM wording step

By default every summary comes from a template that code fills with the computed numbers. To let an LLM rewrite the wording, set an OpenAI-compatible endpoint:

```bash
# any OpenAI-compatible provider: Hugging Face router, local Ollama, others
export LLM_BASE_URL=https://router.huggingface.co/v1     # default
export LLM_MODEL=meta-llama/Llama-3.3-70B-Instruct       # default
export LLM_API_KEY=...                                   # or HF_TOKEN; put it in .env, never in git
# local, no key: LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=qwen2.5:3b-instruct LLM_API_KEY=ollama
```

The LLM never makes a number. After a rewrite, code checks that the text has no new numbers and that it passes the guardrail. If a check fails, or the call fails (no credits, timeout), the template is kept and the reason is logged. `LLM_DISABLE=1` turns the step off. An optional second-opinion model (`LLM_GUARD_MODEL`, default `openai/gpt-oss-safeguard-20b`) gives an advisory PASS/FAIL. The code rules always make the final decision.

## Results (final run `runs/final/`, data date 2026-10-28)

**Headline:** From 2021 to 2025, tirzepatide has the most FAERS reports (121,401). The share marked serious ranges from 16.85% (tirzepatide) to 67.61% (liraglutide), and reports for ages 65+ are marked serious less often than for 18-44 for all three drugs. These are reporting signals to review, not risk rates.

| id | finding | key number | status |
|---|---|---|---|
| F1 | 'incorrect dose administered' appears in 21.39% of tirzepatide reports (25,969 of 121,401); other drugs: not in the top 25 terms for the other two drugs. | 21.39 % of reports | CONFIRMED |
| F2 | The share of reports marked serious ranges from 16.85% (tirzepatide) to 67.61% (liraglutide), a gap of 50.76 points. | 50.76 percentage points | CONFIRMED |
| F3 | For semaglutide, 58.27% of reports for ages 65+ are marked serious vs 69.5% for ages 18-44 (-11.23 points). Gaps for all drugs: semaglutide -11.23, tirzepatide -2.76, liraglutide -4.6. | -11.23 percentage points (65+ minus 18-44) | CONFIRMED |

In the final run, `meta-llama/Llama-3.3-70B-Instruct` (Hugging Face router) wrote the summaries, and `openai/gpt-oss-safeguard-20b` gave the advisory second opinion (all PASS). The code rules made the final decision. Model names, latency and token counts are in `runs/final/audit.jsonl` (`llm_step` events). An `--offline` run with no key gives the same numbers and statuses, with template summaries.

![dashboard](docs/dashboard.png)

## Architecture

```mermaid
flowchart TB
  SUP["SUPERVISOR (plain Python)<br/>glp1/run.py<br/>runs agents in order, writes audit log"]
  API[("openFDA API<br/>api.fda.gov/drug/event.json")]
  CACHE[("data/raw/*.json.gz<br/>+ manifest.jsonl")]
  G["GATHER agent (code)<br/>count queries + record sample<br/>throttle 4 req/s, retry 429/5xx, limit 999"]
  P["PROCESS agent (code)<br/>normalize brand to generic, clean sex/age,<br/>drop incomplete, dedupe safetyreportid,<br/>missing-field counts"]
  A["ANALYZE agent<br/>code: computes 3 findings<br/>template or optional LLM: wording only"]
  V["VALIDATE agent<br/>code: re-derives each number with separate queries<br/>code: guardrail rules (final)<br/>optional LLM: advisory second opinion"]
  OUT[("runs/run_id/<br/>tables/, findings.json, report.md,<br/>dashboard.html, audit.jsonl")]
  LLM[["LLM (optional, OpenAI-compatible)<br/>HF router / Ollama"]]

  SUP --> G --> P --> A --> V --> OUT
  G -- "HTTP GET (count + search)" --> API
  G <--> CACHE
  V -- "HTTP GET (direct search totals)" --> API
  V <--> CACHE
  G -- "GatherOutput: counts + sample sha list" --> P
  P -- "ProcessOutput: tables + missing fields" --> A
  A -- "AnalyzeOutput: 3 findings + headline" --> V
  A -.-> LLM
  V -.-> LLM
  P -- "CSV + parquet" --> OUT
  SUP -- "audit.jsonl (every step + API call)" --> OUT
```

Solid lines are plain code. Dotted lines are the optional LLM calls. All data passed between agents uses typed pydantic models (`glp1/models.py`).

## Design decisions

1. **Drug matching.** A report matches a drug if any drug entry matches the generic name, the active substance (`patient.drug.activesubstance.activesubstancename`), or a brand: semaglutide OZEMPIC/WEGOVY/RYBELSUS, tirzepatide MOUNJARO/ZEPBOUND, liraglutide VICTOZA/SAXENDA. The insulin degludec + liraglutide combination product stays in the liraglutide group, and the process agent tags it. Date window: `receivedate:[20210101 TO 20251231]`.
2. **Tables come from the count endpoint.** The full sets are large (about 72k semaglutide and 121k tirzepatide reports). A full raw pull takes about 206 calls and about 6 GB. Count queries give exact totals in about 60 calls. Splits by sex and age band are search filters plus `count=serious`.
3. **Record sample for record-level work.** For each drug and year, the pipeline pulls one page (up to 999 reports, 15 calls) for data-quality work: brand-to-generic normalization, a per-entry suspect-drug check, sex and age cleaning, dedupe, and missing-field counts. It is the first page the API returns, not a random sample. We extrapolate nothing from it.
4. **Age bands** come from `patientonsetage` with unit 801 (years): <18, 18-44, 45-64, 65+. The `patientagegroup` field is missing in about 77% of semaglutide reports, so we do not use it.
5. **Dedupe.** openFDA serves only the latest version of each report, so we dedupe on `safetyreportid` and keep the highest version. `duplicate=1` means "earlier versions exist", so we do not drop on it.
6. **Validation is independent.** Each number is re-derived with direct `search ... &limit=1` totals (numerator and denominator), which is a different query shape from the count tables. CONFIRMED if every part is within 2% relative. ADJUSTED if a part differs (the API value is used and the change is explained). REJECTED if the guardrail finds causation words, treatment advice or care steering by sex or age. A unit test plants a bad finding and checks that it is REJECTED.
7. **Reproducibility.** Each response is stored gzipped by the sha256 of its URL. `--offline` replays the same calls from the cache with zero API calls. The audit log marks each call as `live` or `cache`.
8. **API limits.** No key: max `limit=999` (`limit=1000` returns HTTP 403), skip max 25,000, 240 requests per minute, 1,000 per day. The client sleeps to stay at 4 requests per second or less and retries 429 and 5xx responses with exponential backoff. A 404 "No matches found" counts as zero.
9. **Rule-based by default.** The run is the same every time and needs no key. The LLM step is optional and cannot change numbers or decisions.

## What this data can't tell us

- Rates or risk: FAERS has no exposure data, so we show shares of reports, not incidence.
- Causation: a report does not show that the drug caused the event.
- Fair drug-to-drug comparison: reporter mix (consumer vs health professional), marketing time, media attention and manufacturer programs all differ.
- The full picture by sex and age: these fields are often missing.

## Agent evals

Three checks run with no network and no API key: an adversarial guardrail set (precision, recall, F1), a mocked-LLM numeric post-check and fallback test, and an end-to-end `--offline` golden replay. Run them with `uv run python -m glp1.evals`.

- Summary and metrics: [evals/report.md](evals/report.md) (data in `evals/results.json`)
- Agent action log: [evals/agent_actions_audit.jsonl](evals/agent_actions_audit.jsonl). It has the golden replay run's audit events plus each eval check action and verdict.

The guardrail eval lists the phrasings the code rules still miss as known gaps. The golden replay runs in a temp folder. It does not change `runs/final/` or `dashboard.html`.

## Ask the data (Q&A bot)

The dashboard has an "Ask the data" box with 10 quick questions. The Canvas page has the same bot.

- The bot is rule-based. It uses no model, no key and no network, so it works offline.
- It answers only from verified files of the final run: `runs/final/tables/*.csv`, `findings.json`, `audit.jsonl` and `evals/results.json`.
- Every answer lists its sources: the file or table, and the openFDA validation query URL where it applies.
- If the data cannot answer (treatment advice, cause, incidence or risk rates, prices, other drugs, years outside 2021-2025, unrelated topics), the bot shows the closest verified facts with sources. Then it says: "Sorry, the information asked is out of scope for this dataset."
- Code: `src/glp1/qa.py` (facts), `src/glp1/qa_engine.js` (engine), `src/glp1/qa_ui.js` (page widget).
- Re-render both dashboards from `runs/final/` with no API call: `uv run python -m glp1.rerender`

## Build decisions and README history

- **Build decisions:** [build-decisions/README.md](build-decisions/README.md). It has the high-level architecture decisions, the agent-by-agent and function-by-function breakdowns, flow diagrams, action maps, and the V1 scope and future roadmap.
- **README history:** [readme-history/README.md](readme-history/README.md). It keeps the earlier versions of this README. The latest README is this file at the repo root.

## Layout

```
src/glp1/  config.py  api.py  audit.py  models.py  guardrail.py  llm.py  evals.py  dashboard.py  run.py
src/glp1/  qa.py  qa_engine.js  qa_ui.js  rerender.py  (Q&A bot and re-render)
src/glp1/agents/  gather.py  process.py  analyze.py  validate.py
tests/     test_pipeline.py  test_evals.py
evals/     results.json  report.md  agent_actions_audit.jsonl (saved eval output)
notes/     api-probe.md (API probe with exact URLs)
build-decisions/  decision docs, diagrams and action maps
readme-history/  earlier versions of this README
runs/final/  committed outputs of the final run
```
