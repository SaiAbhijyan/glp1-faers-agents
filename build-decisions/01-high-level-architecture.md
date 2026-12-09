# 01. High-level architecture and decisions

## 1. System overview

The pipeline answers one question:

> How do reported adverse events compare across semaglutide, tirzepatide and liraglutide (2021-2025), and do the patterns differ by sex or age group?

A supervisor (`src/glp1/run.py`) runs four agents in a fixed order: **Gather -> Process -> Analyze -> Validate**. It then writes the report, the findings file and the dashboard.

| role | file | what it does | uses LLM? |
|---|---|---|---|
| Supervisor | `src/glp1/run.py` | sets up the run folder, runs the agents in order, writes outputs | no |
| Gather | `src/glp1/agents/gather.py` (+ `api.py`) | count queries for all tables + record sample | no |
| Process | `src/glp1/agents/process.py` | clean tables, record-level cleaning on the sample, missing-field counts | no |
| Analyze | `src/glp1/agents/analyze.py` (+ `llm.py`) | computes exactly 3 findings in code; optional LLM wording | optional wording |
| Validate | `src/glp1/agents/validate.py` (+ `guardrail.py`) | re-derives each number with separate API queries; guardrail rules | optional advisory |
| Dashboard | `src/glp1/dashboard.py` | single-file HTML dashboard and markdown report | no |

### End-to-end system flow

```mermaid
flowchart LR
  API[("openFDA drug/event API<br/>receivedate 2021-01-01 to 2025-12-31")]
  CACHE[("sha256 cache<br/>data/raw/*.json.gz<br/>or data/cache_counts/")]

  subgraph SUP["SUPERVISOR: glp1/run.py main()"]
    direction LR
    G["1 GATHER<br/>GatherAgent.run"]
    P["2 PROCESS<br/>ProcessAgent.run"]
    A["3 ANALYZE<br/>AnalyzeAgent.run"]
    V["4 VALIDATE<br/>ValidateAgent.run"]
    OUT["outputs<br/>report.md, findings.json,<br/>dashboard.html"]
  end

  LLM[["optional LLM<br/>HF router<br/>Llama-3.3-70B-Instruct<br/>gpt-oss-safeguard-20b"]]
  AUD[("runs/run_id/audit.jsonl")]

  API -- "live GET" --> G
  G <--> CACHE
  G --> P --> A --> V --> OUT
  API -. "separate re-derive totals" .-> V
  V <--> CACHE
  A -.-> LLM
  V -.-> LLM
  G & P & A & V -. "log events" .-> AUD
```

## 2. High-level build decisions

### 2.1 Plain Python supervisor, not LangGraph or CrewAI

**Decision.** `run.py` uses one `step(name, fn, *a)` helper. It logs `agent_start`, runs the agent, and logs `agent_end` with seconds and API counts. The order is fixed in code:

```python
g = step("gather", GatherAgent(api, args.sample_limit).run)
p = step("process", ProcessAgent(Path(args.cache_dir), run_dir, audit).run, g)
a = step("analyze", AnalyzeAgent(audit).run, p)
v = step("validate", ValidateAgent(api, audit).run, a)
```

**Why.**
- The workflow is linear. There is no branch, no loop, and no tool choice for an LLM to make.
- The main goal is reproducibility and auditability. Plain code shows the order on one page.
- No extra framework, no extra dependency. `pyproject.toml` lists only httpx, tenacity, pandas, pyarrow, pydantic, jinja2 and plotly (openai is an optional extra).

**Rejected.** LangGraph or CrewAI: they add a graph or agent runtime for a 4-step line. See section 4 for when an engine becomes useful.

### 2.2 Hybrid data: count queries + 999-per-drug-year record sample

**Decision.**
- Tables come from the openFDA `count=` endpoint and `limit=1` totals (all matched reports).
- A record sample of one page per drug per year (`limit` = `min(sample_limit, PAGE_LIMIT)`, `PAGE_LIMIT = 999`, 15 calls) supports record-level checks only.

**Evidence.**
- Probe (`notes/api-probe.md`, section 6): a full raw pull needs about 206 requests and about 6.3 GB. One 999-record tirzepatide page is 30.8 MB.
- Probe: without a key, 1,000 requests per day.
- Final live run (`runs/final/audit.jsonl`): gather 72 live calls, validate 11 live + 1 cache. Total 83 live.
- Record sample size: semaglutide 4,995, tirzepatide 4,034, liraglutide 4,995 = 14,024 reports.

