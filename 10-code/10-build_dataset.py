"""Build auditable loan-level outcomes from unmodified Freddie Mac raw files.

Window approved by Haoran: first 12 scheduled payment months, anchored to the
origination-file first-payment date (not a resettable performance loan age).
"""

from pathlib import Path
import argparse
import json
import time
import duckdb

ROOT = Path(__file__).resolve().parents[1]  # repo root; this file lives in 10-code/

# Output names inside the clean-data folder, numbered in the order they are generated.
TEMP_DIR = "00-temp"  # DuckDB spill space (build)
QUARTERS_DIR = "10-quarters"  # one Parquet per quarter (build)
AUDIT_DIR = "20-audit"  # audits (build, combine, validate)
MASTER_PARQUET = "30-loans_one_row_per_loan.parquet"  # combine
MASTER_CSV = "31-loans_one_row_per_loan.csv.gz"  # combine
OBSERVED_PARQUET = "32-loans_observed_outcome.parquet"  # combine
VERSION = "1.0.0"


def lit(value):
    return "'" + str(value).replace("'", "''") + "'"


def read_raw(con, path, width, name):
    cols = {f"c{i:02}": "VARCHAR" for i in range(1, width + 1)}
    con.read_csv(
        str(path),
        delimiter="|",
        header=False,
        columns=cols,
        quotechar="",
        escapechar="",
        strict_mode=True,
        ignore_errors=False,
        null_padding=False,
    ).create_view(name, replace=True)


def scalar(con, sql):
    return con.execute(sql).fetchall()[0][0]


