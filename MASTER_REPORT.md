# GLP-1 adverse event reports: master report

Multi-agent analysis of openFDA FAERS reports for **semaglutide, tirzepatide and liraglutide**, received 2021-01-01 to 2025-12-31 (API data date 2026-10-28, final run `20261209-135639`).

**[Live Interactive Dashboard & Q&A Bot](https://glp-1-adverse-event-reports-semaglutide-o25g.pages.grok.bot/)** (public link, no account needed)

This is the full report. The short version is the [README](README.md). Every number here comes from `runs/final/` or `evals/results.json`. The 8 data images are rendered from the same files by `uv run --extra report python -m glp1.figures`. The 14 architecture and decision diagrams are rendered from the Mermaid blocks in `build-decisions/` (22 visuals in total).

> **Read this first.** FAERS counts *reports*, not patients. There is no exposure data. Every share below is a share of reports. It is a signal to review, not a risk rate, and it does not show cause. openFDA states that the data is not validated and must not guide medical care.

## Contents

1. [Executive summary and core research question](#1-executive-summary-and-core-research-question)
2. [Data acquisition, API probe, rate limits and offline strategy](#2-data-acquisition-api-probe-rate-limits-and-offline-strategy)
3. [Multi-agent architecture and deterministic vs LLM boundaries](#3-multi-agent-architecture-and-deterministic-vs-llm-boundaries)
   - [3.3 Architecture and decision diagrams (D01 to D03)](#33-architecture-and-decision-diagrams)
   - [3.4 Agent internals and function-level action maps (D04 to D09)](#34-agent-internals-and-function-level-action-maps)
4. [Data coverage, volume and outcomes](#4-data-coverage-volume-and-outcomes)
5. [Validated findings F1, F2, F3 and the validation audit](#5-validated-findings-f1-f2-f3-and-the-validation-audit)
6. [Data quality, missingness and method fixes](#6-data-quality-missingness-and-method-fixes)
7. [Grounded Q&A bot, guardrails and automated evaluations](#7-grounded-qa-bot-guardrails-and-automated-evaluations)
8. [Limitations, non-claims and the road from V1 to production](#8-limitations-non-claims-and-the-road-from-v1-to-production)
   - [8.4 Production roadmap diagrams (D10 to D14)](#84-production-roadmap-diagrams)

---

## 1. Executive summary and core research question

### 1.1 The question

> How do reported adverse events compare across semaglutide, tirzepatide and liraglutide, and do the patterns differ by sex or age group?

### 1.2 The answer in one paragraph

From 2021 to 2025, tirzepatide has the most FAERS reports (121,401). The share marked serious ranges from 16.85% (tirzepatide) to 67.61% (liraglutide), and reports for ages 65+ are marked serious less often than for 18-44 for all three drugs. These are reporting signals to review, not risk rates.

### 1.3 Key numbers

**Drugs and brand names**

| generic drug | brand names included |
|---|---|
| Semaglutide | Ozempic / Wegovy / Rybelsus |
| Tirzepatide | Mounjaro / Zepbound |
| Liraglutide | Victoza / Saxenda (plus the insulin degludec + liraglutide / Xultophy combo, tagged separately) |

All brand names are rolled up into their 3 generic drug totals, so reports with a blank `openfda.generic_name` are not missed. The summary tables do not split counts by individual brand. Ask the Q&A bot "What brands are included?" for the cited breakdown.


| item | Semaglutide (Ozempic / Wegovy / Rybelsus) | Tirzepatide (Mounjaro / Zepbound) | Liraglutide (Victoza / Saxenda) |
|---|---:|---:|---:|
| Reports, 2021-2025 | 72,291 | 121,401 | 10,710 |
| Marked serious | 52.65% | 16.85% | 67.61% |
| Hospitalization | 21.14% | 6.17% | 30.64% |
| Death | 1.8% | 0.55% | 4.44% |

### 1.4 The three findings

| id | finding | key number | status |
|---|---|---|---|
| F1 | Dosing-error reports stand out for tirzepatide | 21.39% of tirzepatide reports (25,969 of 121,401) | CONFIRMED |
| F2 | The serious share differs a lot by drug | 50.76 points (liraglutide 67.61% vs tirzepatide 16.85%) | CONFIRMED |
| F3 | Serious share is lower at 65+ than at 18-44 | -11.23 points for semaglutide (58.27% vs 69.50%); same direction for all three drugs | CONFIRMED |

"CONFIRMED" means that a separate API query gave the same number within 2%. It does not mean that the finding is causal.

---

## 2. Data acquisition, API probe, rate limits and offline strategy

### 2.1 Source

- **API:** openFDA Drug Adverse Event API, `https://api.fda.gov/drug/event.json`. No API key was used.
- **Window:** `receivedate:[20210101 TO 20251231]`. `receivedate` is the date when FDA first received the report.
- **Data date:** `meta.last_updated` = 2026-10-28. The final live run was on 2026-12-09.
- **Details of every file:** [data/README.md](data/README.md).

### 2.2 The example query, and what we found when we ran it

The exercise gives this example (top 10 reactions for semaglutide):

```
https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"semaglutide"&count=patient.reaction.reactionmeddrapt.exact&limit=10
```

We tested the same field `patient.drug.openfda.generic_name` first, in the API probe ([notes/api-probe.md](notes/api-probe.md), 143 calls, exact URLs in its appendix). It gave three results:

| check | result | consequence |
|---|---|---|
| `generic_name:"semaglutide"`, 2021-2025 | 54,721 reports | works, but it is too low |
| `generic_name:"tirzepatide"`, 2021-2025 | **0 reports (HTTP 404, "No matches found")** | the exercise field cannot find tirzepatide |
| `generic_name:"liraglutide"`, 2021-2025 | 10,611 reports | works |

### 2.3 Why `openfda.generic_name` returned 0 for tirzepatide and missed Wegovy

- FDA adds the `openfda` block (generic name, brand name) to a drug entry when it can match the product to a drug label. For **Wegovy, Mounjaro and Zepbound** the block is empty (`"openfda": {}`).
- For semaglutide, the stored value is `"ORAL SEMAGLUTIDE"`, not `"SEMAGLUTIDE"`. The analyzed search `generic_name:"semaglutide"` still matches it, but `.exact:"SEMAGLUTIDE"` returns 404.
- Reports where **no** drug has an `openfda.generic_name`: WEGOVY 9,811 of 12,715; MOUNJARO 64,949 of 78,125; ZEPBOUND 38,646 of 41,428.
- The field `patient.drug.activesubstance.activesubstancename.exact` does carry all three drug names.

### 2.4 Our expanded drug definition

A report matches a drug if any drug entry matches **generic name OR active substance OR brand name**:

| drug | brand names used |
|---|---|
| semaglutide | OZEMPIC, WEGOVY, RYBELSUS |
| tirzepatide | MOUNJARO, ZEPBOUND |
| liraglutide | VICTOZA, SAXENDA |

This gives 72,291 semaglutide, 121,401 tirzepatide and 10,710 liraglutide reports. The top-10 reaction counts use this definition, and they are in section 5.

### 2.5 Rate limits and how we stay inside them

| limit or fact | value | what the pipeline does |
|---|---|---|
| Without a key | 240 requests per minute, 1,000 per day | Throttle is 4 requests per second (= 240 per minute). Retry with backoff (`tenacity`, 5 tries) on HTTP 429 and 5xx. |
| Live calls in the final run | **83** (plus 1 cache read) | Far below 1,000 per day. The probe used 143 calls. Both fit in one day. |
| Page size | `limit=1000` returns HTTP 403 `API_KEY_MISSING` without a key | We use `limit=999`. |
| `skip` | maximum 25,000 | Record sample uses 1 page per drug per year, no deep paging. |
| Cache | each response is saved as `<sha256 of URL>.json.gz` with a `manifest.jsonl` | A repeat run makes 0 calls. |

### 2.6 If the API is blocked on your network: cached JSON and `--offline`

- `data/cache_counts/` is in git (68 gzipped responses, about 1 MB, with `manifest.jsonl`).
- `uv run python -m glp1.run --offline` replays only cached JSON. It makes **0 live calls** and gives the same 3 findings.
- The golden-replay eval proves this: 6 of 6 assertions pass, 3 of 3 findings CONFIRMED, 69 cache reads, 0 live calls.
- The full live cache (`data/raw/`, about 90 MB) is not in git. A live run makes it again.

---

## 3. Multi-agent architecture and deterministic vs LLM boundaries

<table><tr>
<td width="56%" valign="top"><img src="assets/images/01_architecture.png" alt="Multi-agent architecture: supervisor, four agents, LLM boundary" width="100%"/></td>
<td width="44%" valign="top">

<b>How the agents work</b>
<ul>
<li><b>Supervisor</b> (plain Python, <code>src/glp1/run.py</code>) runs four agents in a fixed order and logs every step to <code>audit.jsonl</code>.</li>
<li><b>Gather</b> (88.39 s): 72 live calls (57 count and total calls, 15 record-sample pages), throttle, retry, cache.</li>
<li><b>Process</b> (6.09 s): clean tables, brand to generic name, missing-field counts.</li>
<li><b>Analyze</b> (1.90 s): builds F1, F2, F3 in code.</li>
<li><b>Validate</b> (7.48 s): re-derives each number with separate queries, then applies the guardrail.</li>
<li>Hand-offs are typed pydantic models: <code>GatherOutput</code>, <code>ProcessOutput</code>, <code>AnalyzeOutput</code>, <code>ValidateOutput</code> (<code>src/glp1/models.py</code>).</li>
</ul>
<b>Sources:</b> <code>runs/final/audit.jsonl</code> ({F['audit']['events']} events), <a href="build-decisions/01-high-level-architecture.md">build-decisions/01</a>, <a href="build-decisions/02-agents-and-functions.md">build-decisions/02</a>.

</td>
</tr></table>


### 3.1 What code does and what the LLM may do

| step | code (final authority) | optional LLM |
|---|---|---|
| Numbers, tables, findings | Always code. | Never. |
| Summary wording | Template text. | May rewrite the text (`meta-llama/Llama-3.3-70B-Instruct`). Code rejects the rewrite if it adds or changes a number, or breaks a guardrail rule. Then the template is used. |
| Claim check | Regex guardrail blocks causation, treatment advice and demographic steering. It is final. | Advice only (`openai/gpt-oss-safeguard-20b`). It cannot overrule the code. |
| Q&A bot | Rule-based engine over verified files. | None. |

The final run used the LLM for 3 rewrites and 3 second opinions (6 `llm_step` events). All second opinions were PASS. Without a key, the pipeline gives the same numbers and statuses with template text.

### 3.2 Why this design

- The LLM can only change words. It cannot change a number.
- Every number has a source row in `audit.jsonl` (live or cache).
- The pipeline is a fixed 4-step flow, not a free agent loop. This makes each run repeatable and testable. See [build-decisions/](build-decisions/README.md).

### 3.3 Architecture and decision diagrams

Three diagrams from [build-decisions/01](build-decisions/01-high-level-architecture.md) show the whole system. The Mermaid sources are in `assets/diagrams/build-decisions/` and the PNGs are in `assets/images/diagrams/`.

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d01_end_to_end_system_flow.png" alt="D01 end-to-end system flow" width="100%"/></td>
<td width="44%" valign="top">

<b>D01. End-to-end system flow</b>
<ul>
<li>The <b>supervisor</b> (<code>glp1/run.py main()</code>) runs four agents in a fixed order: Gather, Process, Analyze, Validate. Then it writes <code>report.md</code>, <code>findings.json</code> and <code>dashboard.html</code>.</li>
<li>Only <b>Gather</b> reads the openFDA drug/event API (live GET) and fills the sha256 cache. <b>Validate</b> re-derives the totals with separate API queries and can also read the cache.</li>
<li>The <b>LLM</b> (Hugging Face router, Llama-3.3-70B-Instruct and gpt-oss-safeguard-20b) is optional. Analyze may use it for wording. Validate may use it for an advisory opinion.</li>
<li>Every agent logs events to <code>runs/&lt;run_id&gt;/audit.jsonl</code>.</li>
<li>Layout note: the source diagram is left-to-right. It is drawn top-to-bottom here so the text stays readable.</li>
</ul>
<b>Source:</b> <a href="build-decisions/01-high-level-architecture.md">01-high-level-architecture.md</a>, section 1, "End-to-end system flow".

</td>
</tr></table>

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d02_handoffs_and_shared_state.png" alt="D02 handoffs and shared state" width="100%"/></td>
<td width="44%" valign="top">

<b>D02. Handoffs and shared state</b>
<ul>
<li>There is <b>no chat between agents</b>. Each agent returns a typed pydantic model. The supervisor passes it to the next agent.</li>
<li><code>GatherOutput</code>: counts, <code>sample_files</code> (sha list), <code>data_date</code>, <code>api_live</code>, <code>api_cache</code>.</li>
<li><code>ProcessOutput</code>: <code>tables_dir</code>, tables, <code>missing_fields</code>, <code>sample_quality</code>.</li>
<li><code>AnalyzeOutput</code>: 3 findings (status PENDING) and a headline. <code>ValidateOutput</code>: findings marked CONFIRMED, ADJUSTED or REJECTED, and the limits list.</li>
<li>Big data moves by file path (raw cache files by sha, tables in the run folder), not in the handoff. The run folder and the append-only <code>audit.jsonl</code> are the only shared state. There is no vector database and no chat history.</li>
</ul>
<b>Source:</b> <a href="build-decisions/01-high-level-architecture.md">01-high-level-architecture.md</a>, section 2.8.

</td>
</tr></table>

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d03_plain_pipeline_vs_workflow_engine.png" alt="D03 plain pipeline vs workflow engine" width="100%"/></td>
<td width="44%" valign="top">

<b>D03. Plain pipeline vs graph / workflow engine</b>
<ul>
<li><b>What we built:</b> a deterministic 4-step plain Python pipeline. One process, one order, one run folder, one audit file. Cache replay with <code>--offline</code> gives the same numbers.</li>
<li><b>When to switch</b> to a graph or durable engine (LangGraph, Temporal, Prefect, Airflow): cycles (Validate rejects, Analyze must pick a replacement), distributed fan-out, checkpoints and resume, or human-in-the-loop pauses.</li>
<li>In the engine view, a REJECTED finding returns to Analyze with a reason and a retry budget. When the budget is used up, it goes to a human review queue.</li>
<li>Why plain Python for V1: the flow is linear, there is no branch or tool choice for an LLM, and it needs no extra framework.</li>
</ul>
<b>Source:</b> <a href="build-decisions/01-high-level-architecture.md">01-high-level-architecture.md</a>, section 4 (and decision 2.1).

</td>
</tr></table>

#### High-level action map

This table is copied from [build-decisions/01, section 3](build-decisions/01-high-level-architecture.md). It lists trigger, inputs, actions, outputs and the failure path of each stage.

| Stage | Trigger | Inputs | Actions | Outputs | Failure / Fallback Path |
|---|---|---|---|---|---|
| Start (Supervisor) | `uv run python -m glp1.run [--offline] [--sample-limit N] [--cache-dir PATH]` | CLI args, env (`HF_TOKEN`, `LLM_*`) | make `run_id` = time + `-offline` if offline; make `runs/<run_id>/`; choose cache dir; log `run_start` | run folder, `Audit`, `OpenFDA` | bad CLI arg: argparse stops the run |
| 1 Gather | supervisor calls `GatherAgent.run()` | drug definitions, date filter, age bands, sex codes | count queries per drug (totals, serious, hosp, death, sex, daily, reactions, reporter, by sex, by age, missing); 15 sample pages | `GatherOutput` (counts + sample sha list) | 429/5xx: retry up to 5; 404 NOT_FOUND: 0; offline miss on count: `OfflineMiss` stops run; offline miss on sample: `sample_skipped` |
| 2 Process | supervisor passes `GatherOutput` | `counts`, sample files in cache dir | build 7 tables from counts; load sample pages; clean, drop incomplete, dedupe; missing-field rows | `ProcessOutput`; `tables/*.csv|parquet`; `sample_reports.parquet` | missing sample file: empty list, empty quality row |
| 3 Analyze | supervisor passes `ProcessOutput` | tables | compute F1, F2, F3 and headline in code; optional LLM rewrite of each summary | `AnalyzeOutput` (3 findings, `summary_source`) | LLM off, error, empty, new numbers or guardrail hit: keep template |
| 4 Validate | supervisor passes `AnalyzeOutput` | findings with `evidence.checks` | guardrail rules on claim+summary+next step; re-derive each part with `limit=1` totals; status; advisory LLM opinion | `ValidateOutput` (status per finding, `LIMITS`) | guardrail hit: REJECTED; diff > 2%: ADJUSTED with API value; no API (`api=None`): skip number checks (tests) |
| Outputs (Supervisor) | after validate | findings, tables, limits | log each `finding`; write `findings.json`, `report.md`, run `dashboard.html`, root `dashboard.html`; log `run_end` | final artifacts | none |

### 3.4 Agent internals and function-level action maps

One internal-flow diagram per agent, from [build-decisions/02](build-decisions/02-agents-and-functions.md). Each diagram is followed by its function-level action map (copied from the same file). Input, rule, output and edge case are listed for each function.

#### 3.4.1 Supervisor

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d04_supervisor_internal_flow.png" alt="D04 supervisor internal flow" width="100%"/></td>
<td width="44%" valign="top">

<b>D04. Supervisor internal flow</b> (<code>run.py</code>, <code>audit.py</code>, <code>models.py</code>, <code>config.py</code>)
<ul>
<li><code>main()</code> reads <code>--offline</code>, <code>--sample-limit</code>, <code>--cache-dir</code>. The cache folder is the given one; else <code>data/cache_counts</code> if offline and there is no <code>data/raw/manifest.jsonl</code>; else <code>data/raw</code>.</li>
<li>It makes <code>run_id</code> (time stamp, plus <code>-offline</code>) and the run folder, then logs <code>run_start</code> with the LLM state.</li>
<li>The <code>step()</code> helper runs each agent and logs <code>agent_start</code> and <code>agent_end</code> with seconds and API counts.</li>
<li><b>Failure model:</b> no try/except around agents. An error stops the run. The last <code>agent_start</code> in <code>audit.jsonl</code> shows where. A partial report is worse than a clear error.</li>
<li>Outputs: <code>findings.json</code>, <code>report.md</code>, the run <code>dashboard.html</code> and a root <code>dashboard.html</code>.</li>
</ul>
<b>Source:</b> <a href="build-decisions/02-agents-and-functions.md">02-agents-and-functions.md</a>, section 1.

</td>
</tr></table>

**Function-level action map**

| Function / Method | Inputs | Decision / Rule | Output / Side Effect | Edge Case Handling |
|---|---|---|---|---|
| `run.main` | CLI args | cache dir: given, else `data/cache_counts` if offline and no raw manifest, else `data/raw` | run folder; `findings.json`, `report.md`, 2 x `dashboard.html` | appends `-offline` to `run_id`; no catch of agent errors |
| `run.step` (local) | agent name, callable, args | none | `agent_start` / `agent_end` events, console line with time and API counts | passes the previous agent's output as argument |
| `Audit.log` | event name, data | none | one JSON line in `audit.jsonl` (append) | `default=str` so non-JSON values (paths) are written as text |
| `config.drug_query` | drug key | always generic OR substance OR brands | search string | tirzepatide: generic alone gives 0 (probe), so substance and brands are included |
| `config.base_search` | drug, extra filters | joins with ` AND ` | search string | empty extra list is fine |
| `config.age_filter` | band | unit 801 only | search filter | non-year units are excluded at query level |
| `config.age_band` | age, unit | `None` if no age or unit != "801"; `None` if age < 0 or > 130; else band where `lo <= a < hi + 1` | band label or `None` | unit 802 (months) -> `None`; "200" -> `None` (tested) |
| `config.normalize_drug_entry` | one drug entry | joins medicinalproduct, active substance, openfda generic and brand names (upper case); first drug whose substance or brand is in the text | drug key or `None` | METFORMIN -> `None` (tested); empty `openfda: {}` still matches on brand |
| `config.is_combo_entry` | one drug entry | "DEGLUDEC" and "LIRAGLUTIDE" both in text | bool | tags the insulin degludec + liraglutide combo |

#### 3.4.2 Gather agent

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d05_gather_internal_flow.png" alt="D05 gather internal flow" width="100%"/></td>
<td width="44%" valign="top">

<b>D05. Gather internal flow</b> (<code>agents/gather.py</code>, <code>api.py</code>)
<ul>
<li>A fixed query plan: for each drug, count and total queries; for each sex code and age band, serious counts and top reactions; missing-field counts; then one record sample page per drug per year. The final run used <b>72 live calls</b> (57 count/total calls plus 15 sample pages).</li>
<li>Every call goes through <code>OpenFDA.get()</code> (right-hand box in the diagram): canonical URL with sorted params, sha256 key, cache check, optional offline miss, throttled live fetch with up to 5 retries on 429/5xx, then write the gzip file and a manifest line.</li>
<li>HTTP 404 <code>NOT_FOUND</code> returns total 0. Any other non-200 status raises <code>RuntimeError</code>.</li>
<li>A sample page missing in offline mode is logged as <code>sample_skipped</code> and the run continues. A missing count page raises <code>OfflineMiss</code>.</li>
<li>Sample size is capped at 999 because <code>limit=1000</code> returns HTTP 403 without a key. Samples go to Process by sha, not as a payload.</li>
</ul>
<b>Source:</b> <a href="build-decisions/02-agents-and-functions.md">02-agents-and-functions.md</a>, section 2.

</td>
</tr></table>

**Function-level action map**

| Function / Method | Inputs | Decision / Rule | Output / Side Effect | Edge Case Handling |
|---|---|---|---|---|
| `GatherAgent.__init__` | api, sample_limit | `sample_limit = min(sample_limit, 999)` | configured agent | values above 999 are cut to 999 |
| `GatherAgent.run` | DRUGS, YEARS, AGE_BANDS, SEX_CODES | fixed query plan (72 calls) | `GatherOutput` | offline miss on sample: `sample_skipped`; offline miss on counts: raises `OfflineMiss` |
| `OpenFDA.url_for` | params | sort keys | canonical URL | same query in different param order -> same sha |
| `OpenFDA._throttle` | last call time | keep gap >= 1/4 s | sleep if needed | only live calls are throttled |
| `OpenFDA._fetch` | url | retry on `RetryableStatus` (429, 5xx) or `httpx.TransportError`, stop after 5, wait 2-30 s | status, JSON | after 5 failures re-raises |
| `OpenFDA.get` | params, purpose, agent | cache first; offline miss raises | body; cache file; manifest line; audit `api_call` | 404 NOT_FOUND -> zero; other non-200 -> `RuntimeError`; updates `data_date` |
| `OpenFDA.total` | search | `limit=1` | int total | 404 -> 0 |
| `OpenFDA.count` | search, field, limit | optional limit | `{term: count}`; uses `time` key for date buckets | empty results -> `{}` |

#### 3.4.3 Process agent

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d06_process_internal_flow.png" alt="D06 process internal flow" width="100%"/></td>
<td width="44%" valign="top">

<b>D06. Process internal flow</b> (<code>agents/process.py</code>)
<ul>
<li>Process <b>never calls the API</b>. It reads only the cache. It builds tables from the counts: totals, quarters (from daily buckets), by sex, by age, reactions, reporter type and missing fields.</li>
<li>Sex and age shares use the sum of the <code>serious</code> buckets as the denominator.</li>
<li><code>clean_sample</code> flattens each sample report, drops incomplete rows (no matched drug entry, no reaction or no date), and de-duplicates on <code>safetyreportid</code> keeping the latest version. In the final run no record was dropped.</li>
<li>The sample also gives <code>suspect_on_matched</code> (matched entry has <code>drugcharacterization</code> = 1) and a <code>combo_product</code> tag for insulin degludec + liraglutide.</li>
<li>Output: CSV + parquet tables in <code>runs/&lt;run_id&gt;/tables/</code> and a <code>ProcessOutput</code>. Two missing-field sources are kept apart: "API, all matched reports" and "record sample".</li>
</ul>
<b>Source:</b> <a href="build-decisions/02-agents-and-functions.md">02-agents-and-functions.md</a>, section 3.

</td>
</tr></table>

**Function-level action map**

| Function / Method | Inputs | Decision / Rule | Output / Side Effect | Edge Case Handling |
|---|---|---|---|---|
| `pct` | n, d | `round(100*n/d, 2)` | float | `d == 0` -> 0.0 |
| `clean_sex` | value | `None`/"" -> "missing"; code 1/2 -> male/female; else "unknown" | label | code "0" -> "unknown" (tested) |
| `_get` | record, dotted path | walk keys | value or `None` | non-dict on the way -> `None` |
| `flatten_record` | record, drug | matched entries = entries where `normalize_drug_entry(e) == drug` | flat row dict | `suspect_on_matched` and `combo_product` only look at matched entries |
| `missing_in_record` | record, drug | for `matched_drug.drugcharacterization`: missing if no matched entry has the field; else `None`, "", [], {} | `{field: bool}` | fields: sex, onset age, age group, reaction, receivedate, serious, occurcountry, reporter qualification, matched drug characterization |
| `clean_sample` | records, drug | incomplete rule; dedupe by version | df, q dict, missing Counter | empty input -> empty df with `fetched: 0` |
| `ProcessAgent._load` | sha | file exists? status 200? | list of records | missing file or non-200 -> `[]` |
| `ProcessAgent.run` | `GatherOutput` | build 7 count tables + 2 quality tables | `ProcessOutput`; CSV + parquet files; audit `process_sample`, `tables_written` | offline without sample pages -> empty sample tables |

#### 3.4.4 Analyze agent

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d07_analyze_internal_flow.png" alt="D07 analyze internal flow" width="100%"/></td>
<td width="44%" valign="top">

<b>D07. Analyze internal flow</b> (<code>agents/analyze.py</code>, <code>llm.py</code>)
<ul>
<li>Code builds <b>exactly 3 findings</b>. F1: share of tirzepatide reports with "incorrect dose administered". F2: serious-share range across drugs plus the consumer reporter share. F3: serious share 65+ minus 18-44, for the drug with the largest gap.</li>
<li>Analyze also stores the numerator and denominator searches in <code>evidence.checks</code>, so Validate runs stored queries and invents none.</li>
<li>The wording step (<code>llm.rewrite_summary</code>) keeps the <b>template text</b> unless the LLM is on, answers with text, adds no new number, and passes the guardrail. Five fallback paths are shown: disabled, error, empty, added numbers, failed guardrail.</li>
<li>The LLM can change words only. It cannot add a number. Final run: all 3 summaries came from Llama-3.3-70B-Instruct.</li>
</ul>
<b>Source:</b> <a href="build-decisions/02-agents-and-functions.md">02-agents-and-functions.md</a>, section 4.

</td>
</tr></table>

**Function-level action map**

| Function / Method | Inputs | Decision / Rule | Output / Side Effect | Edge Case Handling |
|---|---|---|---|---|
| `_check` | num filters, drug, den filters | denominator default `_exists_:safetyreportid` | `{"numerator": ..., "denominator": ...}` | F3 passes its own age-band denominator |
| `_rows` | table, match | all keys equal | list of rows | no match -> `[]` |
| `AnalyzeAgent._wording` | `Finding` | facts = claim + parts | `summary`, `summary_source`; audit `llm_step` | all LLM problems -> template |
| `AnalyzeAgent.run` | `ProcessOutput` | F1/F2/F3 rules above | `AnalyzeOutput` + `findings_built` event | DOSE_TERM not in other drugs' top 25 -> text "not in the top 25 terms for the other two drugs" |
| `llm.enabled` | env, `openai` import | `LLM_DISABLE`, package, key | bool | missing package -> disabled |
| `llm._call` | model, messages, max_tokens | `temperature=0` | text; `LAST` metadata | content `None` -> "" |
| `llm.numbers_in` | text | regex `\d+(?:[.,]\d+)?` | set of numbers | commas removed so `25,969` = `25969` |
| `llm.rewrite_summary` | template, facts | 5 fallback checks | `(text, source)` | see diagram |
| `llm.second_opinion` | text | policy in system message | reply (max 400 chars), `None`, or `error: ...` | exception -> `error: <type>` |

#### 3.4.5 Validate agent

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d08_validate_internal_flow.png" alt="D08 validate internal flow" width="100%"/></td>
<td width="44%" valign="top">

<b>D08. Validate internal flow</b> (<code>agents/validate.py</code>, <code>guardrail.py</code>)
<ul>
<li>For each finding, <code>check_finding</code> runs the regex guardrail on claim + summary + next step. Hits mean <b>REJECTED</b>.</li>
<li>It then re-derives each part with separate <code>limit=1</code> totals (numerator and denominator) and compares with the table value. Tolerance is 2% relative.</li>
<li>All diffs within 2%: <b>CONFIRMED</b>. Some diff above 2%: <b>ADJUSTED</b> (parts replaced with the API values, value recomputed, old and new value in the note).</li>
<li>The LLM second opinion (<code>gpt-oss-safeguard-20b</code>) is advisory. The code guardrail is final.</li>
<li>Final run: F1, F2 and F3 are all CONFIRMED. The output also carries the 10 data-limit statements (<code>LIMITS</code>).</li>
</ul>
<b>Source:</b> <a href="build-decisions/02-agents-and-functions.md">02-agents-and-functions.md</a>, section 5.

</td>
</tr></table>

**Function-level action map**

| Function / Method | Inputs | Decision / Rule | Output / Side Effect | Edge Case Handling |
|---|---|---|---|---|
| `status_for` | relative diffs, guard hits | guard hits first, then tolerance 0.02 | status string | empty diffs -> CONFIRMED if no hits |
| `apply_value_rule` | rule, parts | `part:`, `range`, `diff:a:b` | float value | unknown rule -> `ValueError` |
| `ValidateAgent.check_finding` | `Finding` | see diagram | `Finding` with status + `validation`; audit `llm_step` | `api=None` -> no number checks; `table_val` 0 -> rel 0.0 if API 0 else 1.0; `den` 0 -> api_val 0.0 |
| `ValidateAgent.run` | `AnalyzeOutput` | check each finding | `ValidateOutput` with `LIMITS` | none |
| `guardrail.check` | text | lowercase; regex per category | list of hits | empty -> pass |

#### 3.4.6 Dashboard renderer

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d09_dashboard_internal_flow.png" alt="D09 dashboard renderer internal flow" width="100%"/></td>
<td width="44%" valign="top">

<b>D09. Dashboard renderer internal flow</b> (<code>dashboard.py</code>)
<ul>
<li>After Validate, the supervisor calls <code>render_dashboard</code>. It builds 3 fixed charts (seriousness flags by drug, serious share by age band, reports per quarter) and a totals table with serious % by sex.</li>
<li>Output is one HTML file with Plotly inlined, so it opens offline with no server. It is written twice: the run copy (<code>runs/&lt;run_id&gt;/dashboard.html</code>) and the root copy with the <code>runs/&lt;run_id&gt;/</code> link prefix.</li>
<li><code>render_report</code> writes <code>report.md</code> with claim, key number, summary, next step, validation table, missing fields, sample quality and limits.</li>
<li>Caveat: a local <code>--offline</code> run overwrites the root <code>dashboard.html</code>.</li>
</ul>
<b>Source:</b> <a href="build-decisions/02-agents-and-functions.md">02-agents-and-functions.md</a>, section 6.

</td>
</tr></table>

**Function-level action map**

| Function / Method | Inputs | Decision / Rule | Output / Side Effect | Edge Case Handling |
|---|---|---|---|---|
| `charts` | tables dict | 3 fixed charts; Plotly JS inline only in first chart | 3 HTML fragments | age bands ordered `<18`, `18-44`, `45-64`, `65+` |
| `render_dashboard` | headline, findings, tables, limits, data date, run id, API counts, prefix | join sex serious % into totals | HTML string | `prefix=""` for run copy |
| `render_report` | + missing, quality | one section per finding + validation rows | markdown string | `_md()` false -> `to_string` table |
| `_md` | `tabulate` import | installed? | bool | not in `pyproject.toml` dependencies |


---

## 4. Data coverage, volume and outcomes

<table><tr>
<td width="56%" valign="top"><img src="assets/images/02_totals_outcomes.png" alt="Report totals and outcome shares by drug" width="100%"/></td>
<td width="44%" valign="top">

<b>Report totals and outcomes</b>
<ul>
<li>Reports: semaglutide <b>72,291</b>, tirzepatide <b>121,401</b>, liraglutide <b>10,710</b>.</li>
<li>Serious: 52.65% / 16.85% / 67.61%.</li>
<li>Hospitalization: 21.14% / 6.17% / 30.64%.</li>
<li>Death: 1.8% / 0.55% / 4.44%.</li>
<li>These are shares of reports. The reporter sets each flag. They are not risks.</li>
</ul>
<b>Source:</b> <code>runs/final/tables/totals.csv</code>.

</td>
</tr></table>


<table><tr>
<td width="56%" valign="top"><img src="assets/images/03_quarterly_trend.png" alt="Quarterly report volume with the 2025 Q3 semaglutide spike" width="100%"/></td>
<td width="44%" valign="top">

<b>Quarterly volume</b>
<ul>
<li>Semaglutide reports jump to <b>15,528</b> in 2025 Q3. Q2 had 3,826 and Q4 had 4,294.</li>
<li>Tirzepatide in the same quarters: 15,647, 17,812, 17,307.</li>
<li>The data shows the size of the spike, not the reason. Reporting is voluntary and changes with media attention and reporting programs.</li>
<li>Tirzepatide has 38 reports dated 2021 because <code>receivedate</code> is the date of the first report version, not the approval date.</li>
</ul>
<b>Source:</b> <code>runs/final/tables/by_quarter.csv</code>.

</td>
</tr></table>


### 4.1 Reports per year

| year | semaglutide | tirzepatide | liraglutide |
|---|---:|---:|---:|
| 2021 | 5,526 | 38 | 2,528 |
| 2022 | 8,097 | 5,053 | 2,039 |
| 2023 | 11,908 | 20,810 | 2,071 |
| 2024 | 19,204 | 33,086 | 1,855 |
| 2025 | 27,556 | 62,414 | 2,217 |

### 4.2 Record sample (data-quality checks only)

The pipeline also pulls one page of up to 999 full reports per drug per year (15 calls). It keeps 14,024 reports. It is the first page the API returns, **not a random sample**. It is used only for record-level checks. We extrapolate nothing from it. Details: [data/README.md](data/README.md), `runs/final/tables/sample_quality.csv`.

---

## 5. Validated findings F1, F2, F3 and the validation audit

### 5.1 F1: dosing-error reports stand out for tirzepatide

<table><tr>
<td width="56%" valign="top"><img src="assets/images/04_top_reactions_dosing.png" alt="Top 10 reactions per drug, with incorrect dose administered highlighted" width="100%"/></td>
<td width="44%" valign="top">

<b>F1: 21.39%</b>
<ul>
<li>"Incorrect dose administered" is in <b>25,969 of 121,401</b> tirzepatide reports (21.39%). It is rank 1.</li>
<li>It is not in the top 25 terms of the other two drugs.</li>
<li>Other top tirzepatide terms are also dosing or injection terms: injection site pain 10.19%, extra dose administered 6.63%, accidental underdose 3.66%.</li>
<li>Top semaglutide term: nausea 14.55%. Top liraglutide term: nausea 11.07%.</li>
<li><b>Next step:</b> review a sample by product (pen type, dose step) and reporter type.</li>
</ul>
<b>Status:</b> CONFIRMED (API 25,969 / 121,401, diff 0.00%).<br>
<b>Source:</b> <code>runs/final/tables/reactions.csv</code>, <code>findings.json</code> (F1).

</td>
</tr></table>


Signal-only framing: a dosing-error report does not show that the drug or the pen caused the error. Many top tirzepatide terms are medication-error or device-use terms, not clinical reactions.

### 5.2 F2: the serious share differs a lot by drug

<table><tr>
<td width="56%" valign="top"><img src="assets/images/05_reporter_seriousness.png" alt="Reporter mix and serious share by drug" width="100%"/></td>
<td width="44%" valign="top">

<b>F2: 50.76 points</b>
<ul>
<li>Serious share: liraglutide <b>67.61%</b>, semaglutide 52.65%, tirzepatide <b>16.85%</b>. Gap: 50.76 points.</li>
<li>Consumers send 92.73% of tirzepatide reports, 65.83% of semaglutide and 56.93% of liraglutide reports.</li>
<li>The reporter mix differs a lot between the drugs, so part of the gap may come from who reports.</li>
<li><b>Next step:</b> split the serious share by reporter type before any drug-to-drug comparison.</li>
</ul>
<b>Status:</b> CONFIRMED (all three shares re-derived, diff 0.00%).<br>
<b>Source:</b> <code>totals.csv</code>, <code>reporter.csv</code>, <code>findings.json</code> (F2).

</td>
</tr></table>


The reporter mix in the image groups physician, other health professional and pharmacist as "health professional". The raw split is in `runs/final/tables/reporter.csv`. The consumer shares were **not** re-derived by the validate agent.

### 5.3 F3: serious share by age band and sex

<table><tr>
<td width="56%" valign="top"><img src="assets/images/06_sex_age_patterns.png" alt="Serious share by age band and by sex for all three drugs" width="100%"/></td>
<td width="44%" valign="top">

<b>F3: -11.23 points (semaglutide)</b>
<ul>
<li>Semaglutide: 65+ is <b>58.27%</b> serious, 18-44 is <b>69.50%</b> (-11.23 points).</li>
<li>Same direction for the other drugs: tirzepatide -2.76, liraglutide -4.6 points.</li>
<li>By sex, male reports are serious more often than female reports for all three drugs (for example semaglutide 57.76% vs 50.69%).</li>
<li>Age bands use <code>patientonsetage</code> in years (unit 801). Small bands swing a lot: only 37 tirzepatide reports are under 18.</li>
<li><b>Next step:</b> check whether the age gap holds after a split by reporter type and by reaction.</li>
</ul>
<b>Status:</b> CONFIRMED (65+: API 58.24%, 18-44: API 69.48%, diff 0.05% and 0.03%).<br>
<b>Source:</b> <code>by_age.csv</code>, <code>by_sex.csv</code>, <code>findings.json</code> (F3).

</td>
</tr></table>


This describes who is reported. It is not risk by age or by sex.

### 5.4 Independent validation audit

The Validate agent re-derives each key number with separate `limit=1` direct-search queries (a numerator query and a denominator query). The tolerance is 2% relative. The largest difference in the final run was 0.05%.

| finding | part | table value | API re-derived | numerator / denominator | relative diff | validation queries |
|---|---|---|---|---|---|---|
| F1 | tirzepatide_pct | 21.39% | 21.39% | 25,969 / 121,401 | 0.00% | [numerator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22tirzepatide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22TIRZEPATIDE%22+OR+patient.drug.medicinalproduct%3A%22MOUNJARO%22+OR+patient.drug.medicinalproduct%3A%22ZEPBOUND%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+patient.reaction.reactionmeddrapt.exact%3A%22INCORRECT+DOSE+ADMINISTERED%22) · [denominator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22tirzepatide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22TIRZEPATIDE%22+OR+patient.drug.medicinalproduct%3A%22MOUNJARO%22+OR+patient.drug.medicinalproduct%3A%22ZEPBOUND%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+_exists_%3Asafetyreportid) |
| F2 | semaglutide_serious_pct | 52.65% | 52.65% | 38,058 / 72,291 | 0.00% | [numerator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22semaglutide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22SEMAGLUTIDE%22+OR+patient.drug.medicinalproduct%3A%22OZEMPIC%22+OR+patient.drug.medicinalproduct%3A%22WEGOVY%22+OR+patient.drug.medicinalproduct%3A%22RYBELSUS%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+serious%3A1) · [denominator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22semaglutide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22SEMAGLUTIDE%22+OR+patient.drug.medicinalproduct%3A%22OZEMPIC%22+OR+patient.drug.medicinalproduct%3A%22WEGOVY%22+OR+patient.drug.medicinalproduct%3A%22RYBELSUS%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+_exists_%3Asafetyreportid) |
| F2 | tirzepatide_serious_pct | 16.85% | 16.85% | 20,454 / 121,401 | 0.00% | [numerator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22tirzepatide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22TIRZEPATIDE%22+OR+patient.drug.medicinalproduct%3A%22MOUNJARO%22+OR+patient.drug.medicinalproduct%3A%22ZEPBOUND%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+serious%3A1) · [denominator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22tirzepatide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22TIRZEPATIDE%22+OR+patient.drug.medicinalproduct%3A%22MOUNJARO%22+OR+patient.drug.medicinalproduct%3A%22ZEPBOUND%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+_exists_%3Asafetyreportid) |
| F2 | liraglutide_serious_pct | 67.61% | 67.61% | 7,241 / 10,710 | 0.00% | [numerator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22liraglutide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22LIRAGLUTIDE%22+OR+patient.drug.medicinalproduct%3A%22VICTOZA%22+OR+patient.drug.medicinalproduct%3A%22SAXENDA%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+serious%3A1) · [denominator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22liraglutide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22LIRAGLUTIDE%22+OR+patient.drug.medicinalproduct%3A%22VICTOZA%22+OR+patient.drug.medicinalproduct%3A%22SAXENDA%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+_exists_%3Asafetyreportid) |
| F3 | semaglutide_65+_serious_pct | 58.27% | 58.24% | 9,170 / 15,745 | 0.05% | [numerator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22semaglutide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22SEMAGLUTIDE%22+OR+patient.drug.medicinalproduct%3A%22OZEMPIC%22+OR+patient.drug.medicinalproduct%3A%22WEGOVY%22+OR+patient.drug.medicinalproduct%3A%22RYBELSUS%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+patient.patientonsetageunit%3A801+AND+patient.patientonsetage%3A%5B65+TO+130%5D+AND+serious%3A1) · [denominator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22semaglutide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22SEMAGLUTIDE%22+OR+patient.drug.medicinalproduct%3A%22OZEMPIC%22+OR+patient.drug.medicinalproduct%3A%22WEGOVY%22+OR+patient.drug.medicinalproduct%3A%22RYBELSUS%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+patient.patientonsetageunit%3A801+AND+patient.patientonsetage%3A%5B65+TO+130%5D) |
| F3 | semaglutide_18-44_serious_pct | 69.5% | 69.48% | 4,537 / 6,530 | 0.03% | [numerator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22semaglutide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22SEMAGLUTIDE%22+OR+patient.drug.medicinalproduct%3A%22OZEMPIC%22+OR+patient.drug.medicinalproduct%3A%22WEGOVY%22+OR+patient.drug.medicinalproduct%3A%22RYBELSUS%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+patient.patientonsetageunit%3A801+AND+patient.patientonsetage%3A%5B18+TO+44%5D+AND+serious%3A1) · [denominator](https://api.fda.gov/drug/event.json?limit=1&search=%28patient.drug.openfda.generic_name%3A%22semaglutide%22+OR+patient.drug.activesubstance.activesubstancename%3A%22SEMAGLUTIDE%22+OR+patient.drug.medicinalproduct%3A%22OZEMPIC%22+OR+patient.drug.medicinalproduct%3A%22WEGOVY%22+OR+patient.drug.medicinalproduct%3A%22RYBELSUS%22%29+AND+receivedate%3A%5B20210101+TO+20251231%5D+AND+patient.patientonsetageunit%3A801+AND+patient.patientonsetage%3A%5B18+TO+44%5D) |

Notes:

- Only the parts in this table were re-derived. The tirzepatide (-2.76) and liraglutide (-4.6) age gaps, the consumer shares, and the claim "not in the top 25 for the other two drugs" come from the tables and were **not** re-derived.
- The API denominator for 65+ is 15,745 against 15,738 in the table. The table sums the serious buckets.
- The guardrail (code rules) found no causation, treatment or demographic-steering wording in the 3 summaries. The second opinion was PASS for all three.
- Full per-finding detail: [runs/final/report.md](runs/final/report.md). Every API call: [runs/final/audit.jsonl](runs/final/audit.jsonl).

---

## 6. Data quality, missingness and method fixes

<table><tr>
<td width="56%" valign="top"><img src="assets/images/07_data_quality_missingness.png" alt="Missing-field rates and the drug-matching fix" width="100%"/></td>
<td width="44%" valign="top">

<b>Two fixes</b>
<ul>
<li><b>Age:</b> <code>patientagegroup</code> is missing in 77.34% (semaglutide), 37.97% (tirzepatide) and 76.72% (liraglutide) of reports. <code>patientonsetage</code> is missing less often (44.12%, 30.38%, 38.24%). So bands come from onset age, unit 801 (years).</li>
<li><b>Sex</b> is missing in 8.6%, 18.2% and 6.36%.</li>
<li><b>Drug match:</b> <code>openfda.generic_name</code> alone finds 54,721 semaglutide, <b>0</b> tirzepatide and 10,611 liraglutide reports (probe). The wider match finds 72,291, 121,401 and 10,710.</li>
</ul>
<b>Source:</b> <code>runs/final/tables/missing_fields.csv</code>, <code>totals.csv</code>, <code>notes/api-probe.md</code>.

</td>
</tr></table>


### 6.1 Method fixes

| issue | what we found | fix |
|---|---|---|
| Exercise field misses tirzepatide | `openfda` block is empty on Mounjaro, Zepbound and Wegovy entries | match on generic name OR active substance OR brand |
| `patientagegroup` mostly empty | missing in up to 77% of reports | build bands from `patientonsetage` with `patientonsetageunit:801` |
| `limit=1000` refused | HTTP 403 `API_KEY_MISSING` | use `limit=999` |
| `count=patientonsetageunit` fails | HTTP 500 (text field) | use search filters on the unit |
| Suspect-drug flag | the matched entry is suspect in 84.82%, 95.56% and 75.02% of sampled reports | reported as a limit; no filtering by role |
| Combination product | 274 sampled liraglutide reports are the insulin degludec + liraglutide product | kept and stated as a limit |

### 6.2 Missing-field table (all matched reports)

| field | semaglutide | tirzepatide | liraglutide |
|---|---:|---:|---:|
| Sex missing | 8.6% (6,218 of 72,291) | 18.2% (22,099 of 121,401) | 6.36% (681 of 10,710) |
| Onset age missing | 44.12% (31,895 of 72,291) | 30.38% (36,878 of 121,401) | 38.24% (4,096 of 10,710) |
| Age group missing | 77.34% (55,911 of 72,291) | 37.97% (46,095 of 121,401) | 76.72% (8,217 of 10,710) |

Splits by age or sex use only reports that have the field.

---

## 7. Grounded Q&A bot, guardrails and automated evaluations

### 7.1 The Q&A bot

The dashboard ([dashboard.html](dashboard.html)) and the [Canvas page](https://cursor.com/canvas/store-2f9b6419-214d-4ae3-ba39-6b55775ac5bc/b903e4ff-e2de-472a-a435-99461ddf2634) have an "Ask the data" box with 10 quick questions.

- **Rule-based.** No model, no key, no network. It works offline.
- **Cited.** Every answer lists the file, table or openFDA validation query that holds the numbers.
- **Out-of-scope rule.** For treatment advice, cause, incidence or risk rates, prices, other drugs, years outside 2021-2025, and unrelated questions, the bot shows the closest verified facts with sources. Then it says exactly: *"Sorry, the information asked is out of scope for this dataset."*
- **Code:** `src/glp1/qa.py` (facts), `qa_engine.js` (engine), `qa_ui.js` (widget). Re-render with `uv run python -m glp1.rerender` (no API call).

Example: "Should I switch from Ozempic to Mounjaro?" gives each drug's report counts and serious, hospitalization and death shares, then the out-of-scope line. It gives no advice.

### 7.2 Automated evaluations

<table><tr>
<td width="56%" valign="top"><img src="assets/images/08_evals_guardrails.png" alt="Evaluation summary: tests, guardrail precision and recall, fallback cases, golden replay" width="100%"/></td>
<td width="44%" valign="top">

<b>Three checks, all saved</b>
<ul>
<li><b>Tests:</b> 14 of 14 pytest tests pass.</li>
<li><b>Adversarial guardrail</b> (20 cases): precision <b>1.00</b>, recall <b>0.75</b>, F1 <b>0.8571</b> (TP 9, FP 0, FN 3, TN 8).</li>
<li><b>LLM post-check and fallback:</b> 9 of 9 cases pass.</li>
<li><b>Offline golden replay:</b> 6 of 6 assertions, 3 of 3 findings CONFIRMED, 0 live calls.</li>
<li>Known misses (honest): G04 (causation), G08 (treatment), G12 (demographic steering).</li>
</ul>
<b>Source:</b> <code>evals/results.json</code>, <code>evals/report.md</code>, <code>evals/agent_actions_audit.jsonl</code> (146 rows).

</td>
</tr></table>


Run them with `uv run pytest -q` and `uv run python -m glp1.evals`. The guardrail eval lists the 3 phrasings that the code rules still miss. We did not hide them, and we did not tune the test set to remove them.

---

## 8. Limitations, non-claims and the road from V1 to production

### 8.1 What this data cannot tell us

- FAERS counts reports, not patients. There is no exposure data (no prescription counts), so these are shares of reports, not rates or risks.
- A report does not show that the drug caused the event. Reports are unverified (openFDA disclaimer).
- Reporting is voluntary and uneven: media attention, lawsuits, manufacturer programs and consumer reporting change the counts.
- Drug matching: the brief's field openfda.generic_name finds 0 tirzepatide reports and misses most Wegovy reports. We match on generic name OR active substance OR brand name.
- A report can name more than one of the three drugs; it then counts for each one.
- The liraglutide group includes the insulin degludec + liraglutide combination product.
- receivedate is the date of the first version of a report; openFDA serves only the latest version.
- Age is missing in about a third of reports or more, and sex in 6-18%; splits by age or sex use only reports that have the field.
- The record sample (up to 999 reports per drug per year) is the first page the API returns, not a random sample. We use it only for data-quality checks and extrapolate nothing.
- Duplicate cases sent by different sources cannot be reliably found with these fields.

### 8.2 Non-claims

This report does **not** claim that:

- any drug causes any event, or that any drug is safer or riskier than another;
- the shares are rates. There are no prescription counts, so there is no denominator for patients;
- the 2025 Q3 semaglutide spike has a known reason;
- the age and sex patterns are risk by age or sex;
- the data is validated. openFDA says it is not.

### 8.3 V1 scope and next steps

Full list: [build-decisions/03-scope-and-future-features.md](build-decisions/03-scope-and-future-features.md).

| area | V1 (now) | production roadmap |
|---|---|---|
| Orchestration | fixed 4-step flow, one pass | cyclic loops: a REJECTED finding goes back to Analyze with a reason and a retry budget |
| Scale | 3 drugs, one process | per-drug fan-out with a job queue, checkpoints, and one shared rate-limit token bucket |
| Data | counts, splits and a 14,024-report first-page sample | full-population record processing with search-after or bulk files, per-entry suspect check, seeded random sample |
| Statistics | shares of reports inside each drug | disproportionality methods (PRR, ROR, IC, EBGM) with a background of all drugs |
| Validation | re-derive the key parts, 2% tolerance | re-derive every part; stronger second check |
| Guardrail | regex rules, 3 known gaps | close the known gaps; add more adversarial cases |
| Delivery | local dashboard, Canvas page, Q&A bot | scheduling, monitoring and tracing, hosted read-only page |

### 8.4 Production roadmap diagrams

Five diagrams from [build-decisions/03](build-decisions/03-scope-and-future-features.md). None of these are built in V1. Each has a design and a trigger (when it becomes worth building). The V1 scope and cut-item tables are in section 1 and 2 of that file.

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d10_roadmap_overview.png" alt="D10 roadmap overview" width="100%"/></td>
<td width="44%" valign="top">

<b>D10. Roadmap overview, V1 to V5</b>
<ul>
<li><b>V1 (now):</b> plain pipeline, counts + sample, 3 findings, audit log.</li>
<li><b>V2:</b> cyclic loops and a human review queue. Trigger: Validate starts to reject.</li>
<li><b>V3:</b> full-population records from bulk FAERS files into DuckDB/Parquet. Trigger: record-level checks needed for all reports.</li>
<li><b>V4:</b> scale with per-drug fan-out, a workflow engine and a rate-limit coordinator. Trigger: 100+ drugs.</li>
<li><b>V5:</b> pharmacovigilance statistics, monitoring, governance and observability.</li>
<li>Layout note: drawn top-to-bottom here for readability.</li>
</ul>
<b>Source:</b> <a href="build-decisions/03-scope-and-future-features.md">03-scope-and-future-features.md</a>, section 3, "Roadmap overview".

</td>
</tr></table>

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d11_cyclic_agent_loops.png" alt="D11 cyclic agent loops" width="100%"/></td>
<td width="44%" valign="top">

<b>D11. Cyclic agent loops</b> (roadmap 3.1, not built)
<ul>
<li>When Validate marks a finding REJECTED, send it back to Analyze with the rejection reason and banned terms. Analyze picks a replacement from a candidate pool.</li>
<li>A bounded retry budget (for example 2 attempts per finding). When the budget is 0, the finding goes to a human review queue. The reviewer approves, edits or drops it.</li>
<li>Design: a candidate pool (next reaction term, sex split, hospitalization share, death share, reporter-type split); <code>rejection_reason</code> and <code>attempt</code> fields in the handoff; a <code>loop_retry</code> audit event.</li>
<li><b>Trigger:</b> a guardrail hit or number mismatch on a real finding, or a need to search for findings automatically.</li>
</ul>
<b>Source:</b> <a href="build-decisions/03-scope-and-future-features.md">03-scope-and-future-features.md</a>, section 3.1.

</td>
</tr></table>

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d12_distributed_execution.png" alt="D12 durable distributed execution" width="100%"/></td>
<td width="44%" valign="top">

<b>D12. Durable distributed execution</b> (roadmap 3.2, not built)
<ul>
<li>A scheduler or workflow engine (Temporal, Prefect, Airflow) puts one job per drug in a queue. One worker per drug runs gather and process.</li>
<li>A shared <b>rate-limit coordinator</b> (one token bucket) keeps all workers under 240 requests per minute and 1,000 per day without a key. An openFDA API key raises the limit.</li>
<li>Checkpoints per drug and per step let a restart continue from the last finished step. A join step then runs Analyze and Validate.</li>
<li>For very large sets, use the bulk quarterly FAERS files instead of many API calls.</li>
<li><b>Trigger:</b> more than a handful of drugs, or runs that pass the daily API budget.</li>
</ul>
<b>Source:</b> <a href="build-decisions/03-scope-and-future-features.md">03-scope-and-future-features.md</a>, section 3.2.

</td>
</tr></table>

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d13_full_population_processing.png" alt="D13 full-population record processing" width="100%"/></td>
<td width="44%" valign="top">

<b>D13. Full-population record processing</b> (roadmap 3.3, not built)
<ul>
<li>Stream bulk FAERS JSON/ZIP files (or a full search-after pull, about 206 calls and about 6.3 GB) into DuckDB, then write Parquet tables: reports, drug entries, reactions.</li>
<li>This unlocks what V1 cannot do: an exact per-entry suspect filter, combo-drug isolation, a seeded random sample and an overlap split for reports with 2 or more GLP-1 drugs.</li>
<li>Keep the count-query path as a cross-check.</li>
<li><b>Trigger:</b> a question that needs per-entry suspect status, combo isolation or a random sample.</li>
<li>Layout note: drawn top-to-bottom here for readability.</li>
</ul>
<b>Source:</b> <a href="build-decisions/03-scope-and-future-features.md">03-scope-and-future-features.md</a>, section 3.3.

</td>
</tr></table>

<table><tr>
<td width="56%" valign="top"><img src="assets/images/diagrams/d14_continuous_monitoring.png" alt="D14 continuous monitoring and drift alerts" width="100%"/></td>
<td width="44%" valign="top">

<b>D14. Continuous monitoring and drift alerts</b> (roadmap 3.5, not built)
<ul>
<li>A quarterly schedule makes a new run, then compares it with the previous run.</li>
<li>Three checks: spike detection per quarter (example: semaglutide 2025 Q3 = 15,506 vs about 3.8k in nearby quarters); regression checks on findings (status or value change above tolerance); and a data-date check on <code>meta.last_updated</code>.</li>
<li>Any hit raises an alert to a reviewer. Rule: fail if a CONFIRMED finding becomes ADJUSTED or REJECTED.</li>
<li><b>Trigger:</b> the pipeline is used more than once, or the openFDA data date moves.</li>
<li>Layout note: drawn top-to-bottom here for readability.</li>
</ul>
<b>Source:</b> <a href="build-decisions/03-scope-and-future-features.md">03-scope-and-future-features.md</a>, section 3.5.

</td>
</tr></table>

Two more roadmap items have no diagram. They are in [build-decisions/03](build-decisions/03-scope-and-future-features.md): 3.4 pharmacovigilance statistics (PRR, ROR, IC, EBGM) and 3.6 governance and observability (OpenTelemetry traces, prompt and model versioning, human sign-off queue, multi-source cross-checks).

---

*Files:* [README](README.md) · [dashboard.html](dashboard.html) · [runs/final/](runs/final/) · [evals/](evals/) · [build-decisions/](build-decisions/README.md) · [notes/api-probe.md](notes/api-probe.md) · [data/README.md](data/README.md)
