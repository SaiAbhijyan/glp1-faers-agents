# openFDA drug/event API probe: GLP-1 adverse events (semaglutide, tirzepatide, liraglutide), 2021-2025

Probe date: 2026-12-09 (ET). Research only, no pipeline built. Every number below comes from a saved response in `raw/`. The appendix lists the exact URL for each query.

API calls made in this probe: 143 (above the ~60 target, because the drug-name gotchas below needed extra checks). No API key was used.

## TL;DR

- **The exercise's own field, `patient.drug.openfda.generic_name`, returns 0 reports for tirzepatide.** It also misses most Wegovy (semaglutide) reports. The openfda annotation is missing on Wegovy, Mounjaro and Zepbound drug entries (those entries have `"openfda": {}`).
- `patient.drug.activesubstance.activesubstancename.exact` **does** carry SEMAGLUTIDE, TIRZEPATIDE and LIRAGLUTIDE. Recommended drug definition: active substance (exact), optionally OR'd with the generic_name search.
- The semaglutide value stored in openfda.generic_name is **"ORAL SEMAGLUTIDE"**, not "SEMAGLUTIDE". The plain (analyzed) search `generic_name:"semaglutide"` still matches it. `.exact:"SEMAGLUTIDE"` returns 404.
- **Without a key, `limit=1000` returns HTTP 403 `API_KEY_MISSING`**, for both record pulls and `count`. `limit=999` works. `count` with no limit returns all buckets (for example 1,747 daily buckets for semaglutide).
- `skip` max is 25,000 (skip=25001 gives 400). Search-after through the `Link` header works and has no size cap. Use it for full raw pulls.
- `patient.patientagegroup` is missing in 77% / 38% / 77% of reports (sema / tirz / lira). `patient.patientonsetage` is missing in 44% / 30% / 38%. Build age bands from onset age (unit 801 = years) rather than from age group.
- `count=patient.patientonsetageunit` fails with HTTP 500 (text field, not aggregatable). Use search filters on the unit instead.

## 1. Report counts per drug, receivedate 2021-01-01 to 2025-12-31

Two drug definitions:
- **G** = exercise definition: `patient.drug.openfda.generic_name:"<drug>"`
- **A** = recommended: semaglutide = `(generic_name:"semaglutide" OR activesubstance.activesubstancename.exact:"SEMAGLUTIDE")`; tirzepatide = `activesubstance.activesubstancename.exact:"TIRZEPATIDE"`; liraglutide = `generic_name:"liraglutide"` (same as A here)

| drug | G total | G suspect (drugcharacterization:1) | A total | A suspect |
|---|---|---|---|---|
| semaglutide | 54,721 | 54623 | 72,041 | 71,845 |
| tirzepatide | 0 (404 no matches) | n/a (404) | 121,268 | 120,991 |
| liraglutide | 10,611 | 10523 | 10,611 | 10,523 |

Note: `drugcharacterization` is not tied to the same drug entry as the name match (the API has no nested-query support here). A report can match "suspect" because a *different* drug on it is the suspect. In a 999-record tirzepatide page, the tirzepatide entry itself was suspect (1) in 920 records, concomitant (2) in 75, and interacting (3) in 1. A few had more than one tirzepatide entry.

### Per year (definition A, by receivedate)

| year | semaglutide | tirzepatide | liraglutide | semaglutide (G def) |
|---|---|---|---|---|
| 2021 | 5,518 | 38 | 2,501 | 4,563 |
| 2022 | 8,081 | 5,052 | 2,026 | 6,320 |
| 2023 | 11,859 | 20,802 | 2,043 | 9,506 |
| 2024 | 19,107 | 33,052 | 1,838 | 14,313 |
| 2025 | 27,476 | 62,324 | 2,203 | 20,019 |

### Per quarter (definition A, by receivedate)

| quarter | semaglutide | tirzepatide | liraglutide |
|---|---|---|---|
| 2021Q1 | 1,510 | 11 | 1,024 |
| 2021Q2 | 728 | 9 | 541 |
| 2021Q3 | 1,980 | 7 | 487 |
| 2021Q4 | 1,300 | 11 | 449 |
| 2022Q1 | 2,568 | 19 | 827 |
| 2022Q2 | 1,648 | 20 | 356 |
| 2022Q3 | 2,645 | 1,292 | 429 |
| 2022Q4 | 1,220 | 3,721 | 414 |
| 2023Q1 | 3,407 | 4,889 | 922 |
| 2023Q2 | 1,757 | 5,248 | 377 |
| 2023Q3 | 4,651 | 5,900 | 402 |
| 2023Q4 | 2,044 | 4,765 | 342 |
| 2024Q1 | 5,357 | 6,995 | 685 |
| 2024Q2 | 2,697 | 7,604 | 344 |
| 2024Q3 | 7,600 | 8,963 | 401 |
| 2024Q4 | 3,453 | 9,490 | 408 |
| 2025Q1 | 3,892 | 11,641 | 783 |
| 2025Q2 | 3,807 | 15,613 | 350 |
| 2025Q3 | 15,506 | 17,787 | 545 |
| 2025Q4 | 4,271 | 17,283 | 525 |