**Rejected.** Full raw pull with search-after paging: too big for the 1-1.5 h timebox and uses about a fifth of the daily budget per rerun.

**Trade-off we accept.** The sample is the first page the API returns, not a random sample. `LIMITS` in `validate.py` says this and says we extrapolate nothing from it.

### 2.3 Drug match: generic name OR active substance OR brand

**Decision.** `config.drug_query(drug)` builds an OR group:

```
(patient.drug.openfda.generic_name:"<drug>"
 OR patient.drug.activesubstance.activesubstancename:"<SUBSTANCE>"
 OR patient.drug.medicinalproduct:"<BRAND>" ...)
```

Brands in `DRUGS`: OZEMPIC, WEGOVY, RYBELSUS (semaglutide); MOUNJARO, ZEPBOUND (tirzepatide); VICTOZA, SAXENDA (liraglutide).

**Evidence (probe section 1, 2 and gotchas 1-2).**
- The brief's field `patient.drug.openfda.generic_name` returns **0** tirzepatide reports (404 no matches).
- Same field finds 54,721 of the 72,041 semaglutide reports (definition A).
- openfda stores semaglutide as `"ORAL SEMAGLUTIDE"`. Wegovy, Mounjaro and Zepbound drug entries have `"openfda": {}`.
- `openfda.brand_name:"wegovy"`, `"mounjaro"`, `"zepbound"`: 404, no matches.

**Rejected.** Follow the brief literally: tirzepatide drops out of the comparison and most Wegovy reports are lost.

**Known limit.** Matching is at report level. A report that names two of the three drugs counts for both (probe overlap: semaglutide AND tirzepatide 1,609). The API cannot tie `drugcharacterization` (suspect) to the same drug entry, so the API tables do not filter on suspect. The process agent tags `suspect_on_matched` on the sample instead.

### 2.4 Age: onset age (unit 801), not age group

**Decision.** `config.age_filter(band)` returns `patient.patientonsetageunit:801 AND patient.patientonsetage:[lo TO hi]`. `config.age_band(age, unit)` returns `None` when the unit is not 801 or the age is outside 0-130. Bands (`AGE_BANDS`): `<18` (0-17), `18-44`, `45-64`, `65+` (65-130).

**Evidence (final run `missing_fields`, source "API, all matched reports").**

| field | semaglutide | tirzepatide | liraglutide |
|---|---|---|---|
| `patient.patientagegroup` | 77.34% | 37.97% | 76.72% |
| `patient.patientonsetage` | 44.12% | 30.38% | 38.24% |

Probe: `count=patient.patientonsetageunit` fails with HTTP 500, so we use search filters on unit 801.

**Rejected.** `patientagegroup`: missing in about 77% of semaglutide reports.

### 2.5 Deterministic code + optional LLM, with template fallback

**Decision.** Code computes every number and every status. The LLM only rewrites the summary wording (Analyze) and gives an advisory PASS/FAIL (Validate).

| setting | env var | default in `llm.py` |
|---|---|---|
| endpoint | `LLM_BASE_URL` | `https://router.huggingface.co/v1` |
| writer model | `LLM_MODEL` | `meta-llama/Llama-3.3-70B-Instruct` |
| guard model | `LLM_GUARD_MODEL` | `openai/gpt-oss-safeguard-20b` |
| key | `LLM_API_KEY` or `HF_TOKEN` | none (LLM off) |
| off switch | `LLM_DISABLE` | not set |

`llm.enabled()` is true only if `LLM_DISABLE` is not set, the `openai` package is installed, and a key exists.

**Safety checks on the LLM rewrite (`llm.rewrite_summary`).** The template text is kept if:
- the LLM is disabled (`"template (llm: disabled)"`);
- the call raises an error (`"template (llm error: ...)"`);
- the reply is empty (`"template (llm empty)"`);
- the reply has a number that is not in the template or facts (`"template (llm added numbers)"`);
- the reply hits a guardrail rule (`"template (llm failed guardrail)"`).

**Evidence from the final run.** All 3 summaries came from `llm (meta-llama/Llama-3.3-70B-Instruct)` (latency 0.73 s, 0.54 s, 0.62 s). The second-opinion model answered PASS for all 3.

