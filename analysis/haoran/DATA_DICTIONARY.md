# Output data dictionary

The main Parquet and compressed CSV contain the same columns. Missing values are null in Parquet and empty in CSV.
Dates use day 1 to represent a calendar month. Audit fields based on later performance should not automatically be used as origination-time predictors.

| Column | Parquet type | Definition |
|---|---|---|
| `loan_id` | `string` | Full anonymous Freddie Mac identifier; unique key for one loan. |
| `first_payment_yyyymm_raw` | `string` | Original first-payment month from the origination file, retained as YYYYMM text. |
| `first_payment_date` | `date32[day]` | Parsed first scheduled payment month. Day 1 is a month marker, not an exact payment observation date. |
| `credit_score_raw` | `double` | Source value of credit_score, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `dti_raw` | `double` | Source value of dti, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `ltv_raw` | `double` | Source value of ltv, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `cltv_raw` | `double` | Source value of cltv, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `interest_rate_raw` | `double` | Source value of interest_rate, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `original_loan_amount_raw` | `double` | Source value of original_loan_amount, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `occupancy_status_raw` | `string` | Source value of occupancy_status, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `property_type_raw` | `string` | Source value of property_type, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `loan_purpose_raw` | `string` | Source value of loan_purpose, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `property_state` | `string` | Property state code as supplied in the origination file. |
| `original_loan_term` | `int32` | Original contractual term in months, parsed from the origination file. |
| `number_of_borrowers_raw` | `int32` | Source value of number_of_borrowers, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `first_time_homebuyer_raw` | `string` | Source value of first_time_homebuyer, before range/special-code cleaning; numeric source values are parsed without imputation. |
| `source_file_cohort` | `string` | Year/quarter in the raw file name; retained for provenance. |
| `origination_cohort` | `string` | Origination year/quarter parsed from the loan identifier, e.g. 2022Q1. |
| `cohort_file_mismatch` | `bool` | True when the identifier-based quarter differs from the source filename quarter; loan retained. |
| `origination_year` | `int32` | 2022 or 2023, parsed from the loan identifier; not inferred from first-payment year. |
| `origination_quarter` | `int32` | Quarter 1–4 parsed from the loan identifier. |
| `credit_score` | `double` | Classic FICO at origination; 300–850. 9999 and invalid values are missing. |
| `dti` | `double` | Original debt-to-income ratio in percentage points; 0–65. 999 and invalid values are missing. |
| `ltv` | `double` | Original loan-to-value ratio in percentage points; 1–998. 999 and invalid values are missing. |
| `cltv` | `double` | Original combined loan-to-value ratio in percentage points; 1–998. 999 and invalid values are missing. |
| `interest_rate` | `double` | Original annual interest rate in percentage points, e.g. 6.5 means 6.5%; positive values retained. |
| `original_loan_amount` | `double` | Original unpaid principal balance in dollars, with source rounding retained; positive values retained. |
| `occupancy_status` | `string` | P = primary residence; I = investment property; S = second home. Other codes become missing. |
| `property_type` | `string` | SF = single-family; CO = condominium; PU = planned unit development; MH = manufactured housing; CP = cooperative. |
| `loan_purpose` | `string` | P = purchase; C = cash-out refinance; N = no-cash-out refinance; R = refinance not specified. |
| `number_of_borrowers` | `int32` | Borrower count 1–10; 99 and invalid values are missing. |
| `first_time_homebuyer` | `string` | Y or N; unavailable/not-applicable codes become missing. |
| `window_start` | `date32[day]` | Original first-payment month, the beginning of scheduled payment month 1. |
| `window_end` | `date32[day]` | Month 12, eleven calendar months after window_start; inclusive. |
| `performance_rows` | `int64` | Number of raw performance records for the loan, across all available dates. |
| `first_observed_period` | `date32[day]` | Earliest valid reporting month across all performance records. |
| `last_observed_period` | `date32[day]` | Latest valid reporting month across all performance records. |
| `invalid_period_rows` | `int32` | Number of performance records with unparseable or missing reporting month. |
| `voluntary_payoff_date` | `date32[day]` | Earliest zero-balance effective month associated with code 01 (voluntary payoff/maturity), if reported. |
| `first_termination_date` | `date32[day]` | Earliest zero-balance effective month associated with a nonblank termination code, if reported. |
| `ever_modified` | `bool` | True if modification flag Y or P appears at any observed time; an audit field, not a baseline predictor. |
| `observed_months_12` | `int64` | Number of distinct reporting months present within payment months 1–12, regardless of status availability. |
| `known_status_months_12` | `int32` | Number of in-window months with exactly one distinct status code and a valid numeric code 00–99. |
| `delinquent_months_12` | `int32` | Number of unambiguous in-window months with numeric delinquency status at least 03. |
| `first_90plus_period` | `date32[day]` | First reporting month with an unambiguous numeric 90+ status inside the window; missing if none. |
| `first_90plus_payment_month` | `int64` | Scheduled payment month 1–12 of the first confirmed 90+ status; missing if none. |
| `max_delinquency_months_12` | `int32` | Largest unambiguous numeric status in the window; a delinquency bucket, not an exact count of overdue days. |
| `conflicting_status_months_12` | `int32` | Number of in-window loan-months with more than one distinct raw status code. |
| `nonnumeric_status_months_12` | `int32` | Number of in-window loan-months containing a nonnumeric/unknown status, including RA or XX. |
| `reo_months_12` | `int32` | Number of in-window loan-months containing RA (REO acquisition); never silently equated to a numeric 90+ status. |
| `duplicate_month_rows_12` | `int32` | Extra raw rows after grouping the first-window records by loan and reporting month. |
| `reported_age_disagreements_12` | `int32` | Number of in-window rows whose reported loan age differs from the original-date-based payment month. |
| `modified_in_window` | `bool` | True if modification Y/P appears during the first 12 original scheduled payment months. |
| `full_12_month_status_history` | `bool` | True if all 12 window months have known, unambiguous numeric statuses and there are no undated performance rows. |
| `paid_off_in_window` | `bool` | True if the reported voluntary payoff date falls within window_start through window_end. |
| `early_delinquency` | `int8` | 1 = confirmed numeric 90+ status within the window; 0 = complete 12-month numeric history with none; missing = unresolved. |
| `outcome_status` | `string` | Human-readable reason for the 1/0/missing label. See the cleaning report for counts. |
| `complete_primary_covariates` | `bool` | All five proposal covariates are present: credit_score, ltv, dti, interest_rate, original_loan_amount. |
| `outcome_observed` | `bool` | True if early_delinquency is 0 or 1, false if unresolved. |
| `model_complete_case` | `bool` | Known outcome and the five primary covariates present. Does not require all optional covariates. |
| `credit_score_missing` | `bool` | True when cleaned credit_score is missing. |
| `dti_missing` | `bool` | True when cleaned dti is missing. |
| `ltv_missing` | `bool` | True when cleaned ltv is missing. |
| `cltv_missing` | `bool` | True when cleaned cltv is missing. |
| `interest_rate_missing` | `bool` | True when cleaned interest_rate is missing. |
| `original_loan_amount_missing` | `bool` | True when cleaned original_loan_amount is missing. |
| `occupancy_status_missing` | `bool` | True when cleaned occupancy_status is missing. |
| `property_type_missing` | `bool` | True when cleaned property_type is missing. |
| `loan_purpose_missing` | `bool` | True when cleaned loan_purpose is missing. |
| `window_definition` | `string` | Constant: first_12_scheduled_payment_months, the user-approved time anchor. |
