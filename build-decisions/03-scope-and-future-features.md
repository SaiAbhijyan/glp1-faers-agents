# 03. Scope and future features

This file says what V1 has, what V1 leaves out and why, and what we could build next.

## 1. Implemented V1 scope

Timebox: about 1-1.5 hours. The V1 below is what the repo has today. Checks: `uv run pytest -q` gives **8 passed**; the final run is in `runs/final/`.

| area | V1 has | where |
|---|---|---|
| orchestration | plain Python supervisor, fixed order Gather -> Process -> Analyze -> Validate | `src/glp1/run.py` |
| typed handoffs | `GatherOutput` -> `ProcessOutput` -> `AnalyzeOutput` -> `ValidateOutput` | `src/glp1/models.py` |
| API client | throttle 4 req/s, retry 429/5xx (5 attempts, 2-30 s), 404 NOT_FOUND = 0, sha256 gzip cache, `manifest.jsonl`, offline mode | `src/glp1/api.py` |
| drug match | generic name OR active substance OR brand, date window 2021-2025 | `src/glp1/config.py` (`drug_query`, `DATE_FILTER`) |
| gather | 57 count/total calls + 15 sample pages = 72 calls (final run) | `src/glp1/agents/gather.py` |
| process | 10 tables: 7 built from counts, `missing_fields`, `sample_quality`, `sample_reports` (CSV + parquet; `sample_reports` parquet only), record cleaning on the sample, missing-field counts | `src/glp1/agents/process.py` |
| analyze | exactly 3 findings in code (F1 dosing-error term, F2 serious-share gap, F3 age 65+ vs 18-44), headline | `src/glp1/agents/analyze.py` |
| LLM wording | optional, OpenAI-compatible; writer `meta-llama/Llama-3.3-70B-Instruct`; no-new-number check; template fallback | `src/glp1/llm.py` |
| validate | independent `limit=1` totals, 2% tolerance, CONFIRMED / ADJUSTED / REJECTED | `src/glp1/agents/validate.py` |
| guardrail | code regex rules (causation, treatment advice, steering by sex or age) = final; advisory `openai/gpt-oss-safeguard-20b` | `src/glp1/guardrail.py`, `llm.second_opinion` |
| audit | append-only `audit.jsonl` with agent start/end, API calls (live/cache), LLM steps, findings | `src/glp1/audit.py` |
| outputs | `findings.json`, `report.md`, single-file `dashboard.html` with 3 Plotly charts | `src/glp1/dashboard.py` |
| data in repo | `data/cache_counts/` (68 responses, about 1 MB), `runs/final/`, `data/README.md` | `data/`, `runs/final/` |
| offline replay | `--offline`; fresh clone uses `data/cache_counts` and gives the same 3 findings, with 15 `sample_skipped` events | `runs/20261209-135857-offline/` |
| tests | 8 unit tests: name normalization, drug query, age bands, sex cleaning, sample dedupe, guardrail, status logic, planted bad finding | `tests/test_pipeline.py` |

Final run results (data date 2026-10-28):

| id | key number | status |
|---|---|---|
| F1 | 21.39% of tirzepatide reports list "incorrect dose administered" | CONFIRMED |
| F2 | serious share gap 50.76 points (liraglutide 67.61%, tirzepatide 16.85%) | CONFIRMED |
| F3 | semaglutide serious share: 65+ 58.27% vs 18-44 69.5% (-11.23 points) | CONFIRMED |

## 2. Explicitly out of scope for V1

| cut item | why we cut it (timebox 1-1.5 h) | effect today |
|---|---|---|
| Full raw pull of all records (about 206 calls, about 6.3 GB, probe section 6) | too much download and memory work for the timebox; uses about 1/5 of the 1,000/day budget per rerun | tables come from count queries; record work is on a 14,024-report sample |
| Random sampling | needs all record ids, or a bulk file, to sample at random | sample is the first API page per drug per year; labeled as not random |
| Suspect-drug filter on full population | API cannot tie `drugcharacterization` to the matched drug entry (probe section 1) | API tables count all matched reports; sample tags `suspect_on_matched` |
| Combo-drug isolation | needs record-level drug entries for all reports | combo is tagged in the sample (274 liraglutide sample reports); liraglutide keeps the combo |
| Commit of the full raw cache | about 90 MB | `data/raw/` gitignored; `data/cache_counts/` committed |
| Finding feedback loop (Validate -> Analyze) | not needed: all 3 findings were CONFIRMED and guardrail-clean | a REJECTED finding would stay in the output with status REJECTED |
| Disproportionality statistics (PRR, ROR, IC) | needs a background of all drugs and more checks | only shares of reports within each drug |
| Sex-based finding | brief needs at least one sex or age split; F3 covers age | sex tables exist (`by_sex`, `reactions_by_sex`) and show in the dashboard totals table |
| Interactive filters in the repo dashboard | repo dashboard is one static HTML file | the repo dashboard is static (no filters or drill-down) |
| Monitoring, scheduling, tracing | not asked | see roadmap |

