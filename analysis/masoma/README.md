# Mortgage Delinquency — Statistical Modeling and Analysis

## Overview

This section of the IDS 702 final project examines the relationship between borrower credit scores and early mortgage delinquency using Freddie Mac's Single-Family Loan-Level Dataset for the 2022 and 2023 origination cohorts.

The statistical analysis, visualizations, and final report were developed in R using Quarto.

## Research Questions

1. Does a borrower's credit score at mortgage origination have a significant association with early mortgage delinquency after adjusting for other loan characteristics?
2. Does this association differ across the 2022 and 2023 origination cohorts?

Early mortgage delinquency is defined as reaching 90 or more days past due during the first 12 scheduled payment months.

## Data Preparation

The analysis uses the cleaned `loans_one_row_per_loan.parquet` dataset, covering all eight quarters of 2022 and 2023.

| Description | Number of loans |
|---|---:|
| Original dataset | 2,512,503 |
| Excluded due to unresolved outcomes | 142,759 |
| Excluded due to missing model covariates | 797 |
| Final analytical sample | 2,368,947 |
| Early delinquency events | 16,310 |

The upstream data cleaning process and validation are documented in [`analysis/haoran/`](../haoran/).

## Exploratory Data Analysis

The exploratory analysis includes:

- Outcome distribution and delinquency rates.
- Descriptive statistics for continuous predictors.
- Credit score distributions by delinquency status.
- Delinquency rates across credit score groups and origination years.
- Missing value and predictor range checks.
- Correlation analysis.

## Statistical Modeling

Binary logistic regression was used to examine the association between borrower credit scores and early mortgage delinquency.

Five main models were fitted:

| Model | Description |
|---|---|
| Model 1 | Unadjusted logistic regression using credit score |
| Model 2 | Adjusted logistic regression |
| Model 3 | Adjusted model with a credit score and origination year interaction |
| Model 4 | Refined adjusted model accounting for nonlinear relationships |
| Model 5 | Refined model with a credit score and origination year interaction |

The adjustment variables include:

- Loan-to-value ratio (LTV)
- Debt-to-income ratio (DTI)
- Mortgage interest rate
- Original loan amount
- Occupancy status
- Property type
- Loan purpose

The final two models use natural cubic splines to account for departures from linearity and include the additional categorical predictors.

## Model Assessment

The statistical models were assessed using:

- Variance Inflation Factors (VIF)
- Linearity in the logit
- Model convergence
- Separation screening
- Leverage and Cook's distance for the initial adjusted model
- Wald hypothesis tests
- Likelihood ratio tests
- Akaike Information Criterion (AIC)

The refined interaction model was selected as the final model based on the model assessment and comparison results.

## Key Findings

- Higher borrower credit scores are significantly associated with lower early mortgage delinquency risk after adjusting for other loan characteristics.
- In the initial adjusted model, a 10-point increase in credit score was associated with approximately 17.4% lower odds of early delinquency.
- The original linear interaction model did not identify a statistically significant difference in the credit score association across cohorts (p = 0.1073).
- The refined nonlinear interaction model identified a statistically significant difference across cohorts (p = 0.0021).
- Estimated delinquency probabilities were higher for the 2022 cohort than for the 2023 cohort across the displayed credit score range.

These results describe statistical associations rather than causal relationships. The interaction findings also depend on the model specification.

## Files

| File | Description |
|---|---|
| `Modeling.qmd` | Complete R analysis, visualizations, statistical models, diagnostics, data science memo, and technical appendix |
| `Modeling.pdf` | Rendered report for team review |
| `README.md` | Modeling documentation and reproduction instructions |

## Reproducing the Analysis

### Requirements

- R
- RStudio
- Quarto
- LaTeX for PDF rendering

Main R packages:

- arrow
- dplyr
- ggplot2
- broom
- car
- knitr
- scales

### Instructions

From the repository root, run the following command. The report uses the [committed cleaned Parquet](../haoran/data/clean/loans_one_row_per_loan.parquet) by default. You can also open `Modeling.qmd` in RStudio and click **Render**.

```bash
quarto render analysis/masoma/Modeling.qmd
```

To rebuild the Parquet during the render, install DuckDB 2.0.1 and PyArrow 26.0.1 in Python 3.12, then set `IDS702_RAW_DIR` to the absolute directory containing the eight `orig_YYYYQn.txt` / `perf_YYYYQn.txt` pairs. Set `IDS702_PYTHON` to the Python executable if it differs from `python3`. The hidden Python section builds and validates a temporary dataset. The R analysis reads that dataset in the same render.

The analysis uses more than two million mortgage observations, so rendering may require substantial memory and computation.

## Limitations

- The analysis is observational and does not establish causality.
- Excluding loans with unresolved outcomes may introduce selection bias.
- The findings are limited to the Freddie Mac 2022 and 2023 origination cohorts.
- Influence diagnostics were performed on the initial adjusted model and were not repeated for the refined model.
- Further validation is needed before applying the results to operational lending decisions.

## Data Source

[Freddie Mac Single-Family Loan-Level Dataset](https://www.freddiemac.com/research/loanlevel-datasets)