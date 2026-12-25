import unittest, os, sqlite3, json, gzip, base64, shutil, tempfile
from unittest.mock import patch
import pandas as pd
import build
from openpyxl import load_workbook


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t, cls.s, cls.q = build.load()

    def test_cohorts(self):
        x = self.t["education"]
        self.assertEqual((len(x), x.converted.sum()), (9240, 3561))
        self.assertEqual(
            self.s[["lead", "awareness", "consideration", "conversion"]].sum().tolist(),
            [358, 194, 115, 64],
        )
        self.assertEqual(len(self.s), 360)
        self.assertEqual(
            self.s.outcome.value_counts().to_dict(),
            {"Rejected": 294, "Converted": 64, "No interaction": 2},
        )

    def test_contact(self):
        self.assertEqual(self.s.calls.sum(), 2192)
        self.assertEqual(self.s.repeat_count.sum(), 438)
        self.assertEqual(self.s.successful.sum(), 1866)
        self.assertEqual(self.s.contacted.sum(), 329)

    def test_watch(self):
        self.assertEqual(self.s.watch_pct.count(), 192)
        self.assertTrue(self.s.watch_pct.dropna().between(0, 100).all())

    def test_score(self):
        x = self.t["education"].copy()
        ref = x.score.copy()
        self.assertEqual(ref.isna().sum(), 2326)
        self.assertEqual((x.tier == "Unscored").sum(), 137)
        self.assertEqual((x.tier == "No web activity").sum(), 2189)
        self.assertEqual(x[x.tier == "Low"].converted.sum(), 19)
        self.assertTrue(ref.dropna().between(0, 100).all())
        x.converted = 1 - x.converted
        build.score(x)
        pd.testing.assert_series_equal(ref, x.score)

    def test_cycles(self):
        self.assertEqual(self.s.groupby("cycle").early.sum().tolist(), [19, 3, 35, 5])
        self.assertEqual(self.s.kept_success.sum(), 1432)

    def test_thresholds(self):
        df = pd.DataFrame(
            dict(visits=[0, 5, 2, None], seconds=[0, 900, 100, 1], pages=[0, 4, 1, 2])
        )
        build.score(df)
        self.assertEqual(list(df.tier), ["No web activity", "Hot", "Low", "Unscored"])
        df.loc[2, "visits"] = -1
        with self.assertRaises(ValueError):
            build.score(df)

    def test_lift(self):
        from src.scoring import benchmark

        rows = benchmark(self.t["education"])
        hold = rows[(rows.source == "All") & (rows["sample"] == "Holdout")]
        self.assertEqual(hold.n.tolist(), [1382] * 3)
        self.assertEqual(hold.captured.tolist(), [189, 182, 200])

    def test_relationships(self):
        model = json.loads(
            (build.ROOT / "powerbi/EduGrowth.SemanticModel/model.bim").read_text(
                encoding="utf8"
            )
        )["model"]
        tables = {t["name"]: {c["name"] for c in t["columns"]} for t in model["tables"]}
        self.assertEqual(len(model["relationships"]), 4)
        for rel in model["relationships"]:
            for end in ("from", "to"):
                self.assertIn(rel[end + "Column"], tables[rel[end + "Table"]])

    def test_orphan(self):
        with tempfile.TemporaryDirectory() as tmp:
            loc = build.Path(tmp) / "raw"
            shutil.copytree(build.RAW, loc)
            f = loc / "leads_interaction_details.csv"
            f.write_bytes(f.read_bytes().replace(b"USR1002", b"ORPHAN", 1))
            with patch.object(build, "RAW", loc), self.assertRaisesRegex(
                ValueError, "Orphan"
            ):
                build.load()

    def test_db(self):
        with sqlite3.connect(build.OUT / "edugrowth.sqlite") as db:
            for q in (
                (build.ROOT / "sql/analysis.sql").read_text(encoding="utf8").split(";")
            ):
                if q.strip():
                    db.execute(q).fetchall()
            self.assertEqual(
                db.execute("SELECT SUM(converted) FROM education").fetchone()[0], 3561
            )

    def test_workbook(self):
        wb = load_workbook(build.OUT / "EduGrowth.xlsx", data_only=True, read_only=True)
        self.assertAlmostEqual(wb["Journey"]["D9"].value, 64 / 360)
        self.assertAlmostEqual(wb["Scoring"]["D10"].value, 3561 / 9240)
        wb.close()

    def test_model_snapshot(self):
        data = json.loads(
            (build.ROOT / "powerbi/EduGrowth.SemanticModel/model.bim").read_text(
                encoding="utf8"
            )
        )
        for t, n in zip(data["model"]["tables"], [360, 9240, 101, 41, 101]):
            part = t["partitions"][0]["source"]["expression"][1]
            encoded = (
                part.split(" = ")[1].replace('"', "").replace(" & ", "").rstrip(",")
            )
            self.assertEqual(
                len(json.loads(gzip.decompress(base64.b64decode(encoded)))), n
            )


class ReportingChecks(unittest.TestCase):
    def test_excel(self):
        wb = load_workbook(build.OUT / "EduGrowth.xlsx", data_only=True, read_only=True)
        self.assertEqual(
            [wb["Dashboard"][k].value for k in ["B11", "C11", "E11"]], [360, 64, 62]
        )
        self.assertEqual(wb["Leads"]["F4"].value, "JNR1001MG")
        self.assertTrue(
            all(wb["Reconcile"][f"E{i}"].value == "OK" for i in range(4, 8))
        )
        wb.close()

    def test_public_report(self):
        html = (build.OUT / "EduGrowth.html").read_text(encoding="utf8")
        self.assertNotIn("USR1001", html)
        self.assertNotIn("EDUGROWTH_SNAPSHOT", html)
        self.assertIn("No web activity", html)

    def test_sql_view(self):
        with sqlite3.connect(build.OUT / "edugrowth.sqlite") as con:
            self.assertEqual(
                con.execute(
                    "select count(*),sum(won),sum(won_days<=10) from lead_results"
                ).fetchone(),
                (360, 64, 62),
            )