Daily buckets (`count=receivedate`, no limit) add up exactly to the totals: sema 72,041, tirz 121,268, lira 10,611. So the daily count is complete.

Observations:
- Semaglutide 2025Q3 = 15,506, against about 3.8k in the quarters next to it. It looks like a reporting spike. Check before reading it as a trend.
- Tirzepatide has 38 reports with receivedate in 2021, before its 2022 approval. `receivedate` is "the date the report was _first_ received by FDA". openFDA keeps only the latest version of a report, so a 2021 case that later added Mounjaro still shows receivedate 2021. Sample: report 18707262, version 20, receivedate 20210106, receiptdate 20250604, contains MOUNJARO.
- For the definition-A tirzepatide set (receivedate 2021-2025), the `receiptdate` (latest info) year is: 2022: 3,166, 2023: 16,265, 2024: 38,462, 2025: 61,652, 2026: 1,723.

### Overlap between drugs (reports naming more than one of the three, definition A)

- semaglutide AND tirzepatide: 1,609
- semaglutide AND liraglutide: 672
- tirzepatide AND liraglutide: 173
- So the per-drug counts are not disjoint. Decide whether to count a report under each drug or to split it out.

## 2. Drug-name strings and brand coverage

### openfda.generic_name strings seen (`count=patient.drug.openfda.generic_name.exact`)
- semaglutide search: **ORAL SEMAGLUTIDE** (54,721). No "SEMAGLUTIDE" term.
- liraglutide search: **LIRAGLUTIDE** (9,778), **INSULIN DEGLUDEC AND LIRAGLUTIDE** (850). Split: LIRAGLUTIDE only 9,761, combo only 833, both 17 (10,611 total).
- tirzepatide search: 404, no matches.

### openfda.brand_name
- `openfda.brand_name:"ozempic"`: 48,996. `"saxenda"`: 4,425.
- `openfda.brand_name:"wegovy"`, `"mounjaro"`, `"zepbound"`: 404, no matches.
- In the liraglutide brand count, LIRAGLUTIDE, SAXENDA and VICTOZA each show 1,300. These are synonyms listed on the same drug entries.

### Product name as reported (`patient.drug.medicinalproduct.exact`), 2021-2025

| medicinalproduct | reports | reports where NO drug in the report has openfda.generic_name |
|---|---|---|
| OZEMPIC | 48,996 | 0 |
| WEGOVY | 12,715 | 9,811 |
| RYBELSUS | 6,031 | 0 |
| SEMAGLUTIDE | 5,159 | not queried |
| MOUNJARO | 78,125 | 64,949 |
| ZEPBOUND | 41,428 | 38,646 |
| TIRZEPATIDE | 2,137 | not queried |
| VICTOZA | 5,424 | 0 |
| SAXENDA | 3,132 | 0 |
| LIRAGLUTIDE | 1,300 | not queried |

Caveat: `NOT _exists_:patient.drug.openfda.generic_name` is checked at **report** level. A Wegovy report can pass `_exists_` because a *concomitant* drug (for example XYREM) is annotated. In the samples, every WEGOVY and MOUNJARO drug entry had `"openfda": {}`. OZEMPIC and RYBELSUS entries had generic `['ORAL SEMAGLUTIDE']`.

### Active substance (`patient.drug.activesubstance.activesubstancename.exact`), 2021-2025
- SEMAGLUTIDE: 72,005. Reports with the substance but no openfda generic anywhere in the report: 11,120.
- TIRZEPATIDE: 121,268. No openfda generic anywhere in the report: 104,633.
- LIRAGLUTIDE: 9,785. No openfda generic anywhere in the report: 4. The substance count also lists `INSULIN DEGLUDEC\LIRAGLUTIDE` (897).
- Definition A semaglutide (generic OR substance) = 72,041, which is slightly above the substance-only 72,005.

## 3. Demographics (definition A)

Codes from openFDA fields yaml: sex 0=Unknown, 1=Male, 2=Female. Age group 1=Neonate, 2=Infant, 3=Child, 4=Adolescent, 5=Adult, 6=Elderly. Onset age unit 800=Decade, 801=Year, 802=Month, 803=Week, 804=Day, 805=Hour.

