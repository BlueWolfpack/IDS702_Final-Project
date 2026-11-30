# Loan-level cleaning report

Prepared November 30, 2026 for Haoran’s independent IDS 702 analysis.

Processed **2,512,503 loans** and **99,168,511 monthly performance records** from all eight 2022–2023 raw-file cohorts. The main output retains every loan exactly once.

## Outcome counts

| Label | Loans | Meaning |
|---|---:|---|
| 1 | 16,315 | Confirmed 90+ days overdue within the first 12 scheduled payment months |
| 0 | 2,353,429 | All 12 months observed with known numeric statuses, none 90+ |
| Missing | 142,759 | Follow-up/status information does not establish the primary 0/1 outcome |

The observed-outcome subset contains **2,369,744 loans**. Its event proportion is **0.688%**; this denominator excludes unresolved loans and is not an estimate for the unfiltered full population.

The approved window starts with the original first scheduled payment month and ends eleven months later. An observed event can establish a positive outcome before twelve months of follow-up are complete. A zero requires all twelve months to be known. No exact origination-day date is available in the raw files.

## Cohort summary

| Identifier cohort | Loans | Outcome 1 | Outcome 0 | Unknown | Complete primary model cases |
|---|---:|---:|---:|---:|---:|
| 2022Q1 | 583,706 | 3,379 | 556,824 | 23,503 | 560,028 |
| 2022Q2 | 437,886 | 3,107 | 412,097 | 22,682 | 415,070 |
| 2022Q3 | 336,780 | 2,656 | 318,480 | 15,644 | 321,030 |
| 2022Q4 | 222,381 | 1,673 | 207,026 | 13,682 | 208,589 |
| 2023Q1 | 186,034 | 1,268 | 175,039 | 9,727 | 176,250 |
| 2023Q2 | 276,113 | 1,469 | 261,175 | 13,469 | 262,562 |
| 2023Q3 | 262,614 | 1,519 | 244,662 | 16,433 | 246,101 |
| 2023Q4 | 206,989 | 1,244 | 178,126 | 27,619 | 179,317 |

## Outcome reasons

| Reason | Loans |
|---|---:|
| `incomplete_followup_early_payoff` | 106,917 |
| `incomplete_followup_other_termination` | 7,440 |
| `incomplete_monthly_followup` | 28,401 |
| `observed_90plus` | 16,315 |
| `observed_no_90plus_full_12_months` | 2,353,429 |
| `reo_without_confirmed_90plus` | 1 |

Early voluntary payoffs without full 12-month histories remain missing under the conservative primary rule. A separate analysis could treat adequately observed clean payoffs as non-events, but that choice is not silently built into the primary label. Missing histories may reflect delayed entry, gaps, termination, or the available-data cutoff; they must not be filled with zero.

## Missing covariates after cleaning

| Predictor | Missing loans |
|---|---:|
| `credit_score` | 643 |
| `dti` | 297 |
| `ltv` | 0 |
| `cltv` | 0 |
| `interest_rate` | 0 |
| `original_loan_amount` | 0 |
| `occupancy_status` | 0 |
| `property_type` | 0 |
| `loan_purpose` | 0 |

Missing/special codes were converted to null, with source values retained. No imputation or deletion of loans was performed in the main dataset.

## Data-quality findings

- **2 filename/identifier cohort disagreements** were retained and flagged. Both the filename and identifier-derived cohort are included.
- 169 loans have a reported-age disagreement in the window. The original-date-based clock is used consistently, so modification resets cannot move later records into the first year.
- 0 loans have conflicting in-window monthly statuses.
- 0 loans have duplicate in-window monthly records.
- 0 origination loans have no corresponding performance records.
- 0 loans contain invalid reporting dates; 0 lack a valid first-payment month.
- Performance records span 2022-01-01 through 2026-06-01. These are reporting months, not exact event dates.

## Validation performed

- All 16 raw files were checked against the Drive metadata byte counts; SHA-256 fingerprints were recorded during the local build.
- Output row count and unique loan count agree; all origination loans are retained, with no duplicate identifiers across cohorts.
- The compressed CSV was read back with explicit column types. Its row count, label counts, and all-column content fingerprint match the Parquet output across all 70 columns.
- All eight raw origination files matched the team’s uploaded subsets on the eight selected loan-characteristic fields, with zero differing loans. This also checks the positional field mapping.
- Fifteen hand-labeled synthetic loans test month 1 and month 12 events, exclusion of months 0 and 13, modification-age resets, missing months, RA/XX, conflicting and identical duplicates, invalid dates, missing covariates, early payoff, and absent performance records.
- An additional synthetic case verifies that identifier/file cohort disagreements are preserved and flagged.
- **1,282 sampled real loans** were independently reconstructed from the raw monthly files using Arrow CSV parsing and Python calendar arithmetic. All matched the output labels and observed-month counts.
- Every positive label has an observed numeric 90+ event in months 1–12. Every negative label has a full, known twelve-month history.

## Files for analysis

- `data/clean/loans_one_row_per_loan.parquet`: main master dataset.
- `data/clean/loans_one_row_per_loan.csv.gz`: portable equivalent.
- `data/clean/loans_observed_outcome.parquet`: known-outcome subset, without removing missing predictors.
- `data/clean/audit/`: cohort audits, label-reason counts, exceptions, and independent validation.
- `start_analysis.R`: loads the data and creates optional analysis subsets without fitting a model.

Interpret `origination_year` as a cohort characteristic, and explicitly report the handling of unresolved outcomes and early payoffs. Do not interpret a missing label as proof that a loan stayed current. Predictor missingness, class imbalance, and selective follow-up remain analysis considerations. Recompute proposal EDA statistics using this reconstructed dataset.

See `README.md` for exact rules and links to Freddie Mac’s official user guide, FAQ, and encoding changes.
