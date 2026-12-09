# 02. Agents and functions

This file goes through each agent and module. It lists the exact functions in the code, the decisions made inside each one, an internal flow diagram, and a function-level action map.

Contents
- [1. Supervisor: `run.py`, `audit.py`, `models.py`, `config.py`](#1-supervisor-runpy-auditpy-modelspy-configpy)
- [2. Gather agent: `agents/gather.py`, `api.py`](#2-gather-agent-agentsgatherpy-apipy)
- [3. Process agent: `agents/process.py`](#3-process-agent-agentsprocesspy)
- [4. Analyze agent: `agents/analyze.py`, `llm.py`](#4-analyze-agent-agentsanalyzepy-llmpy)
- [5. Validate agent: `agents/validate.py`, `guardrail.py`](#5-validate-agent-agentsvalidatepy-guardrailpy)
- [6. Dashboard renderer: `dashboard.py`](#6-dashboard-renderer-dashboardpy)

---

## 1. Supervisor: `run.py`, `audit.py`, `models.py`, `config.py`

### Key functions and classes

| file | name | what it does |
|---|---|---|
| `run.py` | `main(argv)` | reads CLI args, chooses the cache folder, creates `run_id` and the run folder, runs the 4 agents with `step()`, logs findings, writes `findings.json`, `report.md`, run `dashboard.html` and root `dashboard.html` |
| `run.py` | `step(name, fn, *a)` (inside `main`) | logs `agent_start`, runs one agent, logs `agent_end` with `seconds`, `api_live`, `api_cache` |
| `audit.py` | `Audit.__init__(path)` | makes the folder and sets `counts = {"api_live": 0, "api_cache": 0}` |
| `audit.py` | `Audit.log(event, **data)` | appends one JSON line with `ts` (local time with offset) and `event` |
| `models.py` | `GatherOutput` | `counts`, `sample_files`, `data_date`, `api_live`, `api_cache` |
| `models.py` | `ProcessOutput` | `tables_dir`, `tables`, `missing_fields`, `sample_quality` |
| `models.py` | `Finding` | one finding: `id`, `title`, `claim`, `value`, `unit`, `parts`, `evidence`, `summary`, `next_step`, `status`, `validation`, `summary_source` |
| `models.py` | `AnalyzeOutput` | `findings`, `headline` |
| `models.py` | `ValidateOutput` | `findings`, `limits` |
| `config.py` | `drug_query(drug)` | OR of generic name, active substance and brands for one drug |
| `config.py` | `base_search(drug, *extra)` | `drug_query` + `DATE_FILTER` + extra filters, joined with ` AND ` |
| `config.py` | `age_filter(band)` | `patient.patientonsetageunit:801 AND patient.patientonsetage:[lo TO hi]` |
| `config.py` | `age_band(age, unit)` | onset age to band, or `None` |
| `config.py` | `normalize_drug_entry(entry)` | maps one `patient.drug` entry to a target drug, or `None` |
| `config.py` | `is_combo_entry(entry)` | true if the entry has both DEGLUDEC and LIRAGLUTIDE |

Constants in `config.py`: `API_URL = "https://api.fda.gov/drug/event.json"`, `DATE_FILTER = "receivedate:[20210101 TO 20251231]"`, `YEARS = [2021..2025]`, `PAGE_LIMIT = 999`, `DRUGS`, `COMBO_PRODUCTS`, `AGE_BANDS`, `SEX_CODES` (1 male, 2 female), `QUALIFICATION` (1 physician ... 5 consumer).

### Decisions inside the supervisor

| decision | choice | why |
|---|---|---|
| run identity | `run_id = time.strftime("%Y%m%d-%H%M%S")` + `-offline` if offline | each run has its own folder; offline runs are easy to spot |
| cache folder default | `data/raw`; with `--offline` and no `data/raw/manifest.jsonl`, `data/cache_counts` | a fresh clone can replay offline from the committed small cache |
| LLM state at start | `run_start` logs `llm` (enabled/disabled), `llm_base_url`, `llm_model`, `llm_guard_model` | reviewer sees which models could be used |
| failure model | no try/except around agents: an error stops the run | fail fast; a partial report is worse than a clear error. The last `agent_start` in `audit.jsonl` shows where it stopped |
| root dashboard | `(ROOT / "dashboard.html")` with `prefix=f"runs/{run_id}/"` | a quick link at the repo root that points to the latest run's audit, report and findings |

### Internal flow

```mermaid
flowchart TD
  S0["main(): parse args<br/>--offline, --sample-limit, --cache-dir"] --> S1{"--cache-dir given?"}
  S1 -- yes --> S3["use given cache dir"]
  S1 -- no --> S2{"--offline AND no<br/>data/raw/manifest.jsonl?"}
  S2 -- yes --> S2a["data/cache_counts"]
  S2 -- no --> S2b["data/raw"]
  S2a & S2b & S3 --> S4["run_id, run_dir<br/>Audit, log run_start<br/>OpenFDA(cache_dir, audit, offline)"]
  S4 --> G["step gather -> GatherOutput"]
  G --> P["step process(g) -> ProcessOutput"]
  P --> A["step analyze(p) -> AnalyzeOutput"]
  A --> V["step validate(a) -> ValidateOutput"]
  V --> F["log finding x3 (id, status, value, note)"]
  F --> W["write findings.json, report.md,<br/>runs/run_id/dashboard.html,<br/>root dashboard.html"]
  W --> E["log run_end, print findings, return run_dir"]
  G & P & A & V -- "unhandled error" --> X["run stops<br/>last agent_start in audit.jsonl"]
```

### Function-level action map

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

---

## 2. Gather agent: `agents/gather.py`, `api.py`

### Key functions and classes

| file | name | what it does |
|---|---|---|
| `gather.py` | `GatherAgent.__init__(api, sample_limit=999)` | keeps the client; `sample_limit = min(sample_limit, PAGE_LIMIT)` |
| `gather.py` | `GatherAgent.run()` | runs all count queries per drug, then the record sample per drug per year; returns `GatherOutput` |
| `api.py` | `OpenFDA.__init__(cache_dir, audit, offline=False, rate_per_s=4.0)` | sets cache, manifest path, throttle gap; no HTTP client when offline |
| `api.py` | `OpenFDA.url_for(params)` | `API_URL + "?" + urlencode(sorted(params.items()))` |
| `api.py` | `OpenFDA._throttle()` | sleeps so live calls are at most 4 per second |
| `api.py` | `OpenFDA._fetch(url)` | HTTP GET with retry (5 attempts, exponential 2-30 s) |
| `api.py` | `OpenFDA.get(params, purpose, agent)` | cache lookup, live fetch, write cache + manifest, handle 404/errors, read `meta.last_updated` as `data_date` |
| `api.py` | `OpenFDA.total(search, purpose, agent)` | `limit=1` and returns `meta.results.total` |
| `api.py` | `OpenFDA.count(search, field, purpose, agent, limit=None)` | `count=<field>`; returns `{term: count}` |
| `api.py` | `RetryableStatus`, `OfflineMiss`, `_retryable` | error types and retry filter |

### Queries per drug (final run)

| purpose (audit `purpose`) | query type | calls |
|---|---|---|
| total reports | `limit=1` total | 3 |
| serious flag / hospitalization flag / death flag | `count=serious`, `count=seriousnesshospitalization`, `count=seriousnessdeath` | 9 |
| sex | `count=patient.patientsex` | 3 |
| reports per day | `count=receivedate` | 3 |
| top reactions | `count=patient.reaction.reactionmeddrapt.exact`, limit 25 | 3 |
| reporter type | `count=primarysource.qualification` | 3 |
| serious by sex 1 / 2 | sex filter + `count=serious` | 6 |
| top reactions sex 1 / 2 | sex filter + reaction count, limit 10 | 6 |
| serious by age `<18`, `18-44`, `45-64`, `65+` | `age_filter(band)` + `count=serious` | 12 |
| missing patient.patientsex / patientonsetage / patientagegroup | `NOT _exists_:<field>` total | 9 |
| record sample `<drug> <year>` | one page, `limit` = sample limit, per year | 15 |
| **gather total** | | **72** |

### Decisions inside gather

| decision | choice | why |
|---|---|---|
| all tables from counts | count endpoint and totals | exact full-population numbers with few calls (section 2.2 of doc 01) |
| sample size cap | `min(sample_limit, PAGE_LIMIT)` with `PAGE_LIMIT = 999` | without a key, `limit=1000` returns HTTP 403 |
| sample passed by sha | store `sha256(url)` of each sample page in `sample_files` | process reads the file; no large payload in the handoff |
| sample missing offline | catch `OfflineMiss`, log `sample_skipped`, continue | small committed cache has counts only; findings do not need the sample |
| canonical URL | sorted params in `url_for` | same request, same sha256, same cache file |
| 404 handling | 404 `NOT_FOUND` -> total 0 | openFDA returns 404 when a search matches nothing |

### Internal flow

```mermaid
flowchart TD
  GS["GatherAgent.run()"] --> L1["for each drug in DRUGS:<br/>totals, serious, hosp, death, sex,<br/>daily, reactions, reporter"]
  L1 --> L2["for each sex code: serious + top 10 reactions"]
  L2 --> L3["for each age band: serious"]
  L3 --> L4["missing counts: sex, onset age, age group"]
  L4 --> L5["for each drug, for each year:<br/>api.get(record sample page)"]
  L5 -- "ok" --> L6["append sha256(url) to sample_files[drug]"]
  L5 -- "OfflineMiss" --> L7["log sample_skipped<br/>(reason: not in offline cache)"]
  L6 & L7 --> OUT["GatherOutput(counts, sample_files,<br/>data_date, api_live, api_cache)"]

  subgraph CLIENT["OpenFDA.get(params)"]
    C0["url = url_for(sorted params)<br/>sha = sha256(url)"] --> C1{"cache file exists?"}
    C1 -- yes --> C2["read gzip<br/>api_cache += 1<br/>log api_call source=cache"]
    C1 -- no --> C3{"offline?"}
    C3 -- yes --> C4["raise OfflineMiss"]
    C3 -- no --> C5["fetch with throttle<br/>retry 429/5xx up to 5<br/>write &lt;sha&gt;.json.gz + manifest<br/>api_live += 1"]
    C2 & C5 --> C6{"status 404 NOT_FOUND?"}
    C6 -- yes --> C7["return total 0, empty results"]
    C6 -- no --> C8{"status 200?"}
    C8 -- no --> C9["raise RuntimeError"]
    C8 -- yes --> C10["update data_date from meta.last_updated<br/>return body"]
  end
```

### Function-level action map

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

---

## 3. Process agent: `agents/process.py`

### Key functions and classes

| name | what it does |
|---|---|
| `pct(n, d)` | percent with 2 decimals; 0.0 if `d` is 0 |
| `clean_sex(v)` | `SEX_CODES` label; `"unknown"` for other codes (for example 0); `"missing"` if empty |
| `_get(rec, dotted)` | read a nested field by dotted path |
| `flatten_record(rec, drug)` | one sample report -> one flat row (id, version, matched entries, brand, suspect flag, combo flag, sex, age band, serious flags, reactions) |
| `missing_in_record(rec, drug)` | per field in `SAMPLE_FIELDS`: is it missing? |
| `clean_sample(records, drug)` | missing counts, drop incomplete, dedupe on `safetyreportid`, quality summary |
| `ProcessAgent._load(sha)` | read `<cache_dir>/<sha>.json.gz`; return `results` if status 200, else `[]` |
| `ProcessAgent.run(g)` | build tables from counts, clean samples, write CSV + parquet, return `ProcessOutput` |

### Tables written (`runs/<run_id>/tables/`)

`totals`, `by_quarter`, `by_sex`, `by_age`, `reactions`, `reactions_by_sex`, `reporter`, `missing_fields`, `sample_quality` (CSV + parquet), and `sample_reports` (parquet only).

### Decisions inside process

| decision | choice | why |
|---|---|---|
| never call the API | reads only the cache (`_load`) | clear split: gather gets data, process cleans it |
| quarters | from `count=receivedate` daily buckets: `f"{day[:4]}Q{(int(day[4:6]) - 1) // 3 + 1}"` | probe: daily buckets add up exactly to the totals |
| sex and age denominators | sum of the `serious` buckets for that sex or age band | one query per split; a very small number of reports with no `serious` flag is left out (`data/README.md`) |
| incomplete record | `matched_entries == 0` or `n_reactions == 0` or `receivedate` missing | a report with no matched drug entry, no reaction or no date cannot be used |
| dedupe | sort by `safetyreportversion`, `drop_duplicates("safetyreportid", keep="last")` | keep the latest version; openFDA already serves only the latest version, so this is a safety check |
| `duplicate` flag | not used to drop | it means earlier versions exist (probe section 7) |
| suspect flag | `suspect_on_matched`: the matched drug entry has `drugcharacterization == "1"` | API cannot tie suspect to the matched entry; sample gives the per-entry check. Final sample: semaglutide 84.82%, tirzepatide 95.56%, liraglutide 75.02% |
| combo product | `combo_product`: matched entry has DEGLUDEC + LIRAGLUTIDE | liraglutide keeps the combo (274 reports in the liraglutide sample), but it is tagged |
| two missing-field sources | `"API, all matched reports"` and `"record sample"` | API covers the full population for 3 fields; sample covers more fields |

Final run sample quality (`runs/final/tables/sample_quality.csv`): no records were dropped as incomplete or as duplicate IDs.

### Internal flow

```mermaid
flowchart TD
  P0["ProcessAgent.run(GatherOutput)"] --> P1["for each drug in counts:<br/>totals row (serious, hosp, death, %)"]
  P1 --> P2["daily buckets -> quarters"]
  P2 --> P3["by_sex + reactions_by_sex<br/>(denominator = sum of serious buckets)"]
  P3 --> P4["by_age (4 bands)"]
  P4 --> P5["reactions (top 25, rank)<br/>reporter (qualification codes)"]
  P5 --> P6["missing_api rows<br/>(source: API, all matched reports)"]
  P6 --> P7["for each drug, for each sample sha:<br/>_load(sha)"]
  P7 -- "file missing" --> P7a["[]"]
  P7 -- "status != 200" --> P7a
  P7 -- "ok" --> P8["records"]
  P7a --> P9
  P8 --> P9["clean_sample(records, drug)"]
  subgraph CS["clean_sample"]
    C1["count missing fields<br/>flatten_record"] --> C2{"df empty?"}
    C2 -- yes --> C3["return empty df + q"]
    C2 -- no --> C4["drop incomplete:<br/>matched_entries==0 OR n_reactions==0<br/>OR receivedate missing"]
    C4 --> C5["sort by safetyreportversion<br/>dedupe safetyreportid, keep last"]
    C5 --> C6["q: fetched, dropped_incomplete,<br/>dropped_duplicate_id, kept,<br/>suspect_on_matched_pct,<br/>combo_product_reports, top_brands_reported"]
  end
  P9 --> P10["sample missing rows<br/>(source: record sample)<br/>log process_sample"]
  P10 --> P11["write tables/*.csv + *.parquet<br/>sample_reports.parquet<br/>log tables_written"]
  P11 --> P12["ProcessOutput"]
```

### Function-level action map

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

---

## 4. Analyze agent: `agents/analyze.py`, `llm.py`

### Key functions and classes

| file | name | what it does |
|---|---|---|
| `analyze.py` | `_check(num_extra, drug, den_extra=None)` | builds the numerator and denominator queries for validate; denominator adds `_exists_:safetyreportid` by default (`DENOM_EXTRA`) |
| `analyze.py` | `_rows(table, **match)` | filter table rows |
| `analyze.py` | `AnalyzeAgent._wording(f)` | optional LLM rewrite of `f.summary`; sets `summary_source`; logs `llm_step` |
| `analyze.py` | `AnalyzeAgent.run(p)` | builds F1, F2, F3 and the headline; returns `AnalyzeOutput` |
| `llm.py` | `_key()` | `LLM_API_KEY` or `HF_TOKEN` |
| `llm.py` | `enabled()` | false if `LLM_DISABLE` set, `openai` missing, or no key |
| `llm.py` | `_client()` | `OpenAI(base_url=BASE_URL, api_key=_key(), timeout=60)` |
| `llm.py` | `numbers_in(text)` | set of numbers in text (commas removed) |
| `llm.py` | `_call(model, messages, max_tokens)` | chat completion, `temperature=0`; stores model, latency, token usage in `LAST` |
| `llm.py` | `rewrite_summary(template, facts)` | returns `(text, source)` |
| `llm.py` | `second_opinion(text)` | advisory PASS/FAIL from `GUARD_MODEL`; `None` if disabled |

### The 3 findings (rules in code)

| id | rule | value rule (`evidence.value_rule`) | final run |
|---|---|---|---|
| F1 | share of tirzepatide reports with term `INCORRECT DOSE ADMINISTERED` (`DOSE_TERM`), compared with other drugs in the top 25 terms | `part:tirzepatide_pct` | 21.39% (25,969 of 121,401); other drugs: not in the top 25 terms |
| F2 | range of the serious share across drugs: `max - min` | `range` | 67.61% (liraglutide) - 16.85% (tirzepatide) = 50.76 points; consumer share 56.93% vs 92.73% |
| F3 | for each drug, serious share in `65+` minus serious share in `18-44`; pick the drug with the largest absolute gap | `diff:<drug>_65+_serious_pct:<drug>_18-44_serious_pct` | semaglutide -11.23; all drugs: semaglutide -11.23, tirzepatide -2.76, liraglutide -4.6 |

F3 covers the "by sex or age group" part of the question. Tables for sex (`by_sex`, `reactions_by_sex`) are also built and shown in the dashboard totals table and data.

### Decisions inside analyze

| decision | choice | why |
|---|---|---|
| exactly 3 findings | hard-coded F1, F2, F3 construction | the brief asks for exactly 3 |
| F1 term choice | `INCORRECT DOSE ADMINISTERED` | probe section 5: tirzepatide's top terms are mostly medication-error or device-use terms; analyze treats it as a dosing or device-use signal, not a clinical reaction |
| F2 reporter context | include consumer reporter % from `reporter` table | shows the gap may reflect who reports, not the drugs |
| F3 direction | `same_dir`: all gaps > 0 or all < 0 | wording says "the same for all three drugs" only when true |
| validate queries prepared here | `evidence.checks` holds numerator and denominator searches | validate does not invent queries; it runs the ones analyze stored |
| denominator shape | `DENOM_EXTRA = "_exists_:safetyreportid"` ("same set as the table, different query shape") | independent check without changing the population |
| wording | template filled by code, then optional LLM | LLM cannot add numbers |

### Internal flow

```mermaid
flowchart TD
  A0["AnalyzeAgent.run(ProcessOutput)"] --> F1["F1: DOSE_TERM share for tirzepatide<br/>vs other drugs in top 25"]
  F1 --> F2["F2: max - min serious share across drugs<br/>+ consumer reporter %"]
  F2 --> F3["F3: 65+ minus 18-44 serious share<br/>drug with largest |gap|"]
  F3 --> W["for each finding: _wording(f)"]
  subgraph RW["llm.rewrite_summary(template, facts)"]
    R0{"enabled()?"} -- no --> RT["template (llm: disabled)"]
    R0 -- yes --> R1["call MODEL, max_tokens 160"]
    R1 -- "exception" --> RE["template (llm error)"]
    R1 -- "empty" --> RZ["template (llm empty)"]
    R1 -- "text" --> R2{"numbers in output are a subset<br/>of template + facts?"}
    R2 -- no --> RN["template (llm added numbers)"]
    R2 -- yes --> R3{"guardrail.check(out) hits?"}
    R3 -- yes --> RG["template (llm failed guardrail)"]
    R3 -- no --> RL["llm (MODEL)"]
  end
  W --> RW
  RW --> H["headline from totals + age gaps<br/>log findings_built<br/>AnalyzeOutput"]
```

### Function-level action map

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

---

## 5. Validate agent: `agents/validate.py`, `guardrail.py`

### Key functions and classes

| file | name | what it does |
|---|---|---|
| `validate.py` | `status_for(rel_diffs, guard_hits)` | REJECTED if guard hits; else CONFIRMED if all diffs <= 0.02; else ADJUSTED |
| `validate.py` | `apply_value_rule(rule, parts)` | `part:<key>` -> that part; `range` -> max - min; `diff:a:b` -> a - b |
| `validate.py` | `ValidateAgent.check_finding(f)` | guardrail, re-derive parts, status, adjust value, LLM second opinion, fill `f.validation` |
| `validate.py` | `ValidateAgent.run(a)` | checks all findings; returns `ValidateOutput(findings, limits=LIMITS)` |
| `guardrail.py` | `RULES` | categories `causation`, `treatment_recommendation`, `demographic_steering` (regex) |
| `guardrail.py` | `check(text)` | list of hits `{category, pattern, match}`; empty list = pass |

Constants: `TOLERANCE = 0.02`; `LIMITS` = 10 data-limit statements (reports not patients, no causation, voluntary reporting, drug-match gap, overlaps, combo product, receivedate, missing age and sex, non-random sample, cross-source duplicates).

### Decisions inside validate

| decision | choice | why |
|---|---|---|
| independent check | direct `search ... &limit=1` totals for numerator and denominator, stored by analyze | different query shape from the `count=` tables |
| tolerance | 2% relative | small differences can come from reports with no `serious` flag (F3: 65+ table 58.27 vs API 58.24; 18-44 69.5 vs 69.48) |
| ADJUSTED | replace parts with API values, recompute `value` with the value rule, explain old -> new | one trusted number in the report |
| REJECTED | only by code guardrail rules | safety language (causation, treatment, steering by group) |
| LLM opinion | advisory, logged in `validation.llm_second_opinion` | code rules are final |
| planted bad finding test | `test_planted_bad_finding_is_rejected` | proves the guardrail rejects causation, treatment and steering text |

Final run checks (`runs/final/findings.json`):

| finding | part | table | API (num/den) | relative diff |
|---|---|---|---|---|
| F1 | tirzepatide_pct | 21.39 | 21.39 (25,969/121,401) | 0.0 |
| F2 | semaglutide_serious_pct | 52.65 | 52.65 (38,058/72,291) | 0.0 |
| F2 | tirzepatide_serious_pct | 16.85 | 16.85 (20,454/121,401) | 0.0 |
| F2 | liraglutide_serious_pct | 67.61 | 67.61 (7,241/10,710) | 0.0 |
| F3 | semaglutide_65+_serious_pct | 58.27 | 58.24 (9,170/15,745) | 0.0005 |
| F3 | semaglutide_18-44_serious_pct | 69.5 | 69.48 (4,537/6,530) | 0.0003 |

All 3: CONFIRMED.

### Internal flow

```mermaid
flowchart TD
  V0["ValidateAgent.run(AnalyzeOutput)"] --> V1["for each finding: check_finding(f)"]
  subgraph CF["check_finding"]
    C0["text = claim + summary + next_step<br/>hits = guardrail.check(text)"] --> C1["for each key, query in evidence.checks"]
    C1 --> C2{"api is None?"}
    C2 -- yes --> C7
    C2 -- no --> C3["num = api.total(numerator)<br/>den = api.total(denominator)<br/>api_val = 100*num/den"]
    C3 --> C4["rel = |api_val - table_val| / |table_val|"]
    C4 --> C5{"more keys?"}
    C5 -- yes --> C1
    C5 -- no --> C7["status_for(diffs, hits)"]
    C7 -- "hits" --> C8["REJECTED<br/>note lists category + match"]
    C7 -- "all diffs <= 0.02" --> C9["CONFIRMED"]
    C7 -- "some diff > 0.02" --> C10["ADJUSTED<br/>parts = API values<br/>value = apply_value_rule(rule, parts)<br/>note: old -> new"]
    C8 & C9 & C10 --> C11["opinion = llm.second_opinion(text)<br/>log llm_step guardrail_second_opinion"]
    C11 --> C12["f.validation = checks, guardrail_hits,<br/>note, llm_second_opinion, llm_meta, tolerance"]
  end
  V1 --> CF
  CF --> V2["ValidateOutput(findings, LIMITS)"]
```

### Function-level action map

| Function / Method | Inputs | Decision / Rule | Output / Side Effect | Edge Case Handling |
|---|---|---|---|---|
| `status_for` | relative diffs, guard hits | guard hits first, then tolerance 0.02 | status string | empty diffs -> CONFIRMED if no hits |
| `apply_value_rule` | rule, parts | `part:`, `range`, `diff:a:b` | float value | unknown rule -> `ValueError` |
| `ValidateAgent.check_finding` | `Finding` | see diagram | `Finding` with status + `validation`; audit `llm_step` | `api=None` -> no number checks; `table_val` 0 -> rel 0.0 if API 0 else 1.0; `den` 0 -> api_val 0.0 |
| `ValidateAgent.run` | `AnalyzeOutput` | check each finding | `ValidateOutput` with `LIMITS` | none |
| `guardrail.check` | text | lowercase; regex per category | list of hits | empty -> pass |

---

## 6. Dashboard renderer: `dashboard.py`

### Key functions

| name | what it does |
|---|---|
| `TPL` (Jinja template) | HTML page: header, headline, question, 3 finding cards, 3 charts, report counts table, limits, source footer with audit/report/findings links |
| `charts(tables)` | chart 1: seriousness flags (serious, hospitalization, death) by drug; chart 2: serious share by age band; chart 3: reports per quarter. Plotly JS inlined in chart 1 |
| `render_dashboard(...)` | adds sex columns to the totals table and renders `TPL`; `prefix` for links |
| `render_report(...)` | markdown report with claim, key number, summary, next step, validation table, missing fields, sample quality, limits |
| `_md()` | true if `tabulate` is installed (markdown table), else plain text table |

### Decisions

| decision | choice | why |
|---|---|---|
| single file | Plotly inlined (`include_plotlyjs="inline"` for the first chart only) | opens offline, no server |
| status colors | `STATUS`: CONFIRMED green, ADJUSTED amber, REJECTED red, PENDING gray | quick status read |
| drug colors | `COLORS`: semaglutide blue, tirzepatide pink, liraglutide green | same color in every chart |
| footer | data source link, data date (`meta.last_updated`), run id, API calls live/cache, links to audit, report, findings, openFDA disclaimer | the brief asks for source, date and audit link |
| two copies | run copy (links without prefix) and root copy (links with `runs/<run_id>/`) | both work as relative links |

Caveat: a local `--offline` run overwrites the root `dashboard.html`, and its links then point to that offline run folder.

### Internal flow

```mermaid
flowchart LR
  S["Supervisor after Validate"] --> RD["render_dashboard(headline, findings,<br/>tables, limits, data_date, run_id,<br/>api_live, api_cache, prefix)"]
  RD --> CH["charts(tables)"]
  CH --> C1["seriousness flags by drug"]
  CH --> C2["serious share by age band"]
  CH --> C3["reports per quarter"]
  RD --> TT["totals + serious % by sex (pivot)"]
  C1 & C2 & C3 & TT --> H["TPL.render -> HTML string"]
  H --> O1[("runs/run_id/dashboard.html")]
  H -- "prefix = runs/run_id/" --> O2[("dashboard.html (root)")]
  S --> RR["render_report(+ missing, quality)"] --> O3[("runs/run_id/report.md")]
```

### Function-level action map

| Function / Method | Inputs | Decision / Rule | Output / Side Effect | Edge Case Handling |
|---|---|---|---|---|
| `charts` | tables dict | 3 fixed charts; Plotly JS inline only in first chart | 3 HTML fragments | age bands ordered `<18`, `18-44`, `45-64`, `65+` |
| `render_dashboard` | headline, findings, tables, limits, data date, run id, API counts, prefix | join sex serious % into totals | HTML string | `prefix=""` for run copy |
| `render_report` | + missing, quality | one section per finding + validation rows | markdown string | `_md()` false -> `to_string` table |
| `_md` | `tabulate` import | installed? | bool | not in `pyproject.toml` dependencies |