## 3. Additional features and production evolution roadmap

Each item has a design and a trigger (when it becomes worth building).

### Roadmap overview

```mermaid
flowchart LR
  V1["V1 now<br/>plain pipeline, counts + sample,<br/>3 findings, audit log"]
  V2["V2<br/>cyclic loops +<br/>human review queue"]
  V3["V3<br/>full-population records<br/>bulk FAERS files -> DuckDB/Parquet"]
  V4["V4<br/>scale: per-drug fan-out,<br/>workflow engine, rate-limit coordinator"]
  V5["V5<br/>PV statistics, monitoring,<br/>governance + observability"]
  V1 --> V2 --> V3 --> V4 --> V5
  V1 -. "if Validate starts to reject" .-> V2
  V1 -. "if record-level checks needed for all reports" .-> V3
  V1 -. "if 100+ drugs" .-> V4
```

### 3.1 Cyclic agent loops

**Idea.** When Validate rejects a finding, send it back to Analyze with the rejection reason. Analyze picks a replacement finding from a list of candidates. Use a bounded retry budget. If the budget runs out, send it to a human review queue.

```mermaid
stateDiagram-v2
  [*] --> Analyze
  Analyze --> Validate
  Validate --> Report: CONFIRMED or ADJUSTED
  Validate --> RetryCheck: REJECTED
  RetryCheck --> Analyze: retries left (budget - 1), pass rejection reason + banned terms
  RetryCheck --> HumanReview: budget = 0
  HumanReview --> Report: reviewer approves or edits
  HumanReview --> [*]: reviewer drops finding
  Report --> [*]
```

**Design sketch (not built).**
- Add a candidate pool in analyze: next reaction term, sex split (from `by_sex`), hospitalization share, death share, reporter-type split.
- Add `rejection_reason` and `attempt` fields to the handoff. `Finding.status` already has `REJECTED`.
- Retry budget, for example 2 attempts per finding.
- Log each loop as `loop_retry` in `audit.jsonl`.

**Trigger.** A guardrail hit or number mismatch on a real finding, or a need to search for findings automatically.

### 3.2 Durable distributed execution across hundreds of drugs

**Idea.** One worker per drug (fan-out). Each worker runs gather and process for its drug. A coordinator joins results for analyze and validate.

```mermaid
flowchart TB
  SCH["scheduler / workflow engine<br/>(Temporal, Prefect, Airflow)"] --> Q["job queue: one job per drug"]
  Q --> W1["worker: drug 1<br/>gather + process"]
  Q --> W2["worker: drug 2<br/>gather + process"]
  Q --> WN["worker: drug N<br/>gather + process"]
  RL["rate-limit coordinator<br/>(shared token bucket<br/>240/min, 1,000/day unkeyed)"]
  W1 & W2 & WN -.-> RL
  W1 & W2 & WN --> CP[("checkpoints<br/>per drug + per step")]
  CP --> J["join tables"] --> A2["analyze"] --> V2["validate"]
  APIK["openFDA API key<br/>(higher daily limit)"] -.-> RL
  ZIP["bulk quarterly FAERS ZIP/JSON"] -.-> W1 & W2 & WN
```

**Design sketch (not built).**
- Per-drug fan-out with a job queue; each drug job writes its own tables and checkpoint.
- Checkpoints: store the step state per drug, so a restart continues from the last finished step.
- Distributed rate-limit coordinator: one shared token bucket for all workers, so together they stay under 240 requests per minute and 1,000 per day without a key (probe; README design decision 8). An openFDA API key raises limits.
- For very large sets, use the bulk download files (quarterly FAERS files) instead of many API calls.

**Trigger.** More than a handful of drugs, or runs that pass the daily API budget.

### 3.3 Full-population record processing

