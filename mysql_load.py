"""Optional MySQL 8 loader. Use an empty database dedicated to EduGrowth."""

import os
from getpass import getpass
import mysql.connector
from build import load, fetch, ROOT
import pandas as pd


def main():
    fetch()
    tables, sales, _ = load()
    db = mysql.connector.connect(
        unix_socket=os.getenv("EG_SOCKET"),
        host=os.getenv("EG_HOST", "localhost"),
        user=os.environ["EG_USER"],
        port=int(os.getenv("EG_PORT", "3306")),
        password=(
            os.environ["EG_PASSWORD"]
            if "EG_PASSWORD" in os.environ
            else getpass("MySQL password: ")
        ),
        database=os.getenv("EG_DB", "edugrowth"),
    )
    cur = db.cursor()
    try:
        for key, df in tables.items():
            pk = {"education": "prospect_key", "interactions": "interaction_id"}.get(
                key, "lead_id"
            )

            def sqltype(col):
                return {"M": "DATE", "i": "INT", "f": "DOUBLE"}.get(
                    df[col].dtype.kind, "VARCHAR(190)"
                )

            cols = [f"`{k}` {sqltype(k)}" for k in df]
            if key == "interactions":
                cols.append(
                    "INDEX calls_timeline (lead_id,call_done_date,interaction_id)"
                )
            if key == "education":
                cols.append("INDEX by_source (source,tier)")
            cols.append(f"PRIMARY KEY (`{pk}`)")
            if key not in ("education", "leads"):
                cols.append("FOREIGN KEY (lead_id) REFERENCES leads(lead_id)")
            cur.execute(
                f"CREATE TABLE IF NOT EXISTS `{key}` ("
                + ", ".join(cols)
                + ") ENGINE=InnoDB"
            )
        db.commit()
        for key in reversed(tables):
            cur.execute(f"DELETE FROM `{key}`")
        for key, df in tables.items():
            cols = ",".join(f"`{k}`" for k in df)
            q = (
                f"INSERT INTO `{key}` ({cols}) VALUES ("
                + ",".join(["%s"] * len(df.columns))
                + ")"
            )

            def val(x):
                if pd.isna(x):
                    return None
                if isinstance(x, pd.Timestamp):
                    return x.date()
                return x.item() if hasattr(x, "item") else x

            cur.executemany(
                q,
                [tuple(map(val, row)) for row in df.itertuples(index=False, name=None)],
            )
        db.commit()
        for statement in (ROOT / "sql/views.sql").read_text(encoding="utf8").split(";"):
            if statement.strip() and "INDEX" not in statement:
                cur.execute(statement)
        for query in (ROOT / "sql/analysis.sql").read_text(encoding="utf8").split(";"):
            if query.strip():
                cur.execute(query)
                cur.fetchall()
        from src.reconcile import reconcile, export_views

        def read(query):
            cur.execute(query)
            return pd.DataFrame.from_records(
                cur.fetchall(), columns=cur.column_names, coerce_float=True
            )

        reconcile(read, sales, tables["education"])
        export_views(read, ROOT / "output/mysql")
        print("Loaded six tables. Run sql/analysis.sql in MySQL Workbench.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
