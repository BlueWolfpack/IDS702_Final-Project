"""Independent hand-labeled fixtures for outcome boundaries and censoring."""

from pathlib import Path
import tempfile
import unittest
import duckdb
import importlib.util

# The build script's file name starts with a number, so it can't be imported
# with a plain `import`; load it from its path instead.
_spec = importlib.util.spec_from_file_location(
    "build_dataset", Path(__file__).with_name("10-build_dataset.py")
)
build_dataset = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_dataset)
build_quarter, combine = build_dataset.build_quarter, build_dataset.combine
QUARTERS_DIR, MASTER_CSV = build_dataset.QUARTERS_DIR, build_dataset.MASTER_CSV


class OutcomeTests(unittest.TestCase):
    def test_hand_labeled_cases(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            raw = root / "raw"
            raw.mkdir()
            orig = []
            perf = []

            def origination(i, fico="720", first="202301", dti="35"):
                x = [""] * 31
                for col, val in {
                    1: fico,
                    2: first,
                    3: "N",
                    8: "P",
                    9: "80",
                    10: dti,
                    11: "200000",
                    12: "80",
                    13: "5.5",
                    17: "NC",
                    18: "SF",
                    20: f"F23Q1{i:07}",
                    21: "P",
                    22: "360",
                    23: "1",
                }.items():
                    x[col - 1] = val
                orig.append("|".join(x))

            def payment(i, m, status="00", age=None, mod="", payoff=False):
                # m=1 is Jan 2023; m=0 is Dec 2022; m=13 is Jan 2024.
                total = 2023 * 12 + (m - 1)
                period = f"{total//12:04}{total%12+1:02}"
                x = [""] * 35
                for col, val in {
                    1: f"F23Q1{i:07}",
                    2: period,
                    3: "200000",
                    4: status,
                    5: str(m if age is None else age),
                    8: mod,
                    9: "01" if payoff else "",
                    10: period if payoff else "",
                }.items():
                    x[col - 1] = val
                perf.append("|".join(x))

            for i in range(1, 16):
                origination(
                    i,
                    fico="9999" if i == 10 else "720",
                    first="202313" if i == 11 else "202301",
                    dti="999" if i == 10 else "35",
                )
            # 1: event in month 3, despite no later records.
            for m in range(1, 4):
                payment(1, m, "03" if m == 3 else "00")
            # 2: complete event-free window.
            for m in range(1, 13):
                payment(2, m)
            # 3: events in month 0 and 13 are excluded.
            for m in range(1, 13):
                payment(3, m)
            payment(3, 0, "09")
            payment(3, 13, "04")
            # 4: insufficient non-event follow-up.
            for m in range(1, 12):
                payment(4, m)
            # 5: modified reported age must not reset original window.
            for m in range(1, 13):
                payment(5, m)
            payment(5, 13, "03", age=1, mod="Y")
            # 6/7: RA and XX cannot supply a known numeric non-event.
            for m in range(1, 13):
                payment(6, m, "RA" if m == 7 else "00")
                payment(7, m, "XX" if m == 7 else "00")
            # 8: conflicting duplicate status is quarantined; 9: exact duplicate is harmless.
            for m in range(1, 13):
                payment(8, m)
                payment(9, m)
            payment(8, 4, "03")
            payment(9, 4)
            # 10: missing covariates are preserved independently of a known outcome.
            for m in range(1, 13):
                payment(10, m)
            payment(11, 1, "03")  # invalid first payment date -> unknown
            # 12: no performance records at all.
            # 13: voluntary early payoff retains unknown primary outcome.
            for m in range(1, 5):
                payment(13, m, payoff=m == 4)
            # 14: event on final month included; 15: event in first month included.
            payment(14, 12, "03")
            payment(15, 1, "99")
            orig.append(orig[1])  # exact duplicate origination analysis record
            (raw / "orig_2023Q1.txt").write_text("\n".join(orig) + "\n")
            (raw / "perf_2023Q1.txt").write_text("\n".join(perf) + "\n")
            audit = build_quarter(raw, root / "out", "2023Q1")
            con = duckdb.connect()
            df = con.read_parquet(
                str(root / "out" / QUARTERS_DIR / "loans_2023Q1.parquet")
            ).df()
            got = {
                int(r.loan_id[-7:]): (
                    None
                    if r.early_delinquency is None or str(r.early_delinquency) == "<NA>"
                    else int(r.early_delinquency)
                )
                for r in df.itertuples()
            }
            self.assertEqual(
                got,
                {
                    1: 1,
                    2: 0,
                    3: 0,
                    4: None,
                    5: 0,
                    6: None,
                    7: None,
                    8: None,
                    9: 0,
                    10: 0,
                    11: None,
                    12: None,
                    13: None,
                    14: 1,
                    15: 1,
                },
            )
            self.assertEqual(audit["origination_duplicates_removed"], 1)
            missing = df[df.loan_id == "F23Q10000010"].iloc[0]
            self.assertTrue(__import__("pandas").isna(missing.credit_score))
            self.assertTrue(__import__("pandas").isna(missing.dti))
            self.assertFalse(missing.model_complete_case)
            self.assertEqual(
                df[df.loan_id == "F23Q10000008"].iloc[0].conflicting_status_months_12, 1
            )
            result = combine(root / "out", ["2023Q1"])
            self.assertEqual(result["loans"], 15)
            self.assertTrue((root / "out" / MASTER_CSV).exists())
            con.close()

    def test_identifier_cohort_preserved_when_filename_differs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            raw = root / "raw"
            raw.mkdir()
            o = [""] * 31
            o[0] = "710"
            o[1] = "202211"
            o[19] = "F22Q30000001"
            p = [""] * 35
            p[0] = o[19]
            p[1] = "202211"
            p[3] = "03"
            p[4] = "1"
            (raw / "orig_2022Q4.txt").write_text("|".join(o) + "\n")
            (raw / "perf_2022Q4.txt").write_text("|".join(p) + "\n")
            audit = build_quarter(raw, root / "out", "2022Q4")
            con = duckdb.connect()
            row = (
                con.read_parquet(
                    str(root / "out" / QUARTERS_DIR / "loans_2022Q4.parquet")
                )
                .project(
                    "source_file_cohort,origination_cohort,cohort_file_mismatch,early_delinquency"
                )
                .fetchall()[0]
            )
            self.assertEqual(row, ("2022Q4", "2022Q3", True, 1))
            self.assertEqual(len(audit["cohort_file_mismatches"]), 1)
            con.close()


if __name__ == "__main__":
    unittest.main()
