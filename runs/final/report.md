# GLP-1 adverse event reports (openFDA FAERS, 2021-2025): run 20261209-135639

**Headline:** From 2021 to 2025, tirzepatide has the most FAERS reports (121,401). The share marked serious ranges from 16.85% (tirzepatide) to 67.61% (liraglutide), and reports for ages 65+ are marked serious less often than for 18-44 for all three drugs. These are reporting signals to review, not risk rates.

Data date (API meta last_updated): 2026-10-28. API calls: 83 live, 1 cache.

## Drugs and brand names

| generic drug | brand names included |
|---|---|
| Semaglutide | Ozempic / Wegovy / Rybelsus |
| Tirzepatide | Mounjaro / Zepbound |
| Liraglutide | Victoza / Saxenda (plus the insulin degludec + liraglutide / Xultophy combo, tagged separately) |

All brand names are rolled up into their 3 generic drug totals, so reports with a blank openfda.generic_name are not missed. The tables do not split counts by individual brand.

## F1: Dosing-error reports stand out for tirzepatide [CONFIRMED]

- **Claim:** 'incorrect dose administered' appears in 21.39% of tirzepatide reports (25,969 of 121,401); other drugs: not in the top 25 terms for the other two drugs.
- **Key number:** 21.39 % of reports
- **Summary:** Incorrect doses are reported in tirzepatide reports, specifically 21.39% of the time, which is a signal worth review. This appears in 25,969 of 121,401 reports.
- **Recommended next step:** Review a sample of these reports by product (pen type, dose step) and reporter type to see if dosing instructions or the device need attention.
- **Table:** `tables/reactions.csv`
- **Summary source:** llm (meta-llama/Llama-3.3-70B-Instruct)
- **Validation:** all parts within tolerance

| part | table value | API re-derived | relative diff | numerator query |
|---|---|---|---|---|
| tirzepatide_pct | 21.39 | 21.39 (25,969/121,401) | 0.00% | `(patient.drug.openfda.generic_name:"tirzepatide" OR patient.drug.activesubstance.activesubstancename:"TIRZEPATIDE" OR patient.drug.medicinalproduct:"MOUNJARO" OR patient.drug.medicinalproduct:"ZEPBOUND") AND receivedate:[20210101 TO 20251231] AND patient.reaction.reactionmeddrapt.exact:"INCORRECT DOSE ADMINISTERED"` |

## F2: The share of serious reports differs a lot by drug [CONFIRMED]

- **Claim:** The share of reports marked serious ranges from 16.85% (tirzepatide) to 67.61% (liraglutide), a gap of 50.76 points.
- **Key number:** 50.76 percentage points
- **Summary:** Reports are marked serious 67.61% of the time for liraglutide and 16.85% for tirzepatide, a signal in the reports worth review. This difference is a notable gap of 50.76 points.
- **Recommended next step:** Split the serious share by reporter type (consumer vs health professional) before any drug-to-drug comparison.
- **Table:** `tables/totals.csv`
- **Summary source:** llm (meta-llama/Llama-3.3-70B-Instruct)
- **Validation:** all parts within tolerance

| part | table value | API re-derived | relative diff | numerator query |
|---|---|---|---|---|
| semaglutide_serious_pct | 52.65 | 52.65 (38,058/72,291) | 0.00% | `(patient.drug.openfda.generic_name:"semaglutide" OR patient.drug.activesubstance.activesubstancename:"SEMAGLUTIDE" OR patient.drug.medicinalproduct:"OZEMPIC" OR patient.drug.medicinalproduct:"WEGOVY" OR patient.drug.medicinalproduct:"RYBELSUS") AND receivedate:[20210101 TO 20251231] AND serious:1` |
| tirzepatide_serious_pct | 16.85 | 16.85 (20,454/121,401) | 0.00% | `(patient.drug.openfda.generic_name:"tirzepatide" OR patient.drug.activesubstance.activesubstancename:"TIRZEPATIDE" OR patient.drug.medicinalproduct:"MOUNJARO" OR patient.drug.medicinalproduct:"ZEPBOUND") AND receivedate:[20210101 TO 20251231] AND serious:1` |
| liraglutide_serious_pct | 67.61 | 67.61 (7,241/10,710) | 0.00% | `(patient.drug.openfda.generic_name:"liraglutide" OR patient.drug.activesubstance.activesubstancename:"LIRAGLUTIDE" OR patient.drug.medicinalproduct:"VICTOZA" OR patient.drug.medicinalproduct:"SAXENDA") AND receivedate:[20210101 TO 20251231] AND serious:1` |

## F3: Serious share by age band differs (65+ vs 18-44) [CONFIRMED]

- **Claim:** For semaglutide, 58.27% of reports for ages 65+ are marked serious vs 69.5% for ages 18-44 (-11.23 points). Gaps for all drugs: semaglutide -11.23, tirzepatide -2.76, liraglutide -4.6.
- **Key number:** -11.23 percentage points (65+ minus 18-44)
- **Summary:** Serious reports are lower for people aged 65+ compared to those aged 18-44, with 58.27% and 69.5% marked serious for semaglutide. This difference is a signal in the reports worth review, with gaps also seen for other drugs, including -11.23 for semaglutide, -2.76 for tirzepatide, and -4.6 for liraglutide.
- **Recommended next step:** Check whether the age gap holds after a split by reporter type and by reaction, then review the serious 65+ reports by reaction term.
- **Table:** `tables/by_age.csv`
- **Summary source:** llm (meta-llama/Llama-3.3-70B-Instruct)
- **Validation:** all parts within tolerance

