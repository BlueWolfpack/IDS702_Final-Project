# Open IDS702_Independent.Rproj in RStudio first.
# Main dataset: one row for every origination loan; no imputation or model fitting.
if (requireNamespace("arrow", quietly = TRUE)) {
  loans <- as.data.frame(arrow::read_parquet(
    "data/clean/loans_one_row_per_loan.parquet"
  ))
} else {
  # The compressed CSV contains the same rows and columns as the Parquet file.
  # Install arrow for faster, lower-memory loading if desired.
  loans <- read.csv(
    gzfile("data/clean/loans_one_row_per_loan.csv.gz"),
    na.strings = "", stringsAsFactors = FALSE
  )
  flag_columns <- c(
    "cohort_file_mismatch", "ever_modified", "modified_in_window",
    "full_12_month_status_history", "paid_off_in_window",
    "complete_primary_covariates", "outcome_observed", "model_complete_case",
    grep("_missing$", names(loans), value = TRUE)
  )
  for (column in flag_columns) {
    if (is.character(loans[[column]])) {
      loans[[column]] <- tolower(loans[[column]]) == "true"
    }
  }
  date_columns <- c(
    "first_payment_date", "window_start", "window_end",
    "first_observed_period", "last_observed_period", "voluntary_payoff_date",
    "first_termination_date", "first_90plus_period"
  )
  loans[date_columns] <- lapply(loans[date_columns], as.Date)
}

stopifnot(nrow(loans) == length(unique(loans$loan_id)))
table(loans$early_delinquency, useNA = "ifany")
table(loans$origination_cohort, loans$outcome_status)

# NA means unresolved follow-up, not 'no delinquency'.
# This subset keeps known outcomes and still retains missing covariates.
observed_loans <- loans[!is.na(loans$early_delinquency), ]
observed_loans$origination_year <- factor(
  observed_loans$origination_year, levels = c(2022, 2023)
)

# Optional complete cases for the proposal's five numeric covariates.
# Keep this separate: removing missing predictors is an analysis choice.
analysis_loans <- observed_loans[
  complete.cases(observed_loans[c(
    "credit_score", "ltv", "dti", "interest_rate", "original_loan_amount"
  )]),
]

# Useful units for your later coefficient interpretations.
analysis_loans$credit_score_10 <- analysis_loans$credit_score / 10
analysis_loans$loan_amount_10000 <- analysis_loans$original_loan_amount / 10000

# Follow-up flags are diagnostics; do not automatically add them as predictors.
# No regression is fitted here so you can choose and conduct your own analysis.
