"""Publish only aggregate data to the browser and review workbook."""

import json, pandas as pd


def publish(out, s, m, issues, public=False):
    # Reaggregate counts in the browser instead of averaging subgroup rates.
    sc = [
        "calls",
        "successful",
        "contacted",
        "lead",
        "awareness",
        "consideration",
        "conversion",
        "demo",
        "gap_sum",
        "gap_n",
        "repeat_count",
        "early",
        "kept_success",
    ]
    s = s.copy()
    s["n"] = 1
    for k in ["response_days", "conversion_days", "watch_pct"]:
        s[k + "_n"] = s[k].notna().astype(int)
        sc.extend([k, k + "_n"])
    s["call_band"] = pd.cut(
        s.calls,
        [-1, 0, 3, 6, 9, 10000],
        labels=["No calls", "1–3 calls", "4–6 calls", "7–9 calls", "10+ calls"],
    ).astype(str)

    def group(df, keys, cols):
        return df.groupby(keys, dropna=False)[cols].sum().reset_index()

    m = m.copy()
    m["n"] = 1
    mc = ["n", "converted"]
    for k in ["score", "seconds", "visits", "pages"]:
        m[k + "_n"] = m[k].notna().astype(int)
        mc.extend([k, k + "_n"])
    from src.statistics_report import analyze

    data = analyze(s, m, out)
    from src.scoring import CFG

    data["rules"] = CFG
    for k in [
        "lead_gen_source",
        "age_band",
        "current_city",
        "reason",
        "engagement",
        "language",
        "jnr_sm_id",
        "cycle",
        "call_band",
        "drop_stage",
        "outcome",
    ]:
        f = group(
            s[s[k].notna()],
            ["lead_gen_source"] + ([k] if k != "lead_gen_source" else []),
            ["n"] + sc,
        )
        data[k] = f.to_dict("records")
    for dim in ["tier", "occupation", "specialization"]:
        data[dim] = group(m, ["source", dim], mc).to_dict("records")
    data["marketing"] = data.pop("tier")
    data["checks"] = issues.to_dict("records")
    html = (out.parent / "templates/dashboard.html.in").read_text(encoding="utf8")
    (out / "EduGrowth.html").write_text(
        html.replace(
            "EDUGROWTH_SNAPSHOT",
            json.dumps(data, ensure_ascii=False, allow_nan=False).replace(
                "<", r"\u003c"
            ),
        ),
        encoding="utf8",
    )
    sheets = {}
    for label, df, key, conv in [
        ("Journey", s, "lead_gen_source", "conversion"),
        ("X Education", m, "source", "converted"),
        ("Demo", s[s.demo == 1], "engagement", "conversion"),
        ("Sales team", s, "jnr_sm_id", "conversion"),
        ("Scoring", m, "tier", "converted"),
        ("Courses", m, "specialization", "converted"),
    ]:
        tab = df.groupby(key)[conv].agg(["size", "sum", "mean"]).reset_index()
        tab.columns = ["Segment", "Leads", "Conversions", "Rate"]
        sheets[label] = tab
    sheets["Quality"] = issues
    with pd.ExcelWriter(
        out / ("Summary.xlsx" if public else "EduGrowth.xlsx"),
        engine="xlsxwriter",
        engine_kwargs={
            "options": {"strings_to_formulas": False, "strings_to_urls": False}
        },
    ) as writer:
        book = writer.book
        from src.workbook import add_analysis

        add_analysis(book, s, public)
        hdr = book.add_format(
            dict(
                bg_color="#132C39",
                font_color="white",
                bold=True,
                font_size=15,
                valign="vcenter",
            )
        )
        pct = book.add_format(dict(num_format="0.00%"))
        for label, df in sheets.items():
            df.to_excel(writer, sheet_name=label, startrow=3, header=False, index=False)
            ws = writer.sheets[label]
            ws.hide_gridlines(2)
            ws.set_row(0, 34)
            ws.freeze_panes(3, 1)
            ws.merge_range(
                0, 0, 0, len(df.columns) - 1, "EduGrowth    /    " + label, hdr
            )
            ws.set_column(0, 0, 39)
            ws.set_column(1, 3, 18)
            ws.add_table(
                2,
                0,
                len(df) + 2,
                len(df.columns) - 1,
                {
                    "style": "Table Style Medium 4",
                    "columns": [{"header": k} for k in df],
                },
            )
            if label == "Quality":
                ws.set_column(1, 1, 38)
                ws.set_column(4, 4, 45)
                continue
            for j, v in enumerate(df.Rate, 4):
                ws.write_formula(f"D{j}", f"=IFERROR(C{j}/B{j},0)", pct, v)
            end = len(df) + 3
            ws.conditional_format(
                "D4:D" + str(end), dict(type="data_bar", bar_color="#6AC9B8")
            )
            ws.write(end, 0, "Total • all rows")
            for col in ["B", "C"]:
                ws.write_formula(
                    f"{col}{end+1}",
                    f"=SUM({col}4:{col}{end})",
                    None,
                    int(df.iloc[:, 1 if col == "B" else 2].sum()),
                )
            ws.write_formula(
                f"D{end+1}",
                f"=IFERROR(C{end+1}/B{end+1},0)",
                pct,
                df.Conversions.sum() / df.Leads.sum(),
            )
            if label in ("Journey", "Scoring"):
                chart = book.add_chart({"type": "bar"})
                chart.add_series(
                    {
                        "categories": [label, 3, 0, end - 1, 0],
                        "values": [label, 3, 3, end - 1, 3],
                        "fill": {"color": "#168676"},
                    }
                )
                chart.set_title({"name": "Observed conversion rate"})
                chart.set_legend({"none": True})
                chart.set_x_axis({"num_format": "0%"})
                ws.insert_chart("F3", chart)
