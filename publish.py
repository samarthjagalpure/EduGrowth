"""Refresh the two aggregate-only web assets after reviewing a build."""

from shutil import copyfile
from build import ROOT, OUT, load, fetch, persist
import pandas as pd
from reporting import publish

if __name__ == "__main__":
    fetch()
    tables, sales, issues = load()
    persist(tables, sales, issues)
    sales = pd.read_csv(OUT / "sales.csv", parse_dates=["assigned_date"])
    publish(OUT, sales, tables["education"], issues, public=True)
    for old, new in [
        ("Summary.xlsx", "EduGrowth.xlsx"),
        ("EduGrowth.html", "index.html"),
    ]:
        copyfile(OUT / old, ROOT / "docs" / new)
