"""Self-contained checks for the companion tool. All inputs in this file are synthetic."""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from result_check import (KEY, SPLIT, CONTEXT, LIMITS, ORIGINAL, CheckError,
                          check_table, decode_json, run, digest)

META = dict(time_kind="elapsed", time_unit="d", time_origin="adult emergence",
            minimum_training_time=1, maximum_training_time=79,
            selected_family="ENET", selected_config="ENET_008")
VALUES = ["-0.125", "0", "0.500", "1", "79.0", "79.000000000000000001"]
EVAL = [*KEY, "family_id", "config_id", "predicted", "status", "scheme"]
PRED = ["spectrum_id", "prediction", *CONTEXT, ORIGINAL]
FOLD = [*SPLIT, *CONTEXT, *LIMITS]


def blob(keys, table):
    buf = io.StringIO(newline="")
    wr = csv.writer(buf)
    wr.writerow(keys)
    wr.writerows(table)
    return buf.getvalue().encode("utf-8-sig")


def raw(values=VALUES, meta=META, outside=("True", "True", "True", "False", "False", "True")):
    return [[f"{i:03}", s, *(meta[k] for k in CONTEXT), out]
            for i, (s, out) in enumerate(zip(values, outside, strict=True))]


def evaluation():
    return [["HOLDOUT", "1", "holdout", label, "001", "ENET", "ENET_008",
             "-2.000", "ok", "group_holdout"] for label in ("ENET", "SELECTOR")]


def batch(rows=None, meta=META):
    return check_table(blob(PRED, raw() if rows is None else rows), meta, "unlabelled")[1]


def ev(rows, ranges=None, header=EVAL):
    buf = None if ranges is None else blob(FOLD, ranges)
    return check_table(blob(header, rows), META, "evaluation", buf)[1]


def flags(data):
    return [(r["check_outside_range"], r["check_negative_elapsed"]) for r in data]


def nested():
    data, splits = [], []
    for i, (rep, fold, a, b) in enumerate([(1, 1, 1, 3), (1, 2, 2, 4), (2, 1, 2, 5)]):
        key = [f"R{rep}O{fold}", str(rep), str(fold)]
        splits.append([*key, "elapsed", "d", "adult emergence", a, b])
        for row in evaluation():
            row[:3] = key
            row[4] = "002" if i == 1 else "001"
            row[7] = "1.5"
            row[-1] = "group_nested"
            data.append(row)
    return data, splits