**Known caveat.** The LLM rewrite of the F2 summary dropped the "may reflect who reports, not the drugs" caveat. It is still in the F2 next step and in the limits list.

**Rejected.** LLM-written numbers; an LLM as the final guardrail judge.

### 2.6 Content-addressed sha256 cache + `--offline`

**Decision.** `OpenFDA.get()` builds a canonical URL with `url_for()` (sorted params), hashes it, and looks for `<cache_dir>/<sha256>.json.gz`.
- **Hit:** read the file, count `api_cache`, log `source="cache"`.
- **Miss, online:** fetch, write the gzip file, append one line to `manifest.jsonl`, count `api_live`.
- **Miss, offline:** raise `OfflineMiss`, except for sample pages: `GatherAgent.run` catches `OfflineMiss`, logs `sample_skipped` and continues.

Default cache folder (`run.py`): `data/raw`; with `--offline` and no `data/raw/manifest.jsonl`, it uses `data/cache_counts`. `--cache-dir` overrides this.

**Why.** Same request gives the same file. A reviewer can replay a run with 0 network calls. Cached JSON from another source can be used with `--cache-dir`.

**Storage.** `data/raw/` is about 90 MB and is gitignored. `data/cache_counts/` (68 responses, about 1 MB) is committed and is enough for the same 3 findings.

### 2.7 API safety: throttle, retry, limits

From `api.py`:
- throttle: `rate_per_s: float = 4.0` (minimum gap 0.25 s between live calls);
- retry: tenacity, up to 5 attempts, exponential wait from 2 s to 30 s, only on `RetryableStatus` (HTTP 429 or 5xx) and `httpx.TransportError`;
- HTTP 404 with `error.code == "NOT_FOUND"` returns zero results;
- any other non-200 status raises `RuntimeError`;
- `PAGE_LIMIT = 999` because without a key `limit=1000` returns HTTP 403 (probe).

### 2.8 Handoffs and shared state

There is no chat between agents. Each agent returns a pydantic model, and the supervisor passes it to the next agent. Big data (raw JSON, tables) moves by file path.

```mermaid
flowchart LR
  G["GATHER"] -- "GatherOutput<br/>counts, sample_files (sha list),<br/>data_date, api_live, api_cache" --> S1(("Supervisor"))
  S1 --> P["PROCESS"]
  P -- "ProcessOutput<br/>tables_dir, tables,<br/>missing_fields, sample_quality" --> S2(("Supervisor"))
  S2 --> A["ANALYZE"]
  A -- "AnalyzeOutput<br/>findings: 3 x Finding (PENDING),<br/>headline" --> S3(("Supervisor"))
  S3 --> V["VALIDATE"]
  V -- "ValidateOutput<br/>findings with CONFIRMED / ADJUSTED / REJECTED,<br/>limits" --> S4(("Supervisor"))
  S4 --> O[("runs/run_id/<br/>findings.json, report.md, dashboard.html")]

  R[("data/raw/&lt;sha256&gt;.json.gz")] -. "sha list in sample_files" .-> P
  T[("runs/run_id/tables/*.csv|parquet")] -. "tables_dir" .-> A
  G & P & A & V -.-> AUD[("runs/run_id/audit.jsonl<br/>agent_start/end, api_call,<br/>sample_skipped, process_sample,<br/>tables_written, llm_step, finding")]
```

`Finding` fields (`models.py`): `id`, `title`, `claim`, `value`, `unit`, `parts`, `evidence`, `summary`, `next_step`, `status` (`PENDING`, `CONFIRMED`, `ADJUSTED`, `REJECTED`), `validation`, `summary_source` (default `"template"`).

**Shared memory.** The run folder `runs/<run_id>/` plus the shared append-only `audit.jsonl` are the shared state of one run. There is no vector database and no chat history. Agents keep no state between runs.

**RAM and disk.** Full-population numbers are small aggregates from `count=`. Record-level work uses at most 15 sample pages. The process agent reads one cached page at a time (`ProcessAgent._load`).

## 3. High-level action map

