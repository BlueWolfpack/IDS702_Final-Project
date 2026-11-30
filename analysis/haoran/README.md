# Haoran's independent IDS 702 loan dataset

This directory contains Haoran’s loan-level cleaning code for the 2022 and 2023 origination cohorts.

## Start in RStudio

After building the dataset locally using the instructions below, open `IDS702_Independent.Rproj` and run `start_analysis.R`.

- `data/clean/loans_one_row_per_loan.parquet` is the main dataset: every origination loan, including unresolved outcomes.
- `data/clean/loans_one_row_per_loan.csv.gz` contains the same rows and columns for tools without Parquet support. Empty CSV fields mean missing values.
- `data/clean/loans_observed_outcome.parquet` contains only loans with a known 0/1 outcome; missing predictors are still retained.
- `CLEANING_REPORT.md` records the actual results, validation checks, and remaining limitations.
- `DATA_DICTIONARY.md` defines every output column.

## Outcome definition

The outcome window covers **the first 12 scheduled payment months, anchored to the first-payment date in
the origination file**. The files do not disclose the exact origination date.
This is therefore not a claim to measure exactly 365 days from origination.

For each monthly performance record, calculate:

`payment_month = months_between(reporting_period, original_first_payment_month) + 1`

Use payment months **1 through 12, inclusive**. Exclude month 0 and month 13.
Do not use a resettable reported loan age to define the window: modifications can
reset that field. The original first-payment month remains fixed in our calculation.

`early_delinquency` has three possible values:

| Value | Rule |
|---|---|
| `1` | At least one unambiguous in-window numeric delinquency status is 03–99, meaning 90+ days overdue. Once an event is observed, later missing follow-up does not erase it. |
| `0` | All 12 distinct scheduled payment months have known, unambiguous numeric statuses below 03, and there are no undated performance records for that loan. |
| `NA` | No confirmed event and insufficient evidence to establish a full 12-month non-event. The reason is recorded in `outcome_status`. |

`RA` (REO acquisition) is not silently converted to a numeric 90+ status.
`XX`, blanks, invalid status strings, and conflicting duplicates cannot count as
known non-event months. A loan with another confirmed 90+ month can still be labeled 1.

This primary definition conservatively leaves early payoffs with incomplete
12-month histories unresolved; it does not assume unobserved months are current.
`paid_off_in_window` and the payoff date allow a separate prepayment sensitivity
analysis. Retaining only known outcomes changes the population, particularly by
excluding early payoffs, so describe this selection in any final analysis.

## Cleaning decisions

- Preserve one row per original loan and retain unknown outcomes and missing predictors in the main dataset.
- Join origination and performance using the full loan identifier. Fail if performance records lack an origination match.
- Parse cohort year and quarter from the documented identifier pattern. Retain the filename cohort separately and flag disagreements.
- Collapse duplicate analysis-relevant origination rows; fail on conflicting records for the same loan. Collapse monthly observations by loan and reporting month. Conflicting monthly status codes are flagged, not arbitrarily selected.
- FICO 9999 or outside 300–850 becomes missing. DTI 999 or outside 0–65 becomes missing. The FAQ permits reported DTI values from 0 through 65; zero is not dropped merely because of rounding.
- LTV/CLTV 999 or outside 1–998 becomes missing. Positive rates and principal amounts are retained as reported; nonpositive/missing values become missing. No winsorization, inflation adjustment, scaling, or imputation is applied to these main columns.
- Occupancy accepts P/I/S; property type accepts SF/CO/PU/MH/CP; loan purpose accepts P/C/N/R. Missing/special category codes become missing. Raw covariate columns are retained for inspection.
- `complete_primary_covariates` checks credit score, LTV, DTI, original interest rate, and original loan amount. It does not assert complete data for every optional predictor.
- `model_complete_case` combines a known outcome with those five available covariates. It is a convenience flag, not a requirement to delete other loans.
- Follow-up, event timing, payoff, and modification flags are outcome-audit fields. They are not automatically suitable baseline predictors.

## Reproduce

Place the eight quarterly pairs of original Freddie Mac files (`orig_YYYYQn.txt` and `perf_YYYYQn.txt`, 2022Q1–2023Q4) in `analysis/haoran/data/raw/`. The reduced GitHub performance files omit the reporting period needed for this calculation. Run the following from `analysis/haoran/` with Python 3.12.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 test_cleaning.py
python3 build_dataset.py
python3 validate_dataset.py
```

Processing uses bounded-memory DuckDB
queries, four threads, and a 4 GB memory limit.

`build_dataset.py --quarters 2023Q4 --no-combine` rebuilds one quarter without
overwriting the combined file. `--combine-only` combines the eight prepared
quarter outputs. Do not use the default combine step on a partial quarter list
unless you intentionally want a partial combined dataset.

## Sources

- [Team repository at the inspected commit](https://github.com/BlueWolfpack/IDS702_Final-Project/tree/7327e7b3299cd06132db60f86e668d7059187f2f)
- [Freddie Mac General User Guide, Release 48](https://www.freddiemac.com/fmac-resources/research/pdf/user_guide.pdf), especially origination and monthly performance definitions.
- [Freddie Mac FAQ](https://www.freddiemac.com/fmac-resources/research/pdf/faq.pdf), especially questions 28, 35, and 37.
- [Release 47 field and encoding changes](https://www.freddiemac.com/fmac-resources/research/pdf/disclosure-changes-summary.pdf).

The raw files have 31 origination fields and 35 performance fields, without header
rows. Only documented field positions needed for this analysis are extracted.
The code validates identifiers, preserves provenance, and records quality checks
in `data/clean/audit/`.