| field | semaglutide | tirzepatide | liraglutide |
|---|---|---|---|
| total reports | 72,041 | 121,268 | 10,611 |
| sex: female (2) | 44,132 (61.3%) | 74,843 (61.7%) | 6,750 (63.6%) |
| sex: male (1) | 21,653 (30.1%) | 24,263 (20.0%) | 3,176 (29.9%) |
| sex: unknown (0) | 40 (0.1%) | 71 (0.1%) | 4 (0.0%) |
| sex: missing (NOT _exists_) | 6,216 (8.6%) | 22,091 (18.2%) | 681 (6.4%) |
| agegroup: Adult (5) | 12,385 (17.2%) | 56,949 (47.0%) | 1,749 (16.5%) |
| agegroup: Elderly (6) | 3,911 (5.4%) | 18,279 (15.1%) | 681 (6.4%) |
| agegroup: Adolescent (4) | 28 (0.0%) | 45 (0.0%) | 9 (0.1%) |
| agegroup: Child (3) | 11 (0.0%) | 6 (0.0%) | 5 (0.0%) |
| agegroup: Infant (2) | 5 (0.0%) | 8 (0.0%) | 0 (0.0%) |
| agegroup: Neonate (1) | 14 (0.0%) | 10 (0.0%) | 9 (0.1%) |
| agegroup: missing | 55,687 (77.3%) | 45,971 (37.9%) | 8,158 (76.9%) |
| onset age: missing | 31,856 (44.2%) | 36,863 (30.4%) | 4,076 (38.4%) |
| onset age present | 40,185 (55.8%) | 84,405 (69.6%) | 6,535 (61.6%) |
| onset age present AND unit 801 (years) | 39,808 | 84,375 | 6,406 |

`count=patient.patientonsetageunit` returned HTTP 500: "Text fields are not optimised for operations that require per-document field data like aggregations and sorting". `count=patient.patientonsetageunit.exact` returned 404 "Nothing to count". In the 999-record tirzepatide page, every onset age present had unit 801.

## 4. Seriousness (definition A)

| field | semaglutide | tirzepatide | liraglutide |
|---|---|---|---|
| serious = 1 | 37,884 (52.6%) | 20,368 (16.8%) | 7,152 (67.4%) |
| serious = 2 (explicit no) | 34,120 | 100,861 | 3,459 |
| serious absent | 37 | 39 | 0 |
| hospitalization = 1 | 15,204 (21.1%) | 7,453 (6.1%) | 3,225 (30.4%) |
| seriousnesshospitalization = 2 (explicit no) | 52,987 | 113,521 | 5,879 |
| seriousnesshospitalization absent | 3,850 | 294 | 1,507 |
| death = 1 | 1,293 (1.8%) | 657 (0.5%) | 465 (4.4%) |
| seriousnessdeath = 2 (explicit no) | 66,031 | 120,272 | 8,165 |
| seriousnessdeath absent | 4,717 | 339 | 1,981 |

serious 1 = "resulted in death, a life threatening condition, hospitalization, disability, congenital anomaly, or other serious condition". The outcome flags can be absent, not only 2. Treat absent and 2 both as "not flagged", and report the absent count.

## 5. Top 10 reactions (definition A, `count=patient.reaction.reactionmeddrapt.exact&limit=10`)

| # | semaglutide | tirzepatide | liraglutide |
|---|---|---|---|
| 1 | NAUSEA (10,473) | INCORRECT DOSE ADMINISTERED (25,966) | NAUSEA (1,179) |
| 2 | VOMITING (6,944) | INJECTION SITE PAIN (12,365) | VOMITING (830) |
| 3 | OFF LABEL USE (6,680) | NAUSEA (12,175) | DIARRHOEA (726) |
| 4 | DIARRHOEA (6,029) | EXTRA DOSE ADMINISTERED (8,043) | OFF LABEL USE (601) |
| 5 | CONSTIPATION (4,484) | OFF LABEL USE (7,828) | BLOOD GLUCOSE INCREASED (498) |
| 6 | DECREASED APPETITE (4,484) | DIARRHOEA (6,856) | CONSTIPATION (432) |
| 7 | WEIGHT DECREASED (3,799) | VOMITING (5,781) | DRUG INEFFECTIVE (399) |
| 8 | FATIGUE (3,361) | INJECTION SITE HAEMORRHAGE (4,756) | DYSPNOEA (392) |
| 9 | HEADACHE (3,112) | ACCIDENTAL UNDERDOSE (4,449) | FATIGUE (391) |
| 10 | PRODUCT USE IN UNAPPROVED INDICATION (2,978) | INJECTION SITE ERYTHEMA (4,312) | DECREASED APPETITE (386) |