**Idea.** Stream the bulk FAERS JSON/ZIP files (or a full search-after pull) into DuckDB and write Parquet. Then all record-level checks work on all reports, not only on the sample.

```mermaid
flowchart LR
  B[("FAERS bulk files<br/>JSON / ZIP")] --> S["stream + unzip<br/>(chunks)"]
  S --> D[("DuckDB")]
  API2[("openFDA search-after pull<br/>about 206 calls, about 6.3 GB")] --> S
  D --> PQ[("Parquet tables<br/>reports, drug entries, reactions")]
  PQ --> E1["exact per-entry suspect filter<br/>(drugcharacterization = 1 on matched entry)"]
  PQ --> E2["combo-drug isolation<br/>(insulin degludec + liraglutide)"]
  PQ --> E3["random sampling<br/>(seeded)"]
  PQ --> E4["overlap split<br/>(reports with 2+ GLP-1 drugs)"]
```

**Design sketch (not built).**
- One row per report and one row per drug entry, so the suspect check is per entry.
- Seeded random sample for data-quality checks, to replace the first-page sample.
- Keep the count-query path as a cross-check.

**Trigger.** A question that needs per-entry suspect status, combo isolation, or a random sample.

### 3.4 Pharmacovigilance statistics

**Idea.** Add disproportionality scores with confidence intervals, and stratify by reporter type and time.

| method | what it measures | needs |
|---|---|---|
| PRR (proportional reporting ratio) | share of a reaction for a drug vs all other drugs | background counts of all drugs |
| ROR (reporting odds ratio) | odds of a reaction for a drug vs others | 2x2 table counts |
| IC (information component) | Bayesian shrinkage of observed vs expected | background + prior |
| EBGM (empirical Bayes geometric mean) | Bayesian shrinkage (multi-item gamma prior) | background + prior |

**Design sketch (not built).**
- Reporter-stratified analysis: split serious share by `primarysource.qualification` (consumer vs health professional). This is the F2 next step.
- Time-to-onset: needs therapy start and event dates at record level (full-population records, item 3.3).
- Keep the wording rules: scores are reporting signals, not risk or causation.

**Trigger.** A reviewer asks "is this more than expected?" instead of "what share of reports?".

### 3.5 Continuous monitoring and drift alerts

**Idea.** Refresh on a schedule (for example each quarter when openFDA updates), compare with the last run, and alert on changes.

```mermaid
flowchart LR
  T["schedule: quarterly refresh"] --> R1["new run<br/>(cache new responses)"]
  R1 --> CMP["compare with previous run"]
  CMP --> SP["spike detection per quarter<br/>(for example semaglutide 2025Q3 = 15,506<br/>vs about 3.8k in nearby quarters, probe)"]
  CMP --> RG["regression checks on findings<br/>(status change, value change > tolerance)"]
  CMP --> DD["data-date check<br/>(meta.last_updated changed?)"]
  SP & RG & DD --> AL["alert / report to reviewer"]
```

**Design sketch (not built).**
- Store each run's findings; diff `value`, `status` and `data_date`.
- Quarter spike rule: flag a quarter that is more than N times the median of nearby quarters (N chosen by the reviewer).
- Regression: fail if a CONFIRMED finding becomes ADJUSTED or REJECTED.

**Trigger.** The pipeline is used more than once, or the openFDA data date moves.

### 3.6 Governance and observability

| item | design (not built) | why |
|---|---|---|
| OpenTelemetry traces | one trace per run, one span per agent and per API/LLM call | see time and errors across steps; `audit.jsonl` stays the record of facts |
| prompt and model versioning | store prompt text hash, `LLM_MODEL`, `LLM_GUARD_MODEL`, temperature in `llm_step` events | know which prompt and model wrote a summary |
| human sign-off queue | findings wait for a reviewer before they go into the final report | a person approves safety wording |
| multi-source cross-checks | compare signals with FDA labels and EudraVigilance | a signal in two sources is stronger |

## 4. Known caveats to keep in mind

- The record sample (14,024 reports) is the first page per drug per year, not random.
- Fresh-clone `--offline` uses `data/cache_counts/` and skips the sample pages (15 `sample_skipped`).
- The LLM rewrite of the F2 summary dropped the "may reflect who reports" caveat. It is still in the F2 next step and the limits.
- There is no unit test yet for the LLM "new number" post-check in `llm.rewrite_summary`.
- A local `--offline` run overwrites the root `dashboard.html`.