| Stage | Trigger | Inputs | Actions | Outputs | Failure / Fallback Path |
|---|---|---|---|---|---|
| Start (Supervisor) | `uv run python -m glp1.run [--offline] [--sample-limit N] [--cache-dir PATH]` | CLI args, env (`HF_TOKEN`, `LLM_*`) | make `run_id` = time + `-offline` if offline; make `runs/<run_id>/`; choose cache dir; log `run_start` | run folder, `Audit`, `OpenFDA` | bad CLI arg: argparse stops the run |
| 1 Gather | supervisor calls `GatherAgent.run()` | drug definitions, date filter, age bands, sex codes | count queries per drug (totals, serious, hosp, death, sex, daily, reactions, reporter, by sex, by age, missing); 15 sample pages | `GatherOutput` (counts + sample sha list) | 429/5xx: retry up to 5; 404 NOT_FOUND: 0; offline miss on count: `OfflineMiss` stops run; offline miss on sample: `sample_skipped` |
| 2 Process | supervisor passes `GatherOutput` | `counts`, sample files in cache dir | build 7 tables from counts; load sample pages; clean, drop incomplete, dedupe; missing-field rows | `ProcessOutput`; `tables/*.csv|parquet`; `sample_reports.parquet` | missing sample file: empty list, empty quality row |
| 3 Analyze | supervisor passes `ProcessOutput` | tables | compute F1, F2, F3 and headline in code; optional LLM rewrite of each summary | `AnalyzeOutput` (3 findings, `summary_source`) | LLM off, error, empty, new numbers or guardrail hit: keep template |
| 4 Validate | supervisor passes `AnalyzeOutput` | findings with `evidence.checks` | guardrail rules on claim+summary+next step; re-derive each part with `limit=1` totals; status; advisory LLM opinion | `ValidateOutput` (status per finding, `LIMITS`) | guardrail hit: REJECTED; diff > 2%: ADJUSTED with API value; no API (`api=None`): skip number checks (tests) |
| Outputs (Supervisor) | after validate | findings, tables, limits | log each `finding`; write `findings.json`, `report.md`, run `dashboard.html`, root `dashboard.html`; log `run_end` | final artifacts | none |

## 4. Plain pipeline vs workflow engine

**Our choice: a deterministic 4-step plain Python pipeline.** One process, one order, one run folder, one audit file. The same cache gives the same numbers.

**When to switch: a graph or durable workflow engine** (LangGraph, Temporal, Prefect, Airflow). Switch when at least one of these is needed:
- **Cycles:** Validate rejects a finding and Analyze must pick a replacement (Validate -> Analyze loop).
- **Distributed fan-out:** hundreds of drugs run in parallel on several machines.
- **Checkpoints and resume:** a long job that must continue after a crash without repeating finished work.
- **Human-in-the-loop pauses:** a run that waits hours or days for a reviewer to approve.

```mermaid
flowchart TB
  subgraph NOW["What we built: deterministic 4-step plain Python pipeline"]
    direction LR
    N1["Gather"] --> N2["Process"] --> N3["Analyze"] --> N4["Validate"] --> N5["Report + dashboard"]
    NX["one process<br/>one run folder<br/>audit.jsonl<br/>cache replay (--offline)"]
  end

  subgraph ENGINE["When you would switch: graph / durable workflow engine<br/>(LangGraph, Temporal, Prefect, Airflow)"]
    direction LR
    E1["Gather"] --> E2["Process"] --> E3["Analyze"] --> E4["Validate"]
    E4 -- "REJECTED: reason + retry budget" --> E3
    E4 -- "retry budget used up" --> H["human review queue"]
    H --> E5["Report + dashboard"]
    E4 -- "OK" --> E5
    EX["per-drug fan-out (100+ drugs)<br/>checkpoints + resume<br/>distributed rate-limit coordinator<br/>durable state store"]
  end

  NOW -- "need loops, parallelism, resume or human pauses" --> ENGINE
```

| need | plain Python pipeline (now) | graph / durable workflow engine |
|---|---|---|
| order of steps | fixed in `run.py` | defined as a graph with edges |
| loops | none | yes, with retry limits |
| parallelism | one run, 3 drugs, sequential calls (4 req/s) | fan-out workers per drug |
| resume after crash | rerun; cache makes the repeat cheap | checkpoint from the last finished step |
| human pause | reviewer reads outputs after the run | pause inside the run, resume on approval |
| audit | `audit.jsonl` | engine history + our audit log |
| cost | no extra dependency | more setup, more moving parts |

Designs for each of these are in [03-scope-and-future-features.md](03-scope-and-future-features.md).
