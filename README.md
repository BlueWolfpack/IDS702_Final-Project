# Early Mortgage Delinquency and Credit Risk

**IDS 702 Final Project** · Haoran Wang, Laura Perkins, Masoma Shoayb

## Purpose

This project asks whether a borrower's credit score at origination is associated with **early mortgage delinquency** once other loan characteristics are accounted for, and whether that association differs between the 2022 and 2023 origination cohorts.

- **Data:** Freddie Mac Single-Family Loan-Level Dataset, 2022Q1–2023Q4 origination cohorts. It covers 2,512,503 loans linked to 99,168,511 monthly performance records, with reporting through June 2026.
- **Outcome:** `early_delinquency` = 1 if the loan reaches 90+ days past due in any of its **first 12 scheduled payment months**. The window is anchored to the first-payment date in the origination file. The outcome is 0 only when all 12 months are observed and none reaches 90+ days. Otherwise it is missing (for example, early payoff before 12 months are observed). See [`30-docs/10-CLEANING_REPORT.md`](30-docs/10-CLEANING_REPORT.md) for the exact rules.
- **Model:** Logistic regression of early delinquency on credit score. It adjusts for LTV, DTI, interest rate, loan amount, occupancy, property type and loan purpose, and includes a credit score × origination year interaction. The final model uses natural cubic splines for the continuous predictors.

### Key findings

- Higher credit scores are associated with lower odds of early delinquency after adjustment. In the initial adjusted model, a 10-point increase in credit score corresponds to about 17.4% lower odds.
- The refined (spline) interaction model finds that the credit score association differs between the 2022 and 2023 cohorts (p = 0.0021). The linear interaction model did not (p = 0.107).
- These are observational associations, not causal effects. Loans with unresolved outcomes (mostly early payoffs) are excluded from the model, which may introduce selection bias.

Full results are in [`20-report/10-final_report.pdf`](20-report/10-final_report.pdf).

## Workflow

```mermaid
flowchart LR
    A["Freddie Mac SFLLD<br/>(team Google Drive)"] -->|download| B["00-data/00-raw/<br/>orig_YYYYQn.txt<br/>perf_YYYYQn.txt"]
    T["10-code/00-test_cleaning.py<br/>synthetic hand-labeled loans"] -.->|tests| C
    B --> C["10-code/10-build_dataset.py<br/>DuckDB, one quarter at a time"]
    C --> Q["00-data/10-clean/10-quarters/<br/>loans_YYYYQn.parquet"]
    Q -->|combine| M["00-data/10-clean/<br/>30-loans_one_row_per_loan.parquet"]
    C --> AU["00-data/10-clean/20-audit/<br/>audits, exceptions, summary"]
    Q --> V["10-code/20-validate_dataset.py<br/>independent re-check of sampled labels"]
    B --> V
    V --> AU
    M --> R["20-report/00-final_report.qmd<br/>R + Quarto"]
    R --> P["20-report/10-final_report.pdf"]
```

You can skip the dashed steps: the master Parquet is committed, so you can render the report without rebuilding the data.

## Repository structure

Folders and files are numbered in the order they are used or generated.

```
IDS702_Final-Project/
├── README.md
├── requirements.txt                       # Python dependencies (pinned)
├── IDS702_Final-Project.Rproj             # open in RStudio
├── 00-data/
│   ├── 00-raw/                            # not committed: 16 Freddie Mac .txt files from Drive
│   └── 10-clean/                          # written by 10-code/10-build_dataset.py
│       ├── 00-temp/                       # DuckDB spill space (not committed)
│       ├── 10-quarters/                   # one Parquet per quarter (not committed)
│       ├── 20-audit/                      # build, combine and validation audits (committed)
│       ├── 30-loans_one_row_per_loan.parquet   # master dataset (committed)
│       ├── 31-loans_one_row_per_loan.csv.gz    # same data as CSV (not committed)
│       └── 32-loans_observed_outcome.parquet   # known outcomes only (not committed)
├── 10-code/
│   ├── 00-test_cleaning.py                # unit tests on synthetic loans
│   ├── 10-build_dataset.py                # raw files -> one row per loan, with outcome
│   └── 20-validate_dataset.py             # independent check against the raw files
├── 20-report/
│   ├── 00-final_report.qmd                # analysis, models, memo and appendix
│   └── 10-final_report.pdf                # rendered report
└── 30-docs/
    ├── 00-project_proposal.pdf
    ├── 10-CLEANING_REPORT.md              # outcome rules, cleaning decisions, build results
    └── 20-DATA_DICTIONARY.md              # definition of every output column
```