Note: tirzepatide's top terms are mostly medication-error or device-use terms (INCORRECT DOSE ADMINISTERED, EXTRA DOSE ADMINISTERED, ACCIDENTAL UNDERDOSE, injection-site terms). OFF LABEL USE and PRODUCT USE IN UNAPPROVED INDICATION are also high for semaglutide. These are not clinical adverse reactions. The analyze agent should decide whether to keep or exclude them.

## 6. Paging

- `limit=1000` and `limit=1001` without a key: **HTTP 403 API_KEY_MISSING**. The same happened for `count=receivedate&limit=1000`. `limit=999` works (999 records returned). `limit=100` works.
- `skip=25000&limit=1000`: 403 (because of limit=1000). `skip=25001&limit=1`: **400 "Skip value must 25000 or less."** openFDA's paging doc says skip/limit can page through up to 26,000 hits.
- Search-after: a `limit=100` pull returned a `Link: <...&skip=0&search_after=0%3D21070378>; rel="next"` header. Following it gave page 2 with 100 records and 0 overlap with page 1, plus a new next link. `limit=999` also returns a next link. `sort=receivedate:asc` works. `sort=safetyreportid:asc` gave 400 "Sorting allowed by non-analyzed fields only: safetyreportid".
- Payload size: 999 tirzepatide records = 30.8 MB of JSON, about 31 KB per record.

### Requests needed for a full raw pull (limit=999, search_after)
- semaglutide 72,041 -> 73 requests; tirzepatide 121,268 -> 122; liraglutide 10,611 -> 11. **Total about 206 requests**, before dedupe of the overlaps. Raw size is roughly 6.3 GB if the three drugs are pulled separately (overlaps counted twice).
- That fits inside 1,000/day without a key, but it uses about a fifth of the daily budget on every full rerun. With skip only, tirzepatide (121k) and semaglutide (72k) cannot be fully pulled, because the skip cap is 25k.

### Recommendation: hybrid
- **Gather:** save the raw count-endpoint responses for every aggregate the tables need (per drug x quarter via `count=receivedate`, sex, age group, serious/hospitalization/death, top reactions). That is about 10-20 requests per run and is fully reproducible.
- **Also** do one full raw pull with search_after at limit=999 if the process agent needs record-level work: dedupe checks, age bands from onset age, drug-role (suspect) checks per drug entry, or combo-drug handling. Cache it to disk and reuse it, so reruns do not spend the budget again.
- **Validate:** use separate count queries (a different field or angle) to re-derive each finding's number. This matches the "independent re-derivation" requirement and costs 1 request per finding.

## 7. Dedupe fields

- `safetyreportid`: case id. `safetyreportversion`: version number. The fields yaml says: "openFDA will only return the latest version of a report." In the 999-record tirzepatide page there were 0 repeated safetyreportids, and versions ran from 1 up to 79.
- `duplicate`: yaml says "This value is 1 if earlier versions of this report were submitted to FDA." So **it does not mark a cross-case duplicate**. Counts of duplicate=1: semaglutide 14,487, tirzepatide 7,464, liraglutide 3,699. Do not drop these as duplicates.
- `reportduplicate`: {duplicatesource, duplicatenumb}. Present on some records (for example duplicatesource "FDA-CTU").
- `primarysource.qualification`: 1 Physician, 2 Pharmacist, 3 Other health professional, 4 Lawyer, 5 Consumer. Distribution (definition A):
  - semaglutide: 1=12,075, 2=3,251, 3=8,330, 4=681, 5=47,488
  - tirzepatide: 1=3,009, 2=1,244, 3=3,923, 4=513, 5=112,498
  - liraglutide: 1=2,006, 2=696, 3=1,576, 4=179, 5=6,083
- `occurcountry` / `primarysourcecountry`: present on most records.
- Conclusion: within openFDA, dedupe on safetyreportid is mostly a formality. Real cross-source duplicates (the same case reported by different sources) cannot be reliably detected from these fields.

## 8. Meta block

```json
{
  "disclaimer": "Do not rely on openFDA to make decisions regarding medical care. While we make every effort to ensure that data is accurate, you should assume all results are unvalidated. We may limit or otherwise restrict your access to the API in line with our Terms of Service.",
  "terms": "https://open.fda.gov/terms/",
  "license": "https://open.fda.gov/license/",
  "last_updated": "2026-10-28",
  "results": {
    "skip": 0,
    "limit": 1,
    "total": 72041
  }
}
```
- **last_updated = 2026-10-28.** Use this as the "data date" on the dashboard. The openFDA downloads page lists drug/event download files updated 2026-12-07, so the two dates differ. Quote the API meta value.

## Gotchas for planning