| part | table value | API re-derived | relative diff | numerator query |
|---|---|---|---|---|
| semaglutide_65+_serious_pct | 58.27 | 58.24 (9,170/15,745) | 0.05% | `(patient.drug.openfda.generic_name:"semaglutide" OR patient.drug.activesubstance.activesubstancename:"SEMAGLUTIDE" OR patient.drug.medicinalproduct:"OZEMPIC" OR patient.drug.medicinalproduct:"WEGOVY" OR patient.drug.medicinalproduct:"RYBELSUS") AND receivedate:[20210101 TO 20251231] AND patient.patientonsetageunit:801 AND patient.patientonsetage:[65 TO 130] AND serious:1` |
| semaglutide_18-44_serious_pct | 69.5 | 69.48 (4,537/6,530) | 0.03% | `(patient.drug.openfda.generic_name:"semaglutide" OR patient.drug.activesubstance.activesubstancename:"SEMAGLUTIDE" OR patient.drug.medicinalproduct:"OZEMPIC" OR patient.drug.medicinalproduct:"WEGOVY" OR patient.drug.medicinalproduct:"RYBELSUS") AND receivedate:[20210101 TO 20251231] AND patient.patientonsetageunit:801 AND patient.patientonsetage:[18 TO 44] AND serious:1` |

## Missing fields

                  source        drug                             field  missing     of   pct
API, all matched reports semaglutide                patient.patientsex     6218  72291  8.60
API, all matched reports semaglutide           patient.patientonsetage    31895  72291 44.12
API, all matched reports semaglutide           patient.patientagegroup    55911  72291 77.34
API, all matched reports tirzepatide                patient.patientsex    22099 121401 18.20
API, all matched reports tirzepatide           patient.patientonsetage    36878 121401 30.38
API, all matched reports tirzepatide           patient.patientagegroup    46095 121401 37.97
API, all matched reports liraglutide                patient.patientsex      681  10710  6.36
API, all matched reports liraglutide           patient.patientonsetage     4096  10710 38.24
API, all matched reports liraglutide           patient.patientagegroup     8217  10710 76.72
           record sample semaglutide                patient.patientsex      323   4995  6.47
           record sample semaglutide           patient.patientonsetage     2346   4995 46.97
           record sample semaglutide           patient.patientagegroup     3690   4995 73.87
           record sample semaglutide                  patient.reaction        0   4995  0.00
           record sample semaglutide                       receivedate        0   4995  0.00
           record sample semaglutide                           serious        0   4995  0.00
           record sample semaglutide                      occurcountry      228   4995  4.56
           record sample semaglutide       primarysource.qualification       11   4995  0.22
           record sample semaglutide matched_drug.drugcharacterization        0   4995  0.00
           record sample tirzepatide                patient.patientsex      567   4034 14.06
           record sample tirzepatide           patient.patientonsetage     1269   4034 31.46
           record sample tirzepatide           patient.patientagegroup     2270   4034 56.27
           record sample tirzepatide                  patient.reaction        0   4034  0.00
           record sample tirzepatide                       receivedate        0   4034  0.00
           record sample tirzepatide                           serious        0   4034  0.00
           record sample tirzepatide                      occurcountry       83   4034  2.06
           record sample tirzepatide       primarysource.qualification        5   4034  0.12
           record sample tirzepatide matched_drug.drugcharacterization        0   4034  0.00
           record sample liraglutide                patient.patientsex      276   4995  5.53
           record sample liraglutide           patient.patientonsetage     2238   4995 44.80
           record sample liraglutide           patient.patientagegroup     3762   4995 75.32
           record sample liraglutide                  patient.reaction        0   4995  0.00
           record sample liraglutide                       receivedate        0   4995  0.00
           record sample liraglutide                           serious        0   4995  0.00
           record sample liraglutide                      occurcountry      194   4995  3.88
           record sample liraglutide       primarysource.qualification       24   4995  0.48
           record sample liraglutide matched_drug.drugcharacterization        0   4995  0.00

## Record sample quality (sample, not extrapolated)

       drug  fetched  dropped_incomplete  dropped_duplicate_id  kept  suspect_on_matched_pct  combo_product_reports                                                             top_brands_reported
semaglutide     4995                   0                     0  4995                   84.82                      0          {'OZEMPIC': 3150, 'RYBELSUS': 1055, 'WEGOVY': 440, 'SEMAGLUTIDE': 286}
tirzepatide     4034                   0                     0  4034                   95.56                      0  {'MOUNJARO': 3369, 'ZEPBOUND': 596, 'TIRZEPATIDE': 51, 'MOUNJARO|ZEPBOUND': 7}
liraglutide     4995                   0                     0  4995                   75.02                    274 {'VICTOZA': 2563, 'SAXENDA': 1702, 'LIRAGLUTIDE': 406, 'XULTOPHY 100/3.6': 252}

## Limits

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

Audit log: `audit.jsonl` in this folder (every agent step and every API call, live or cache).