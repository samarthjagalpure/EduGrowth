"""EduGrowth • reproducible two-cohort ETL. Run with Python 3.11 or 3.12."""

from pathlib import Path
import json, sqlite3, os

import logging, datetime
from src.scoring import score
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
RAW = ROOT / "raw"


from src.extract import download, read_tables
from src.validate import validate
from src.transform import journey, education


def fetch():
    download(RAW, ROOT)


def load():
    l, a, c, d, r, x = read_tables(RAW)
    stages = validate(l, a, c, d, r, x)
    sales, c, d, r = journey(l, a, c, d, r, stages)
    m = education(x)
    issues = pd.DataFrame(
        [
            [
                "Journey",
                "Unrecorded interaction",
                int((sales.calls == 0).sum()),
                len(l),
                "Keep in registered denominator",
            ],
            [
                "Journey",
                "Repeated call rows",
                int(c.repeat_flag.sum()),
                len(c),
                "Retain with flag. No timestamps",
            ],
            [
                "Journey",
                "Watch % outside range or absent",
                int((d.watch_valid == 0).sum()),
                len(d),
                "Exclude from average only",
            ],
            [
                "Journey",
                "Unmatched lead references",
                0,
                len(a) + len(c) + len(d) + len(r),
                "Stop refresh on failure",
            ],
            [
                "Education",
                "Incomplete engagement",
                int(m.tier.eq("Unscored").sum()),
                len(m),
                "Leave unscored",
            ],
            [
                "Education",
                "Unknown source",
                int(m.source.eq("Unknown").sum()),
                len(m),
                "Group as Unknown",
            ],
        ],
        columns=["cohort", "check_name", "flagged", "examined", "action"],
    )
    issues.loc[len(issues)] = [
        "Education",
        "Zero recorded web activity",
        int(m.tier.eq("No web activity").sum()),
        len(m),
        "Separate from scored leads",
    ]
    return (
        dict(
            leads=l, assignments=a, interactions=c, demos=d, rejections=r, education=m
        ),
        sales,
        issues,
    )


def persist(tables, sales, issues):
    OUT.mkdir(exist_ok=True)
    db = OUT / "edugrowth.sqlite"
    with sqlite3.connect(OUT / "temp.sqlite") as con:
        for name, frame in tables.items():
            frame.to_sql(name, con, index=False, if_exists="replace")
        con.executescript((ROOT / "sql/views.sql").read_text(encoding="utf8"))
        for query in (ROOT / "sql/analysis.sql").read_text(encoding="utf8").split(";"):
            if query.strip():
                con.execute(query).fetchall()
        from src.reconcile import reconcile, export_views

        def read(query):
            return pd.read_sql_query(query, con)

        sales = reconcile(read, sales, tables["education"])
        export_views(read, OUT / "views")
    con.close()
    os.replace(OUT / "temp.sqlite", db)
    for name, frame in dict(tables, sales=sales, quality=issues).items():
        frame.to_csv(OUT / (name + ".csv"), index=False, date_format="%Y-%m-%d")
    from reporting import publish

    publish(OUT, sales, tables["education"], issues)
    with (OUT / "runs.jsonl").open("a") as log:
        log.write(
            json.dumps(
                dict(
                    utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    rows={k: len(v) for k, v in tables.items()},
                    flags=issues.flagged.tolist(),
                )
            )
            + "\n"
        )
    print(
        "Journey:",
        len(sales),
        sales.conversion.sum(),
        "Education:",
        len(tables["education"]),
        tables["education"].converted.sum(),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    OUT.mkdir(exist_ok=True)
    try:
        fetch()
        logging.info("Validating six input tables")
        persist(*load())
        (OUT / "failed.txt").unlink(missing_ok=True)
    except Exception as error:
        (OUT / "failed.txt").write_text(str(error))
        logging.exception("Build failed")
        raise
