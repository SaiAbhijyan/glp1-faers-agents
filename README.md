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
uv run pytest -q                         # unit tests (no network)
open dashboard.html                      # latest dashboard (also in runs/<run_id>/)
```

Options: `--sample-limit N` sets the record sample size per drug per year (max 999). `--cache-dir PATH` lets you point the run at a folder of cached JSON (for example, files that were given to you).

Outputs per run, in `runs/<run_id>/`:
- `audit.jsonl`: every agent start and end, and every API call (URL, sha256, status, live or cache)
- `findings.json`: the 3 findings with evidence and validation detail
- `report.md`: the final report
- `dashboard.html`: the executive dashboard
- `tables/*.csv|parquet`: clean tables (totals, by_quarter, by_sex, by_age, reactions, reactions_by_sex, reporter, missing_fields, sample_quality, sample_reports)

The raw cache is in `data/raw/<sha256>.json.gz`, plus `data/raw/manifest.jsonl` (url, params, status, time, sha256). `data/raw` is not committed because it is large. The final run's outputs are committed in `runs/final/`.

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

## Layout

```
src/glp1/  config.py  api.py  audit.py  models.py  guardrail.py  llm.py  dashboard.py  run.py
src/glp1/agents/  gather.py  process.py  analyze.py  validate.py
tests/     test_pipeline.py
notes/     api-probe.md (API probe with exact URLs)
runs/final/  committed outputs of the final run
```