def records(con, sql):
    cur = con.execute(sql)
    names = [a[0] for a in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def build_quarter(raw_dir, out_dir, quarter):
    started = time.time()
    out_dir = Path(out_dir)
    for d in [TEMP_DIR, QUARTERS_DIR, AUDIT_DIR]:
        (out_dir / d).mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET threads=4")
    con.execute("SET memory_limit='4GB'")
    con.execute(f"SET temp_directory={lit(out_dir / TEMP_DIR)}")
    con.execute("SET preserve_insertion_order=false")
    audit = {"quarter": quarter, "pipeline_version": VERSION}
    read_raw(con, Path(raw_dir) / f"orig_{quarter}.txt", 31, "orig_raw")
    audit["origination_raw_rows"] = scalar(con, "SELECT count(*) FROM orig_raw")
    con.execute(f"""
      CREATE TEMP TABLE orig AS
      WITH x AS (
        SELECT DISTINCT trim(c20) AS loan_id,
          c02 AS first_payment_yyyymm_raw,
          CASE WHEN regexp_full_match(c02, '[0-9]{{6}}')
               THEN try_strptime(c02, '%Y%m')::DATE END AS first_payment_date,
          try_cast(c01 AS DOUBLE) AS credit_score_raw,
          try_cast(c10 AS DOUBLE) AS dti_raw,
          try_cast(c12 AS DOUBLE) AS ltv_raw,
          try_cast(c09 AS DOUBLE) AS cltv_raw,
          try_cast(c13 AS DOUBLE) AS interest_rate_raw,
          try_cast(c11 AS DOUBLE) AS original_loan_amount_raw,
          trim(c08) AS occupancy_status_raw, trim(c18) AS property_type_raw,
          trim(c21) AS loan_purpose_raw, trim(c17) AS property_state,
          try_cast(c22 AS INTEGER) AS original_loan_term,
          try_cast(c23 AS INTEGER) AS number_of_borrowers_raw,
          trim(c03) AS first_time_homebuyer_raw
        FROM orig_raw
      )
      SELECT *, {lit(quarter)} AS source_file_cohort,
        '20'||substr(loan_id, 2, 2)||'Q'||substr(loan_id, 5, 1) AS origination_cohort,
        '20'||substr(loan_id, 2, 2)||'Q'||substr(loan_id, 5, 1) != {lit(quarter)} AS cohort_file_mismatch,
        2000 + try_cast(substr(loan_id, 2, 2) AS INTEGER) AS origination_year,
        try_cast(substr(loan_id, 5, 1) AS INTEGER) AS origination_quarter,
        CASE WHEN credit_score_raw BETWEEN 300 AND 850 THEN credit_score_raw END AS credit_score,
        CASE WHEN dti_raw BETWEEN 0 AND 65 THEN dti_raw END AS dti,
        CASE WHEN ltv_raw BETWEEN 1 AND 998 THEN ltv_raw END AS ltv,
        CASE WHEN cltv_raw BETWEEN 1 AND 998 THEN cltv_raw END AS cltv,
        CASE WHEN interest_rate_raw > 0 THEN interest_rate_raw END AS interest_rate,
        CASE WHEN original_loan_amount_raw > 0 THEN original_loan_amount_raw END AS original_loan_amount,
        CASE WHEN occupancy_status_raw IN ('P','I','S') THEN occupancy_status_raw END AS occupancy_status,
        CASE WHEN property_type_raw IN ('SF','CO','PU','MH','CP') THEN property_type_raw END AS property_type,
        CASE WHEN loan_purpose_raw IN ('P','C','N','R') THEN loan_purpose_raw END AS loan_purpose,
        CASE WHEN number_of_borrowers_raw BETWEEN 1 AND 10 THEN number_of_borrowers_raw END AS number_of_borrowers,
        CASE WHEN first_time_homebuyer_raw IN ('Y','N') THEN first_time_homebuyer_raw END AS first_time_homebuyer
      FROM x
    """)
    check(
        scalar(con, "SELECT count(*)-count(DISTINCT loan_id) FROM orig") == 0,
        f"{quarter}: conflicting origination records; no arbitrary row was selected",
    )
    check(
        scalar(
            con,
            "SELECT count(*) FROM orig WHERE loan_id IS NULL OR NOT regexp_full_match(loan_id, '[FA][0-9]{2}Q[1-4][0-9]{7}')",
        )
        == 0,
        f"{quarter}: invalid loan identifiers",
    )
    audit["cohort_file_mismatches"] = records(
        con,
        "SELECT loan_id, source_file_cohort, origination_cohort FROM orig WHERE cohort_file_mismatch",
    )
    audit["origination_unique_loans"] = scalar(con, "SELECT count(*) FROM orig")
    audit["origination_duplicates_removed"] = (
        audit["origination_raw_rows"] - audit["origination_unique_loans"]
    )
    print(f"{quarter}: reading performance records", flush=True)
    read_raw(con, Path(raw_dir) / f"perf_{quarter}.txt", 35, "perf_raw")
    con.execute("""
      CREATE TEMP TABLE perf AS
      SELECT trim(c01) AS loan_id,
        CASE WHEN regexp_full_match(c02, '[0-9]{6}')
             THEN try_strptime(c02, '%Y%m')::DATE END AS period,
        upper(trim(c04)) AS status_raw,
        CASE WHEN regexp_full_match(trim(c04), '[0-9]{1,2}')
             THEN try_cast(trim(c04) AS INTEGER) END AS delinquency_months,
        try_cast(c05 AS INTEGER) AS reported_loan_age,
        upper(trim(c08)) AS modification_flag,
        lpad(trim(c09), 2, '0') AS zero_balance_code,
        CASE WHEN regexp_full_match(c10, '[0-9]{6}')
             THEN try_strptime(c10, '%Y%m')::DATE END AS zero_balance_date
      FROM perf_raw
    """)
    check(
        scalar(con, "SELECT count(*) FROM perf p ANTI JOIN orig o USING (loan_id)")
        == 0,
        f"{quarter}: performance records without an origination match",
    )
    audit["performance_rows"] = scalar(con, "SELECT count(*) FROM perf")
    audit["performance_status_counts"] = records(
        con,
        "SELECT status_raw, count(*) AS rows FROM perf GROUP BY status_raw ORDER BY status_raw",
    )
    con.execute("""
      CREATE TEMP TABLE followup AS
      SELECT loan_id, count(*) AS performance_rows,
        min(period) AS first_observed_period, max(period) AS last_observed_period,
        count_if(period IS NULL) AS invalid_period_rows,
        min(zero_balance_date) FILTER (WHERE zero_balance_code='01') AS voluntary_payoff_date,
        min(zero_balance_date) FILTER (WHERE zero_balance_code IS NOT NULL) AS first_termination_date,
        bool_or(modification_flag IN ('Y','P')) AS ever_modified,
        count_if(status_raw='RA') AS reo_rows_all_periods
      FROM perf GROUP BY loan_id
    """)
    con.execute("""
      CREATE TEMP TABLE window_rows AS
      SELECT p.*, date_diff('month', o.first_payment_date, p.period)+1 AS payment_month
      FROM perf p JOIN orig o USING (loan_id)
      WHERE date_diff('month', o.first_payment_date, p.period) BETWEEN 0 AND 11
    """)
    con.execute("""
      CREATE TEMP TABLE monthly AS
      SELECT loan_id, period, payment_month, count(*) AS raw_rows,
        count(DISTINCT coalesce(status_raw, '<missing>')) AS distinct_statuses,
        min(delinquency_months) AS min_delinquency_months,
        max(delinquency_months) AS max_delinquency_months,
        bool_and(delinquency_months BETWEEN 0 AND 99 AND delinquency_months IS NOT NULL) AS all_numeric,
        bool_or(status_raw='RA') AS has_reo,
        bool_or(status_raw='XX' OR status_raw IS NULL) AS has_missing_status,
        bool_or(modification_flag IN ('Y','P')) AS has_modification,
        count_if(reported_loan_age != payment_month) AS age_disagreement_rows
      FROM window_rows GROUP BY loan_id, period, payment_month
    """)
    con.execute("""
      CREATE TEMP TABLE window_summary AS
      SELECT loan_id, count(*) AS observed_months_12,
        count_if(distinct_statuses=1 AND all_numeric) AS known_status_months_12,
        count_if(distinct_statuses=1 AND all_numeric AND min_delinquency_months>=3) AS delinquent_months_12,
        min(period) FILTER (WHERE distinct_statuses=1 AND all_numeric AND min_delinquency_months>=3) AS first_90plus_period,
        min(payment_month) FILTER (WHERE distinct_statuses=1 AND all_numeric AND min_delinquency_months>=3) AS first_90plus_payment_month,
        max(max_delinquency_months) FILTER (WHERE distinct_statuses=1 AND all_numeric) AS max_delinquency_months_12,
        count_if(distinct_statuses>1) AS conflicting_status_months_12,
        count_if(NOT all_numeric) AS nonnumeric_status_months_12,
        count_if(has_reo) AS reo_months_12,
        sum(raw_rows-1) AS duplicate_month_rows_12,
        sum(age_disagreement_rows) AS reported_age_disagreements_12,
        bool_or(has_modification) AS modified_in_window
      FROM monthly GROUP BY loan_id
    """)
    con.execute("""
      CREATE TEMP TABLE final AS
      WITH joined AS (
        SELECT o.*,
          first_payment_date AS window_start,
          (first_payment_date + INTERVAL 11 MONTH)::DATE AS window_end,
          coalesce(f.performance_rows,0) AS performance_rows,
          f.first_observed_period, f.last_observed_period,
          coalesce(f.invalid_period_rows,0) AS invalid_period_rows,
          f.voluntary_payoff_date, f.first_termination_date,
          coalesce(f.ever_modified,false) AS ever_modified,
          coalesce(w.observed_months_12,0) AS observed_months_12,
          coalesce(w.known_status_months_12,0) AS known_status_months_12,
          coalesce(w.delinquent_months_12,0) AS delinquent_months_12,
          w.first_90plus_period, w.first_90plus_payment_month, w.max_delinquency_months_12,
          coalesce(w.conflicting_status_months_12,0) AS conflicting_status_months_12,
          coalesce(w.nonnumeric_status_months_12,0) AS nonnumeric_status_months_12,
          coalesce(w.reo_months_12,0) AS reo_months_12,
          coalesce(w.duplicate_month_rows_12,0) AS duplicate_month_rows_12,
          coalesce(w.reported_age_disagreements_12,0) AS reported_age_disagreements_12,
          coalesce(w.modified_in_window,false) AS modified_in_window
        FROM orig o LEFT JOIN followup f USING (loan_id)
        LEFT JOIN window_summary w USING (loan_id)
      ), labeled AS (
        SELECT *,
          known_status_months_12=12 AND invalid_period_rows=0 AS full_12_month_status_history,
          coalesce(voluntary_payoff_date BETWEEN window_start AND window_end,false) AS paid_off_in_window,
          CASE WHEN first_payment_date IS NULL THEN NULL
               WHEN delinquent_months_12>0 THEN 1
               WHEN known_status_months_12=12 AND invalid_period_rows=0 THEN 0
               ELSE NULL END::TINYINT AS early_delinquency,
          CASE WHEN first_payment_date IS NULL THEN 'invalid_first_payment_date'
               WHEN delinquent_months_12>0 THEN 'observed_90plus'
               WHEN performance_rows=0 THEN 'no_performance_records'
               WHEN invalid_period_rows>0 THEN 'invalid_reporting_period'
               WHEN conflicting_status_months_12>0 THEN 'conflicting_monthly_status'
               WHEN known_status_months_12=12 THEN 'observed_no_90plus_full_12_months'
               WHEN reo_months_12>0 THEN 'reo_without_confirmed_90plus'
               WHEN nonnumeric_status_months_12>0 THEN 'unknown_monthly_status'
               WHEN voluntary_payoff_date BETWEEN window_start AND window_end THEN 'incomplete_followup_early_payoff'
               WHEN first_termination_date BETWEEN window_start AND window_end THEN 'incomplete_followup_other_termination'
               ELSE 'incomplete_monthly_followup' END AS outcome_status,
          credit_score IS NOT NULL AND dti IS NOT NULL AND ltv IS NOT NULL
             AND interest_rate IS NOT NULL AND original_loan_amount IS NOT NULL AS complete_primary_covariates
        FROM joined
      )
      SELECT * REPLACE (
        invalid_period_rows::INTEGER AS invalid_period_rows,
        known_status_months_12::INTEGER AS known_status_months_12,
        delinquent_months_12::INTEGER AS delinquent_months_12,
        conflicting_status_months_12::INTEGER AS conflicting_status_months_12,
        nonnumeric_status_months_12::INTEGER AS nonnumeric_status_months_12,
        reo_months_12::INTEGER AS reo_months_12,
        duplicate_month_rows_12::INTEGER AS duplicate_month_rows_12,
        reported_age_disagreements_12::INTEGER AS reported_age_disagreements_12
      ), early_delinquency IS NOT NULL AS outcome_observed,
        early_delinquency IS NOT NULL AND complete_primary_covariates AS model_complete_case,
        credit_score IS NULL AS credit_score_missing,
        dti IS NULL AS dti_missing, ltv IS NULL AS ltv_missing,
        cltv IS NULL AS cltv_missing, interest_rate IS NULL AS interest_rate_missing,
        original_loan_amount IS NULL AS original_loan_amount_missing,
        occupancy_status IS NULL AS occupancy_status_missing,
        property_type IS NULL AS property_type_missing,
        loan_purpose IS NULL AS loan_purpose_missing,
        'first_12_scheduled_payment_months' AS window_definition
      FROM labeled
    """)
    audit["outcome_counts"] = records(
        con,
        "SELECT outcome_status, early_delinquency, count(*) AS loans FROM final GROUP BY ALL ORDER BY outcome_status",
    )
    audit["missing_covariates"] = records(
        con,
        """SELECT count_if(credit_score IS NULL) AS credit_score,
      count_if(dti IS NULL) AS dti, count_if(ltv IS NULL) AS ltv,
      count_if(interest_rate IS NULL) AS interest_rate, count_if(original_loan_amount IS NULL) AS original_loan_amount,
      count_if(occupancy_status IS NULL) AS occupancy_status, count_if(property_type IS NULL) AS property_type,
      count_if(loan_purpose IS NULL) AS loan_purpose FROM final""",
    )[0]
    audit["validation"] = records(
        con,
        """SELECT count(*) AS rows, count(DISTINCT loan_id) AS unique_loans,
      count_if(early_delinquency=1 AND NOT (first_90plus_payment_month BETWEEN 1 AND 12)) AS positive_outside_window,
      count_if(early_delinquency=0 AND NOT full_12_month_status_history) AS negative_without_complete_history,
      count_if(observed_months_12>12) AS too_many_window_months,
      count_if(conflicting_status_months_12>0) AS loans_with_conflicting_months,
      count_if(reported_age_disagreements_12>0) AS loans_with_reported_age_disagreement,
      count_if(duplicate_month_rows_12>0) AS loans_with_duplicate_month_rows,
      count_if(performance_rows=0) AS loans_without_performance,
      count_if(invalid_period_rows>0) AS loans_with_invalid_period,
      count_if(first_payment_date IS NULL) AS loans_without_valid_first_payment,
      min(first_observed_period) AS first_performance_period, max(last_observed_period) AS last_performance_period
      FROM final""",
    )[0]
    v = audit["validation"]
    check(
        v["rows"] == v["unique_loans"] == audit["origination_unique_loans"],
        "Loan-level uniqueness/retention failed",
    )
    check(
        v["positive_outside_window"]
        == v["negative_without_complete_history"]
        == v["too_many_window_months"]
        == 0,
        "Outcome window validation failed",
    )
    con.execute(
        f"COPY (SELECT * FROM final ORDER BY loan_id) TO {lit(out_dir/QUARTERS_DIR/f'loans_{quarter}.parquet')} (FORMAT PARQUET, COMPRESSION ZSTD)"
    )
    con.execute(
        f"COPY (SELECT * FROM monthly WHERE distinct_statuses>1 OR NOT all_numeric OR raw_rows>1) TO {lit(out_dir/AUDIT_DIR/f'01-monthly_exceptions_{quarter}.parquet')} (FORMAT PARQUET, COMPRESSION ZSTD)"
    )
    audit["elapsed_seconds"] = round(time.time() - started, 2)
    (out_dir / AUDIT_DIR / f"00-audit_{quarter}.json").write_text(
        json.dumps(audit, indent=2, default=str)
    )
    con.close()
    print(
        f"{quarter}: complete, {v['rows']:,} loans; {audit['outcome_counts']}",
        flush=True,
    )
    return audit


def combine(out_dir, quarters):
    out_dir = Path(out_dir)
    con = duckdb.connect()
    con.execute("SET threads=4")
    paths = [str(out_dir / QUARTERS_DIR / f"loans_{q}.parquet") for q in quarters]
    con.read_parquet(paths, union_by_name=True).create_view("loans")
    n = scalar(con, "SELECT count(*) FROM loans")
    check(
        n == scalar(con, "SELECT count(DISTINCT loan_id) FROM loans"),
        "Duplicate loan IDs across cohorts",
    )
    final = out_dir / MASTER_PARQUET
    con.execute(
        f"COPY (SELECT * FROM loans ORDER BY loan_id) TO {lit(final)} (FORMAT PARQUET, COMPRESSION ZSTD)"
    )
    con.execute(
        f"COPY (SELECT * FROM loans ORDER BY loan_id) TO {lit(out_dir/MASTER_CSV)} (FORMAT CSV, HEADER true, COMPRESSION GZIP, NULL '')"
    )
    con.execute(
        f"COPY (SELECT * FROM loans WHERE outcome_observed ORDER BY loan_id) TO {lit(out_dir/OBSERVED_PARQUET)} (FORMAT PARQUET, COMPRESSION ZSTD)"
    )
    by_cohort = records(
        con,
        """SELECT origination_cohort, count(*) AS loans,
      count_if(early_delinquency=1) AS early_delinquency_1,
      count_if(early_delinquency=0) AS early_delinquency_0,
      count_if(early_delinquency IS NULL) AS unknown_outcome,
      count_if(model_complete_case) AS model_complete_cases,
      count_if(full_12_month_status_history) AS full_12_month_history
      FROM loans GROUP BY origination_cohort ORDER BY origination_cohort""",
    )
    summary = {
        "pipeline_version": VERSION,
        "quarters": quarters,
        "loans": n,
        "by_cohort": by_cohort,
        "outcome_status": records(
            con,
            "SELECT outcome_status, count(*) AS loans FROM loans GROUP BY outcome_status ORDER BY outcome_status",
        ),
        "missing_covariates": records(
            con,
            """SELECT count_if(credit_score IS NULL) AS credit_score,
        count_if(dti IS NULL) AS dti, count_if(ltv IS NULL) AS ltv,
        count_if(cltv IS NULL) AS cltv, count_if(interest_rate IS NULL) AS interest_rate,
        count_if(original_loan_amount IS NULL) AS original_loan_amount,
        count_if(occupancy_status IS NULL) AS occupancy_status,
        count_if(property_type IS NULL) AS property_type,
        count_if(loan_purpose IS NULL) AS loan_purpose FROM loans""",
        )[0],
    }
    (out_dir / AUDIT_DIR / "10-summary.json").write_text(
        json.dumps(summary, indent=2, default=str)
    )
    con.execute(
        f"COPY (SELECT origination_cohort, early_delinquency, outcome_status, count(*) AS loans FROM loans GROUP BY ALL ORDER BY ALL) TO {lit(out_dir/AUDIT_DIR/'11-cohort_outcomes.csv')} (HEADER true)"
    )
    print(json.dumps(summary, indent=2), flush=True)
    con.close()
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--raw-dir", type=Path, default=ROOT / "00-data" / "00-raw")
    p.add_argument("--output-dir", type=Path, default=ROOT / "00-data" / "10-clean")
    p.add_argument(
        "--quarters",
        nargs="+",
        default=[f"{y}Q{q}" for y in [2022, 2023] for q in range(1, 5)],
    )
    p.add_argument("--combine-only", action="store_true")
    p.add_argument("--no-combine", action="store_true")
    args = p.parse_args()
    if not args.combine_only:
        for q in args.quarters:
            build_quarter(args.raw_dir, args.output_dir, q)
    if not args.no_combine:
        combine(args.output_dir, args.quarters)