class Boundary(unittest.TestCase):
    def test_elapsed_endpoints_and_unrounded_text(self):
        rows = batch()
        self.assertEqual(flags(rows), [("TRUE", "TRUE"), ("TRUE", "FALSE"),
                                       ("TRUE", "FALSE"), ("FALSE", "FALSE"),
                                       ("FALSE", "FALSE"), ("TRUE", "FALSE")])
        self.assertEqual([r["prediction"] for r in rows], VALUES)
        self.assertIn("不可作为有效个体日龄", rows[0]["check_note_zh"])
        self.assertEqual(rows[1]["spectrum_id"], "001")

    def test_negative_zero_and_tiny_negative(self):
        m = dict(META, minimum_training_time=0)
        t = batch(raw(["-0.00", "-1e-13"], m, ["False", "True"]), m)
        self.assertEqual(flags(t), [("FALSE", "FALSE"), ("TRUE", "TRUE")])

    def test_hours_and_custom_training_limits(self):
        m = dict(META, time_unit="h", minimum_training_time=2, maximum_training_time=24)
        t = batch(raw(["1", "2", "24", "25"], m, ["True", "False", "False", "True"]), m)
        self.assertEqual([x[0] for x in flags(t)], ["TRUE", "FALSE", "FALSE", "TRUE"])

    def test_relative_index_can_be_negative(self):
        m = dict(META, time_kind="relative_sampling_day", time_origin="start",
                 time_unit="day_index", minimum_training_time=-2, maximum_training_time=5)
        t = batch(raw(["-3", "-1", "6"], m, ["True", "False", "True"]), m)
        self.assertEqual(flags(t), [("TRUE", "NA"), ("FALSE", "NA"), ("TRUE", "NA")])

    def test_unclear_target_origin_or_unit(self):
        for k in CONTEXT:
            m = dict(META, **{k:"unknown"})
            self.assertEqual(flags(batch(raw(meta=m), m)), [("REVIEW", "REVIEW")] * 6)
        m = dict(META, time_origin="")
        self.assertEqual(flags(batch(raw(meta=m), m))[0], ("REVIEW", "REVIEW"))

    def test_conflicting_units_origin_and_kind(self):
        for index, value in [(2,"relative_sampling_day"),(3,"h"),(4,"pupation")]:
            rows = raw()
            rows[1][index] = value
            with self.assertRaisesRegex(CheckError,"conflicts"):
                batch(rows)

    def test_invalid_metadata_bounds(self):
        for m in [dict(META, maximum_training_time=0), dict(META, minimum_training_time=-1),
                  dict(META, maximum_training_time="inf"), dict(META, minimum_training_time=None),
                  dict(META, time_unit="day_index")]:
            with self.assertRaises(CheckError):
                batch(raw(meta=m), m)

    def test_inconsistent_original_flag(self):
        rows = raw()
        rows[0][-1] = "False"
        with self.assertRaisesRegex(CheckError, "disagrees"):
            batch(rows)

    def test_nonfinite_and_invalid_values(self):
        for x in ["nan", "NaN", "Infinity", "-inf", "n/a", "", "1_0", "1,5"]:
            rr = raw()
            rr[1][1] = x
            with self.assertRaisesRegex(CheckError, "line 3"):
                batch(rr)

    def test_unlabelled_input_forbids_targets(self):
        for target in ["y", "observed", "age", "time_value", "reference_day"]:
            with self.assertRaisesRegex(CheckError, "unexpected columns"):
                check_table(blob(PRED+[target], [r+["2"] for r in raw()]), META, "unlabelled")

    def test_shuffled_input_ids_and_preservation(self):
        rows = raw()
        rows[1][0] = "01"
        rows[2][0] = "1"
        def keyed(rs):
            return {r["spectrum_id"]:r for r in rs}
        self.assertEqual(keyed(batch(rows)), keyed(batch(rows[::-1])))
        self.assertEqual([r["spectrum_id"] for r in batch(rows[::-1])], [x[0] for x in rows[::-1]])

    def test_duplicate_or_blank_spectrum_id(self):
        for bad in ["000", " ", "", " 010"]:
            rows = raw()
            rows[-1][0] = bad
            with self.assertRaises(CheckError):
                batch(rows)


class Grouped(unittest.TestCase):
    def test_holdout_alias_preserved(self):
        rows = ev(evaluation()[::-1])
        self.assertEqual([(x["object"], x["check_alias_of"]) for x in rows],
                         [("SELECTOR","ENET"),("ENET","")])

    def test_unchanged_if_reference_fields_change(self):
        old = evaluation()
        t = ev([r+["999"] for r in old], header=EVAL+["observed"])
        self.assertEqual(flags(t), flags(ev(old)))
        self.assertEqual(t[0]["observed"], "999")

    def test_alias_inconsistency(self):
        rows = evaluation()
        rows[-1][7] = "-2.1"
        with self.assertRaisesRegex(CheckError, "inconsistent SELECTOR"):
            ev(rows)

    def test_failed_prediction(self):
        rows = evaluation()
        rows[0][-2] = "failed"
        with self.assertRaisesRegex(CheckError, "failed prediction"):
            ev(rows)

    def test_missing_and_duplicate_compound_keys(self):
        for j in range(len(KEY)):
            rows = evaluation()
            rows[0][j] = ""
            with self.assertRaises(CheckError):
                ev(rows)
        with self.assertRaisesRegex(CheckError,"duplicate key"):
            ev(evaluation()*2)
        with self.assertRaisesRegex(CheckError,"missing columns"):
            ev([r[1:] for r in evaluation()], header=EVAL[1:])

    def test_unbalanced_coverage(self):
        rows = evaluation()
        rows[1][4] = "new"
        with self.assertRaisesRegex(CheckError,"ID coverage"):
            ev(rows)

    def test_model_configuration_conflict(self):
        rows = evaluation()
        rows[-1][6] = "ENET_001"
        with self.assertRaisesRegex(CheckError,"model mismatch"):
            ev(rows)

    def test_nested_split_specific_bounds(self):
        data, splits = nested()
        result = ev(data, splits[::-1])
        self.assertEqual([f[0] for f in flags(result)], ["FALSE"]*2 + ["TRUE"]*4)
        self.assertEqual(ev(data[::-1],splits), result[::-1])

    def test_nested_cannot_reuse_global_limits(self):
        data, splits = nested()
        for bad in [None, splits[1:], splits * 2]:
            with self.assertRaises(CheckError):
                ev(data, bad)
        splits[0][4] = "h"
        with self.assertRaisesRegex(CheckError, "time_unit"):
            ev(data, splits)

    def test_reject_ambiguous_or_incomplete_table(self):
        with self.assertRaisesRegex(CheckError, "duplicate CSV header"):
            ev(evaluation(), header=EVAL+["object"])
        with self.assertRaisesRegex(CheckError, "malformed CSV"):
            ev([r[:-1] for r in evaluation()])
        with self.assertRaisesRegex(CheckError, "empty input"):
            batch([])
        with self.assertRaisesRegex(CheckError, "duplicate JSON key"):
            decode_json(b'{"time_kind":"elapsed","time_kind":"index"}')


