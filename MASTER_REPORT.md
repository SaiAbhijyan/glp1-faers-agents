# GLP-1 adverse event reports: master report

Multi-agent analysis of openFDA FAERS reports for **semaglutide, tirzepatide and liraglutide**, received 2021-01-01 to 2025-12-31 (API data date 2026-10-28, final run `20261209-135639`).

This is the full report. The short version is the [README](README.md). Every number here comes from `runs/final/` or `evals/results.json`. The images are rendered from the same files by `uv run --extra report python -m glp1.figures`.

> **Read this first.** FAERS counts *reports*, not patients. There is no exposure data. Every share below is a share of reports. It is a signal to review, not a risk rate, and it does not show cause. openFDA states that the data is not validated and must not guide medical care.

## Contents

1. [Executive summary and core research question](#1-executive-summary-and-core-research-question)
2. [Data acquisition, API probe, rate limits and offline strategy](#2-data-acquisition-api-probe-rate-limits-and-offline-strategy)
3. [Multi-agent architecture and deterministic vs LLM boundaries](#3-multi-agent-architecture-and-deterministic-vs-llm-boundaries)
4. [Data coverage, volume and outcomes](#4-data-coverage-volume-and-outcomes)
5. [Validated findings F1, F2, F3 and the validation audit](#5-validated-findings-f1-f2-f3-and-the-validation-audit)
6. [Data quality, missingness and method fixes](#6-data-quality-missingness-and-method-fixes)
7. [Grounded Q&A bot, guardrails and automated evaluations](#7-grounded-qa-bot-guardrails-and-automated-evaluations)
8. [Limitations, non-claims and the road from V1 to production](#8-limitations-non-claims-and-the-road-from-v1-to-production)

---

## 1. Executive summary and core research question

### 1.1 The question

> How do reported adverse events compare across semaglutide, tirzepatide and liraglutide, and do the patterns differ by sex or age group?

### 1.2 The answer in one paragraph

From 2021 to 2025, tirzepatide has the most FAERS reports (121,401). The share marked serious ranges from 16.85% (tirzepatide) to 67.61% (liraglutide), and reports for ages 65+ are marked serious less often than for 18-44 for all three drugs. These are reporting signals to review, not risk rates.

### 1.3 Key numbers

| item | semaglutide | tirzepatide | liraglutide |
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

---

*Files:* [README](README.md) · [dashboard.html](dashboard.html) · [runs/final/](runs/final/) · [evals/](evals/) · [build-decisions/](build-decisions/README.md) · [notes/api-probe.md](notes/api-probe.md) · [data/README.md](data/README.md)
