# Data

This folder holds the data that the pipeline uses. All data comes from one public source.

## Source

- **API:** openFDA Drug Adverse Event API (FAERS), `https://api.fda.gov/drug/event.json`. No API key was used.
- **Data date:** the API `meta.last_updated` value is **2026-10-28**. The final run was on 2026-12-09.
- **Date range:** `receivedate:[20210101 TO 20251231]`. `receivedate` is the date when FDA first received the report.
- **Drugs:** semaglutide, tirzepatide and liraglutide. A report matches a drug if one of its drug entries matches the generic name, the active substance, or a brand name (OZEMPIC, WEGOVY, RYBELSUS / MOUNJARO, ZEPBOUND / VICTOZA, SAXENDA). See the root README for why we do not use `openfda.generic_name` alone.
- **Disclaimer (openFDA):** do not rely on openFDA to make decisions about medical care. The data is not validated.

## Two kinds of API responses

1. **Count and total responses (all matched reports).** These cover the full set of matched reports (72,291 semaglutide, 121,401 tirzepatide and 10,710 liraglutide reports). They are `count=` aggregates (for example `count=serious` or `count=receivedate`) and `limit=1` totals, split with search filters for sex and age band. All tables and all 3 findings come from these responses. The validate agent's re-derivation queries are also in this group.
2. **Record sample.** The pipeline pulls one page of up to 999 full reports for each drug and each year (15 calls), which gives 14,024 reports. The process agent uses them only for record-level checks: brand-to-generic names, the suspect-drug flag on the matched entry, sex and age cleaning, dedupe and missing fields. It is the first page that the API returns, **not a random sample**. We extrapolate nothing from it. There are only 38 tirzepatide reports in 2021, so the tirzepatide sample is smaller (4,034).

## Folders and files

| path | in git | what it is |
|---|---|---|
| `data/cache_counts/` | yes (about 1 MB) | 68 gzipped count, total and validate responses, plus `manifest.jsonl`. This is enough for `--offline` to give the same 3 findings. |
| `data/raw/` | no (about 90 MB) | the full cache of a live run: the count responses plus the 15 record-sample pages (up to 14 MB each, gzipped). A live run makes it again. |
| `../runs/final/tables/` | yes | the clean tables of the final run (CSV and parquet) |

Each cache file is `<sha256 of the request URL>.json.gz`. It holds `{url, params, status, fetched_at, body}`. Each line of `manifest.jsonl` has `sha256, url, params, status, fetched_at, file, body_sha256`.

## Clean tables (`runs/final/tables/`)

| table | columns | source |
|---|---|---|
| `totals` | drug, reports, serious, serious_pct, hospitalization, hospitalization_pct, death, death_pct | counts |
| `by_quarter` | drug, quarter, reports | `count=receivedate` (daily), summed to quarters |
| `by_sex` | drug, sex, reports, serious, serious_pct | sex filter + `count=serious` |
| `by_age` | drug, age_band (<18, 18-44, 45-64, 65+), reports, serious, serious_pct | onset age in years (unit 801) + `count=serious` |
| `reactions` | drug, rank, reaction, reports, pct_of_reports | top 25 MedDRA terms |
| `reactions_by_sex` | drug, sex, reaction, reports, pct_of_sex_reports | top 10 terms for each sex |
| `reporter` | drug, reporter, reports, pct | `primarysource.qualification` |
| `missing_fields` | source, drug, field, missing, of, pct | API (all reports) and record sample |
| `sample_quality` | drug, fetched, dropped_incomplete, dropped_duplicate_id, kept, suspect_on_matched_pct, combo_product_reports, top_brands_reported | record sample |
| `sample_reports` (parquet only) | drug, safetyreportid, safetyreportversion, receivedate, matched_entries, brand_reported, suspect_on_matched, combo_product, sex, age_years_band, serious, hospitalization, death, reactions, n_reactions | record sample, one row per report |

Notes: `pct` values are percentages of matched reports. For `by_sex` and `by_age`, `reports` is the sum of the `serious` buckets. This leaves out a very small number of reports that have no `serious` flag.

## Missing-field rates (all matched reports, from the API)

| field | semaglutide | tirzepatide | liraglutide |
|---|---|---|---|
| sex (`patient.patientsex`) | 8.6% | 18.2% | 6.36% |
| onset age (`patient.patientonsetage`) | 44.12% | 30.38% | 38.24% |
| age group (`patient.patientagegroup`) | 77.34% | 37.97% | 76.72% |

In the record sample, no report was missing reactions, receivedate or the serious flag, and no report was dropped as incomplete or as a duplicate ID. `occurcountry` was missing in 2-5% of reports. Because the age group field is often empty, the age bands come from onset age.

## How `--offline` replays the cache

```bash
uv run python -m glp1.run --offline                          # uses data/raw if present, else data/cache_counts
uv run python -m glp1.run --offline --cache-dir data/cache_counts
```

In offline mode, the API client builds the same request URL, hashes it, and reads the matching `.json.gz` file. It makes **zero network calls**. If a file is missing, the run stops, except for record-sample pages, which it skips and records as `sample_skipped` in the audit log. Every read is in `audit.jsonl` with `"source": "cache"`. To use cached JSON from somewhere else, put the files in a folder with the same naming and pass `--cache-dir`.
