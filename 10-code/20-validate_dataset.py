"""Reconstruct sampled labels independently with Arrow CSV + Python month arithmetic."""

from pathlib import Path
from collections import defaultdict
import json
import random
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as csv
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]  # repo root; this file lives in 10-code/
RAW_DIR = ROOT / "00-data" / "00-raw"
CLEAN_DIR = ROOT / "00-data" / "10-clean"


def month_index(value):
    if value is None or len(str(value)) != 6 or not str(value).isdigit():
        return None
    value = str(value)
    y, m = int(value[:4]), int(value[4:])
    if not 1 <= m <= 12:
        return None
    return y * 12 + m - 1


def validate_quarter(quarter):
    table = pq.read_table(CLEAN_DIR / "10-quarters" / f"loans_{quarter}.parquet")
    rows = table.select(
        [
            "loan_id",
            "first_payment_yyyymm_raw",
            "early_delinquency",
            "outcome_status",
            "observed_months_12",
            "first_90plus_payment_month",
            "cohort_file_mismatch",
        ]
    ).to_pylist()
    groups = defaultdict(list)
    for r in rows:
        groups[r["outcome_status"]].append(r)
    rng = random.Random(702)
    selected = {
        r["loan_id"]: r for g in groups.values() for r in rng.sample(g, min(30, len(g)))
    }
    for r in rows:
        if r["cohort_file_mismatch"]:
            selected[r["loan_id"]] = r
    for month in [1, 12]:
        for r in [x for x in rows if x["first_90plus_payment_month"] == month][:10]:
            selected[r["loan_id"]] = r
    ids = pa.array(list(selected), type=pa.string())
    histories = defaultdict(lambda: defaultdict(set))
    invalid = defaultdict(int)
    path = RAW_DIR / f"perf_{quarter}.txt"
    reader = csv.open_csv(
        path,
        read_options=csv.ReadOptions(
            autogenerate_column_names=True, block_size=8 * 1024 * 1024
        ),
        parse_options=csv.ParseOptions(delimiter="|", quote_char=False),
        convert_options=csv.ConvertOptions(
            include_columns=["f0", "f1", "f3"],
            column_types={"f0": pa.string(), "f1": pa.string(), "f3": pa.string()},
            strings_can_be_null=False,
        ),
    )
    for batch in reader:
        keep = pc.is_in(batch.column(0), value_set=ids)
        for row in batch.filter(keep).to_pylist():
            loan = row["f0"]
            period = month_index(row["f1"])
            start = month_index(selected[loan]["first_payment_yyyymm_raw"])
            if period is None:
                invalid[loan] += 1
                continue
            if start is not None and 0 <= period - start <= 11:
                histories[loan][period - start + 1].add(row["f3"].strip().upper())
    errors = []
    for loan, r in selected.items():
        h = histories[loan]
        valid = {
            m: int(next(iter(s)))
            for m, s in h.items()
            if len(s) == 1 and next(iter(s)).isdigit() and 1 <= len(next(iter(s))) <= 2
        }
        events = [m for m, s in valid.items() if s >= 3]
        expected = (
            1 if events else (0 if len(valid) == 12 and not invalid[loan] else None)
        )
        if expected != r["early_delinquency"] or len(h) != r["observed_months_12"]:
            errors.append(
                {"loan": loan, "expected": expected, "actual": r["early_delinquency"]}
            )
    result = {
        "source_file_cohort": quarter,
        "sampled_loans": len(selected),
        "raw_rows": reader.stats if hasattr(reader, "stats") else None,
        "errors": errors,
        "method": "Arrow CSV parsing; Python sets of months and status codes; independent of build SQL",
    }
    assert not errors, result
    print(f"{quarter}: {len(selected)} independent label checks passed", flush=True)
    return result


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument(
        "--quarters",
        nargs="+",
        default=[f"{y}Q{q}" for y in [2022, 2023] for q in range(1, 5)],
    )
    args = p.parse_args()
    results = [validate_quarter(q) for q in args.quarters]
    destination = (
        CLEAN_DIR
        / "20-audit"
        / ("20-independent_validation_" + ("_".join(args.quarters)) + ".json")
    )
    destination.write_text(json.dumps(results, indent=2, default=str))
