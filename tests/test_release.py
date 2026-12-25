"""Regression tests for refreshes and Power BI report bindings."""

import base64
import gzip
import json
import re
import sqlite3
import unittest
from itertools import combinations
import pandas as pd
import build
from src.reconcile import reconcile
from src.transform import journey

PBI = build.ROOT / "powerbi"


class RefreshTests(unittest.TestCase):
    def setUp(self):
        l, a, c, d, r, x = build.read_tables(build.RAW)
        self.stages = build.validate(l, a, c, d, r, x)
        self.tables = [l, a, c, d, r]

    def test_reordered_columns(self):
        self.tables[4] = self.tables[4].iloc[:, ::-1]
        s, *_ = journey(*self.tables, self.stages)
        self.assertEqual(
            s.drop_stage.value_counts().to_dict(),
            {"lead": 164, "awareness": 79, "consideration": 51},
        )

    def test_wrong_rejection_field(self):
        self.tables[4].rename(
            columns={self.tables[4].columns[1]: "changed"}, inplace=True
        )
        with self.assertRaisesRegex(ValueError, "schema"):
            journey(*self.tables, self.stages)

    def test_conflicting_rejection(self):
        r = self.tables[4]
        r.iloc[:, [1, 3]] = r.iloc[:, [3, 1]].to_numpy()
        with self.assertRaisesRegex(ValueError, "Rejection stage"):
            journey(*self.tables, self.stages)

    def test_reverse_dates(self):
        c = self.tables[2]
        c.loc[c.lead_stage == "awareness", "call_done_date"] = pd.Timestamp(
            "2030-01-01"
        )
        with self.assertRaisesRegex(ValueError, "Stage order"):
            journey(*self.tables, self.stages)

    def test_bad_kpi_fails(self):
        tables, s, _ = build.load()
        s.loc[0, "calls"] += 1
        with sqlite3.connect(build.OUT / "edugrowth.sqlite") as db, self.assertRaises(
            AssertionError
        ):
            reconcile(lambda q: pd.read_sql_query(q, db), s, tables["education"])

    def test_sensitivity(self):
        stats = pd.read_csv(build.OUT / "sensitivity.csv").set_index("strategy")
        self.assertEqual(stats.loc["Time focused", "higher_than_balanced"], 283)
        self.assertAlmostEqual(stats.loc["Balanced", "mean_rate"], 0.7040433, 6)


class PowerBITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = json.loads(
            (PBI / "EduGrowth.SemanticModel/model.bim").read_text(encoding="utf8")
        )["model"]
        cls.tables = {}
        cls.fields = {}
        for t in cls.model["tables"]:
            exp = t["partitions"][0]["source"]["expression"][1]
            payload = "".join(re.findall('"([^"]+)"', exp))
            rows = json.loads(gzip.decompress(base64.b64decode(payload)))
            cols = [c["name"] for c in t["columns"]]
            cls.tables[t["name"]] = pd.DataFrame(rows, columns=cols)
            cls.fields[t["name"]] = {
                "Column": set(cols),
                "Measure": {m["name"] for m in t["measures"]},
            }
            if len(
                {c.lower() for c in cols + list(cls.fields[t["name"]]["Measure"])}
            ) != len(cols) + len(t["measures"]):
                raise AssertionError("Duplicate model field")

    def test_values(self):
        j = self.tables["Journey"]
        self.assertEqual([len(j), j.conversion.sum(), j.early.sum()], [360, 64, 62])
        c = self.tables["CallLog"]
        self.assertEqual(
            [len(c), c.success.sum(), c.repeat_flag.sum()], [2192, 1866, 438]
        )
        e = self.tables["Education"]
        self.assertEqual(
            [len(e), e.converted.sum(), e.score.count()], [9240, 3561, 6914]
        )
        self.assertEqual(j.groupby("cycle").early.sum().tolist(), [19, 3, 35, 5])

    def test_dimension_keys(self):
        for r in self.model["relationships"]:
            keys = self.tables[r["toTable"]][r["toColumn"]]
            self.assertTrue(keys.is_unique and keys.notna().all())
            self.assertTrue(
                self.tables[r["fromTable"]][r["fromColumn"]].isin(keys).all()
            )

    def test_pages(self):
        root = PBI / "EduGrowth.Report/definition/pages"
        names = json.loads((root / "pages.json").read_text(encoding="utf8"))[
            "pageOrder"
        ]
        self.assertEqual(len(set(names)), 8)
        self.assertEqual(set(names), {d.name for d in root.iterdir() if d.is_dir()})
        for idx, name in enumerate(names):
            rectangles = []
            slicers = 0
            for path in (root / name).glob("visuals/*/visual.json"):
                item = json.loads(path.read_text(encoding="utf8"))
                p = item["position"]
                x, y = p["x"], p["y"]
                end = x + p["width"], y + p["height"]
                self.assertTrue(x >= 0 and y >= 0 and end[0] <= 1280 and end[1] <= 720)
                rectangles.append((x, y, *end))
                v = item["visual"]
                slicers += v["visualType"] == "slicer"
                for role in v["query"]["queryState"].values():
                    for proj in role["projections"]:
                        kind, ref = next(iter(proj["field"].items()))
                        entity = ref["Expression"]["SourceRef"]["Entity"]
                        self.assertIn(ref["Property"], self.fields[entity][kind])
                        self.assertEqual(entity == "Education", idx in (1, 2))
            self.assertEqual(slicers, 3)
            for a, b in combinations(rectangles, 2):
                self.assertTrue(
                    a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
                )