1. **Tirzepatide is invisible to openfda.generic_name / brand_name.** Use activesubstance (exact) or medicinalproduct (MOUNJARO, ZEPBOUND, TIRZEPATIDE).
2. **Semaglutide generic_name is stored as "ORAL SEMAGLUTIDE"**, and it is attached to OZEMPIC and RYBELSUS entries but not to WEGOVY entries. The generic_name search catches 54,721 of the 72,041 definition-A semaglutide reports.
3. Drug-name matching happens at report level. A report can list several GLP-1s (overlaps above), and drugcharacterization/suspect is not tied to the matched drug.
4. Liraglutide includes the insulin degludec + liraglutide combo (850). Decide whether to include it.
5. The receivedate window uses the *first* received date, while openFDA serves the *latest* version. Early years can include drugs added later.
6. Age group is sparse. Use onset age (mostly unit 801 = years) and define bands, flagging non-year units.
7. Without a key, limit max is 999. Do not hard-code 1000.
8. `count` on patientonsetageunit fails (500).
9. Top reactions include medication-error and off-label terms.
10. No denominator (exposure or prescription counts), so rates and incidence cannot be computed. Reports are not proof of causation (API disclaimer).

## Appendix: every query, exact URL

| name | http | total / note | exact URL |
|---|---|---|---|
| 01_total_semaglutide | 200 | 54721 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"semaglutide"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 01_suspect_semaglutide | 200 | 54623 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"semaglutide"+AND+receivedate:[20210101+TO+20251231]+AND+patient.drug.drugcharacterization:1&limit=1` |
| 01_daily_semaglutide | 403 | ERR API_KEY_MISSING: No api_key was supplied. Get one at https://api.fda.gov:443 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"semaglutide"+AND+receivedate:[20210101+TO+20251231]&count=receivedate&limit=1000` |
| 01_total_tirzepatide | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"tirzepatide"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 01_suspect_tirzepatide | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"tirzepatide"+AND+receivedate:[20210101+TO+20251231]+AND+patient.drug.drugcharacterization:1&limit=1` |
| 01_daily_tirzepatide | 403 | ERR API_KEY_MISSING: No api_key was supplied. Get one at https://api.fda.gov:443 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"tirzepatide"+AND+receivedate:[20210101+TO+20251231]&count=receivedate&limit=1000` |
| 01_total_liraglutide | 200 | 10611 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 01_suspect_liraglutide | 200 | 10523 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]+AND+patient.drug.drugcharacterization:1&limit=1` |
| 01_daily_liraglutide | 403 | ERR API_KEY_MISSING: No api_key was supplied. Get one at https://api.fda.gov:443 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=receivedate&limit=1000` |
| 02_tirz_nodate_generic | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"tirzepatide"&limit=1` |
| 02_tirz_medicinalproduct | 200 | 3776 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct:"tirzepatide"&limit=1` |
| 02_tirz_brand_mounjaro | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.brand_name:"mounjaro"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 02_tirz_substance | 200 | 121326 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 01_daily_semaglutide_l100 | 200 | 1706 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"semaglutide"+AND+receivedate:[20210101+TO+20251231]&count=receivedate&limit=100` |
| 01_daily_semaglutide_nolimit | 200 | 1706 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"semaglutide"+AND+receivedate:[20210101+TO+20251231]&count=receivedate` |
| 02_tirz_substance_exact | 200 | 121268 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 02_tirz_mp_exact_range | 200 | 2137 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 02_mp_count_tirz | 200 | 100 buckets | `https://api.fda.gov/drug/event.json?search=receivedate:[20210101+TO+20251231]+AND+patient.drug.medicinalproduct:tirzepatide&count=patient.drug.medicinalproduct.exact` |
| 02_as_count_tirz | 200 | 100 buckets | `https://api.fda.gov/drug/event.json?search=receivedate:[20210101+TO+20251231]+AND+patient.drug.activesubstance.activesubstancename:tirzepatide&count=patient.drug.activesubstance.activesubstancename.exact` |
| 02_tirz_substance_exact_sample5 | 200 | 121268 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=5` |
| 03_generic_name_count_semaglutide | 200 | 100 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:semaglutide+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.openfda.generic_name.exact` |
| 03_brand_name_count_semaglutide | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.brand_name:semaglutide+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.openfda.brand_name.exact` |
| 03_generic_name_count_tirzepatide | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:tirzepatide+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.openfda.generic_name.exact` |
| 03_brand_name_count_tirzepatide | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.brand_name:tirzepatide+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.openfda.brand_name.exact` |
| 03_generic_name_count_liraglutide | 200 | 100 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:liraglutide+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.openfda.generic_name.exact` |
| 03_brand_name_count_liraglutide | 200 | 100 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.brand_name:liraglutide+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.openfda.brand_name.exact` |
| 04_sema_generic_exact_SEMAGLUTIDE | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name.exact:"SEMAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 04_sema_generic_exact_ORAL | 200 | 54721 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name.exact:"ORAL+SEMAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 04_sema_substance_exact | 200 | 72005 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 04_lira_generic_exact | 200 | 9778 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name.exact:"LIRAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 04_lira_combo_exact | 200 | 850 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name.exact:"INSULIN+DEGLUDEC+AND+LIRAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 04_lira_substance_exact | 200 | 9785 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"LIRAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 04_substance_count_semaglutide | 200 | 100 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename:semaglutide+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.activesubstance.activesubstancename.exact` |
| 04_substance_count_liraglutide | 200 | 100 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename:liraglutide+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.activesubstance.activesubstancename.exact` |
| 05_mp_exact_OZEMPIC | 200 | 48996 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"OZEMPIC"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_mp_exact_WEGOVY | 200 | 12715 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"WEGOVY"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_mp_exact_RYBELSUS | 200 | 6031 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"RYBELSUS"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_mp_exact_SEMAGLUTIDE | 200 | 5159 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"SEMAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_mp_exact_MOUNJARO | 200 | 78125 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"MOUNJARO"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_mp_exact_ZEPBOUND | 200 | 41428 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"ZEPBOUND"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_mp_exact_TIRZEPATIDE | 200 | 2137 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_mp_exact_VICTOZA | 200 | 5424 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"VICTOZA"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_mp_exact_SAXENDA | 200 | 3132 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"SAXENDA"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_mp_exact_LIRAGLUTIDE | 200 | 1300 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"LIRAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 05_count_medicinalproduct_sema_brands | 200 | 100 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.medicinalproduct:ozempic+OR+patient.drug.medicinalproduct:wegovy+OR+patient.drug.medicinalproduct:rybelsus%29+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.medicinalproduct.exact` |
| 05_count_activesubstance_sema_brands | 200 | 100 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.medicinalproduct:ozempic+OR+patient.drug.medicinalproduct:wegovy+OR+patient.drug.medicinalproduct:rybelsus%29+AND+receivedate:[20210101+TO+20251231]&count=patient.drug.activesubstance.activesubstancename.exact` |
| 06_mp_OZEMPIC_no_generic | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"OZEMPIC"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 06_mp_WEGOVY_no_generic | 200 | 9811 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"WEGOVY"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 06_mp_RYBELSUS_no_generic | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"RYBELSUS"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 06_mp_MOUNJARO_no_generic | 200 | 64949 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"MOUNJARO"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 06_mp_ZEPBOUND_no_generic | 200 | 38646 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"ZEPBOUND"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 06_mp_VICTOZA_no_generic | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"VICTOZA"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 06_mp_SAXENDA_no_generic | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"SAXENDA"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 06_subst_SEMAGLUTIDEall | 200 | 72005 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 06_subst_SEMAGLUTIDEno_generic | 200 | 11120 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 06_subst_TIRZEPATIDEall | 200 | 121268 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 06_subst_TIRZEPATIDEno_generic | 200 | 104633 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 06_subst_LIRAGLUTIDEall | 200 | 9785 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"LIRAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 06_subst_LIRAGLUTIDEno_generic | 200 | 4 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"LIRAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=1` |
| 07_wegovy_no_generic_sample | 200 | 9811 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"WEGOVY"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.drug.openfda.generic_name&limit=3` |
| 07_wegovy_with_generic_sample | 200 | 2904 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"WEGOVY"+AND+receivedate:[20210101+TO+20251231]+AND+_exists_:patient.drug.openfda.generic_name&limit=3` |
| 07_mounjaro_with_generic_sample | 200 | 13176 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"MOUNJARO"+AND+receivedate:[20210101+TO+20251231]+AND+_exists_:patient.drug.openfda.generic_name&limit=2` |
| 08_OZEMPIC_sample | 200 | 48996 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"OZEMPIC"+AND+receivedate:[20210101+TO+20251231]&limit=3` |
| 08_RYBELSUS_sample | 200 | 6031 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"RYBELSUS"+AND+receivedate:[20210101+TO+20251231]&limit=3` |
| 08_VICTOZA_sample | 200 | 5424 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"VICTOZA"+AND+receivedate:[20210101+TO+20251231]&limit=3` |
| 08_SAXENDA_sample | 200 | 3132 | `https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct.exact:"SAXENDA"+AND+receivedate:[20210101+TO+20251231]&limit=3` |
| 09_union_total_semaglutide | 200 | 72041 | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 09_union_suspect_semaglutide | 200 | 71845 | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]+AND+patient.drug.drugcharacterization:1&limit=1` |
| 09_union_total_tirzepatide | 200 | 121268 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 09_union_suspect_tirzepatide | 200 | 120991 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]+AND+patient.drug.drugcharacterization:1&limit=1` |
| 09_union_total_liraglutide | 200 | 10611 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 09_union_suspect_liraglutide | 200 | 10523 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]+AND+patient.drug.drugcharacterization:1&limit=1` |
| 10_page_limit1000_sort | 403 | ERR API_KEY_MISSING: No api_key was supplied. Get one at https://api.fda.gov:443 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1000&sort=receivedate:asc` |
| 10_page_limit1001 | 403 | ERR API_KEY_MISSING: No api_key was supplied. Get one at https://api.fda.gov:443 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1001` |
| 10_page_skip25000_l1000 | 403 | ERR API_KEY_MISSING: No api_key was supplied. Get one at https://api.fda.gov:443 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1000&skip=25000` |
| 10_page_skip25001 | 400 | ERR BAD_REQUEST: Skip value must 25000 or less. | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1&skip=25001` |
| 10_page_limit100 | 400 | ERR BAD_REQUEST: Sorting allowed by non-analyzed fields only: safetyreportid | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=100&sort=safetyreportid:asc` |
| 10_page_limit500 | 400 | ERR BAD_REQUEST: Sorting allowed by non-analyzed fields only: safetyreportid | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=500&sort=safetyreportid:asc` |
| 10_page_limit999 | 400 | ERR BAD_REQUEST: Sorting allowed by non-analyzed fields only: safetyreportid | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=999&sort=safetyreportid:asc` |
| 11_page_limit100_nosort | 200 | 121268 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=100` |
| 11_page_limit999_nosort | 200 | 121268 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=999` |
| 11_page_limit100_sortreceivedate | 200 | 121268 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&limit=100&sort=receivedate:asc` |
| 12_daily_semaglutide | 200 | 1747 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=receivedate` |
| 13_patientsex_semaglutide | 200 | 3 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=patient.patientsex` |
| 13_patientagegroup_semaglutide | 200 | 6 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=patient.patientagegroup` |
| 13_patientonsetageunit_semaglutide | 500 | ERR SERVER_ERROR: Check your request and try again | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=patient.patientonsetageunit` |
| 13_serious_semaglutide | 200 | 2 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=serious` |
| 13_seriousnesshospitalization_semaglutide | 200 | 2 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=seriousnesshospitalization` |
| 13_seriousnessdeath_semaglutide | 200 | 2 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=seriousnessdeath` |
| 13_top10reactions_semaglutide | 200 | 10 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=patient.reaction.reactionmeddrapt.exact&limit=10` |
| 14_missing_sex_semaglutide | 200 | 6216 | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.patientsex&limit=1` |
| 14_missing_onsetage_semaglutide | 200 | 31856 | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.patientonsetage&limit=1` |
| 14_missing_agegroup_semaglutide | 200 | 55687 | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.patientagegroup&limit=1` |
| 12_daily_tirzepatide | 200 | 1319 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=receivedate` |
| 13_patientsex_tirzepatide | 200 | 3 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=patient.patientsex` |
| 13_patientagegroup_tirzepatide | 200 | 6 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=patient.patientagegroup` |
| 13_patientonsetageunit_tirzepatide | 500 | ERR SERVER_ERROR: Check your request and try again | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=patient.patientonsetageunit` |
| 13_serious_tirzepatide | 200 | 2 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=serious` |
| 13_seriousnesshospitalization_tirzepatide | 200 | 2 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=seriousnesshospitalization` |
| 13_seriousnessdeath_tirzepatide | 200 | 2 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=seriousnessdeath` |
| 13_top10reactions_tirzepatide | 200 | 10 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=patient.reaction.reactionmeddrapt.exact&limit=10` |
| 14_missing_sex_tirzepatide | 200 | 22091 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.patientsex&limit=1` |
| 14_missing_onsetage_tirzepatide | 200 | 36863 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.patientonsetage&limit=1` |
| 14_missing_agegroup_tirzepatide | 200 | 45971 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.patientagegroup&limit=1` |
| 12_daily_liraglutide | 200 | 1502 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=receivedate` |
| 13_patientsex_liraglutide | 200 | 3 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=patient.patientsex` |
| 13_patientagegroup_liraglutide | 200 | 5 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=patient.patientagegroup` |
| 13_patientonsetageunit_liraglutide | 500 | ERR SERVER_ERROR: Check your request and try again | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=patient.patientonsetageunit` |
| 13_serious_liraglutide | 200 | 2 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=serious` |
| 13_seriousnesshospitalization_liraglutide | 200 | 2 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=seriousnesshospitalization` |
| 13_seriousnessdeath_liraglutide | 200 | 2 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=seriousnessdeath` |
| 13_top10reactions_liraglutide | 200 | 10 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=patient.reaction.reactionmeddrapt.exact&limit=10` |
| 14_missing_sex_liraglutide | 200 | 681 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.patientsex&limit=1` |
| 14_missing_onsetage_liraglutide | 200 | 4076 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.patientonsetage&limit=1` |
| 14_missing_agegroup_liraglutide | 200 | 8158 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]+AND+NOT+_exists_:patient.patientagegroup&limit=1` |
| 15_onsetageunit_exact_semaglutide | 404 | ERR NOT_FOUND: Nothing to count | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=patient.patientonsetageunit.exact` |
| 15_duplicate_semaglutide | 200 | 1 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=duplicate` |
| 15_qualification_semaglutide | 200 | 5 buckets | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]&count=primarysource.qualification` |
| 15_onsetageunit_exact_tirzepatide | 404 | ERR NOT_FOUND: Nothing to count | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=patient.patientonsetageunit.exact` |
| 15_duplicate_tirzepatide | 200 | 1 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=duplicate` |
| 15_qualification_tirzepatide | 200 | 5 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=primarysource.qualification` |
| 15_onsetageunit_exact_liraglutide | 404 | ERR NOT_FOUND: Nothing to count | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=patient.patientonsetageunit.exact` |
| 15_duplicate_liraglutide | 200 | 1 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=duplicate` |
| 15_qualification_liraglutide | 200 | 5 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]&count=primarysource.qualification` |
| 16_overlap_sema_tirz | 200 | 1609 | `https://api.fda.gov/drug/event.json?search=%28%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29%29+AND+%28patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"%29+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 16_overlap_sema_lira | 200 | 672 | `https://api.fda.gov/drug/event.json?search=%28%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29%29+AND+%28patient.drug.openfda.generic_name:"liraglutide"%29+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 16_overlap_tirz_lira | 200 | 173 | `https://api.fda.gov/drug/event.json?search=%28patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"%29+AND+%28patient.drug.openfda.generic_name:"liraglutide"%29+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 17_search_after_page2 | 200 | 121268 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact%3A%22TIRZEPATIDE%22%20AND%20receivedate%3A%5B20210101%20TO%2020251231%5D&limit=100&skip=0&search_after=0%3D21070378` |
| 18_receiptdate_daily_tirzepatide | 200 | 1486 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]&count=receiptdate` |
| 19_has_onsetage_semaglutide | 200 | 40185 | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]+AND+_exists_:patient.patientonsetage&limit=1` |
| 19_onsetage_unit801_semaglutide | 200 | 39808 | `https://api.fda.gov/drug/event.json?search=%28patient.drug.openfda.generic_name:"semaglutide"+OR+patient.drug.activesubstance.activesubstancename.exact:"SEMAGLUTIDE"%29+AND+receivedate:[20210101+TO+20251231]+AND+patient.patientonsetageunit:801&limit=1` |
| 19_has_onsetage_tirzepatide | 200 | 84405 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]+AND+_exists_:patient.patientonsetage&limit=1` |
| 19_onsetage_unit801_tirzepatide | 200 | 84375 | `https://api.fda.gov/drug/event.json?search=patient.drug.activesubstance.activesubstancename.exact:"TIRZEPATIDE"+AND+receivedate:[20210101+TO+20251231]+AND+patient.patientonsetageunit:801&limit=1` |
| 19_has_onsetage_liraglutide | 200 | 6535 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]+AND+_exists_:patient.patientonsetage&limit=1` |
| 19_onsetage_unit801_liraglutide | 200 | 6406 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"liraglutide"+AND+receivedate:[20210101+TO+20251231]+AND+patient.patientonsetageunit:801&limit=1` |
| 20_lira_exact_only | 200 | 9761 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name.exact:"LIRAGLUTIDE"+AND+NOT+patient.drug.openfda.generic_name.exact:"INSULIN+DEGLUDEC+AND+LIRAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 20_lira_combo_only | 200 | 833 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name.exact:"INSULIN+DEGLUDEC+AND+LIRAGLUTIDE"+AND+NOT+patient.drug.openfda.generic_name.exact:"LIRAGLUTIDE"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 20_sema_generic_def_daily | 200 | 1706 buckets | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:"semaglutide"+AND+receivedate:[20210101+TO+20251231]&count=receivedate` |
| 21_openfda_brand_ozempic | 200 | 48996 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.brand_name:"ozempic"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 21_openfda_brand_wegovy | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.brand_name:"wegovy"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 21_openfda_brand_mounjaro | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.brand_name:"mounjaro"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 21_openfda_brand_zepbound | 404 | ERR NOT_FOUND: No matches found! | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.brand_name:"zepbound"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
| 21_openfda_brand_saxenda | 200 | 4425 | `https://api.fda.gov/drug/event.json?search=patient.drug.openfda.brand_name:"saxenda"+AND+receivedate:[20210101+TO+20251231]&limit=1` |