Root config files, the Freddie Mac raw file names and the per-quarter files (`loans_YYYYQn.parquet`) aren't numbered. Those names are fixed by the tools or the data source, or already sort in time order.

## Setup

### Prerequisites

- Python 3.12 or newer
- R (4.3 or newer) and, optionally, RStudio
- [Quarto](https://quarto.org/docs/get-started/)
- LaTeX for PDF output. If you don't have it, run `quarto install tinytex` once.

### 1. Clone the repository

```bash
git clone https://github.com/BlueWolfpack/IDS702_Final-Project.git
cd IDS702_Final-Project
```

### 2. Create the Python environment

`.venv` is not committed. Each person builds their own.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (Git Bash):

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
```

If you use conda, run `conda deactivate` first so the venv uses a single Python. If imports fail with NumPy "C-extensions" errors, delete `.venv` and create it again.

### 3. Install R packages (once)

```r
install.packages(c("arrow", "dplyr", "ggplot2", "broom", "car",
                   "knitr", "scales", "tibble", "tidyselect"))
```

## Running the project

### Option A: render the report from the committed dataset

```bash
quarto render 20-report/00-final_report.qmd
```

This writes `20-report/10-final_report.pdf`. You can also open `20-report/00-final_report.qmd` in RStudio and click **Render**. The report reads `00-data/10-clean/30-loans_one_row_per_loan.parquet`. The model fits use about 2.4 million loans, so rendering takes a few minutes and several GB of RAM.

### Option B: rebuild the dataset from the raw files

1. Download the files from the [project Google Drive folder](https://drive.google.com/drive/folders/1wcYV5-2_TSR5FxkU4TL7xdaeFkxauKCt?usp=drive_link). Place the 16 unzipped files, `orig_YYYYQn.txt` and `perf_YYYYQn.txt` for 2022Q1–2023Q4, directly in `00-data/00-raw/`.
2. With the venv active, run the following from the repo root:

   ```bash
   python 10-code/00-test_cleaning.py      # ~1 s, synthetic data only
   python 10-code/10-build_dataset.py      # builds all 8 quarters, then combines them
   python 10-code/20-validate_dataset.py   # independently re-checks sampled labels
   ```

3. Render the report as in Option A.

`10-build_dataset.py` uses DuckDB with 4 threads and a 4 GB memory limit, spilling to `00-data/10-clean/00-temp/` as needed. Useful flags:

| Command | Effect |
|---|---|
| `--quarters 2023Q4 --no-combine` | Rebuild one quarter without overwriting the combined file |
| `--combine-only` | Combine the eight existing quarter outputs |
| `--raw-dir PATH --output-dir PATH` | Read or write somewhere other than `00-data/` |

Don't run the default combine step on a partial list of quarters unless you want a partial master dataset.

## Data source

- [Freddie Mac Single-Family Loan-Level Dataset](https://www.freddiemac.com/research/loanlevel-datasets)
- [General User Guide](https://www.freddiemac.com/fmac-resources/research/pdf/user_guide.pdf) · [FAQ](https://www.freddiemac.com/fmac-resources/research/pdf/faq.pdf) · [Release 47 changes](https://www.freddiemac.com/fmac-resources/research/pdf/disclosure-changes-summary.pdf)

The raw files are not in the repository because of their size (about 12 GB for the 16 files). Get them from the team Drive folder linked above.