class Artifacts(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name)
        self.meta = self.base / "metadata.json"
        self.csv = self.base / "predictions.csv"
        self.out = self.base / "checked"
        self.meta.write_text(json.dumps(META), encoding="utf-8")
        self.csv.write_bytes(blob(PRED, raw()))

    def execute(self):
        return run("unlabelled", self.csv, self.meta, self.out)

    def test_never_overwrite_or_change_source(self):
        source = self.csv.read_bytes()
        report = self.execute()
        self.assertEqual(self.csv.read_bytes(), source)
        output = (self.out / "checks.csv").read_bytes()
        self.assertEqual(digest(output), report["checks_sha256"])
        with self.assertRaisesRegex(CheckError, "directory exists"):
            self.execute()
        self.assertEqual(output, (self.out / "checks.csv").read_bytes())

    def test_no_partial_report_after_bad_row(self):
        self.csv.write_bytes(blob(PRED,raw()+[raw()[-1]]))
        with self.assertRaises(CheckError):
            self.execute()
        self.assertFalse(self.out.exists())

    def test_invalid_metadata_manifest(self):
        (self.base / "SHA256.json").write_text('{"metadata.json":"bad"}', encoding="utf-8")
        with self.assertRaisesRegex(CheckError,"metadata hash mismatch"):
            self.execute()

    def test_receipt_and_model_binding(self):
        mf = self.base / "SHA256.json"
        mf.write_text(json.dumps({"metadata.json":digest(self.meta.read_bytes())}),encoding="utf-8")
        rec = {"model_manifest_sha256":digest(mf.read_bytes()),
               "prediction_sha256":digest(self.csv.read_bytes()), "rows":6}
        for name,value in [("prediction_sha256","changed"), ("model_manifest_sha256","wrong"), ("rows",5)]:
            (self.base / "receipt.json").write_text(json.dumps(dict(rec, **{name:value})),encoding="utf-8")
            with self.assertRaises(CheckError):
                self.execute()
        (self.base / "receipt.json").write_text(json.dumps(rec),encoding="utf-8")
        self.assertEqual(self.execute()["metadata_binding"], "receipt_and_manifest")

    def test_eval_model_binding(self):
        self.csv.write_bytes(blob(EVAL, evaluation()))
        (self.base / "SHA256.json").write_text(json.dumps({
            "metadata.json":digest(self.meta.read_bytes()), "model.rds":"a"}),encoding="utf-8")
        (self.base / "final_lock.json").write_text('{"model_sha256":"b"}',encoding="utf-8")
        with self.assertRaisesRegex(CheckError,"model manifest differ"):
            run("evaluation", self.csv, self.meta, self.out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
