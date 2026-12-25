"""Excel output for the existing XlsxWriter reporting pipeline."""


def add_analysis(book, s, public=False):
    title = book.add_format(
        dict(
            bg_color="#153642",
            font_color="white",
            bold=True,
            font_size=15,
            valign="vcenter",
        )
    )
    sub = book.add_format(dict(bg_color="#D8F0E7", font_color="#105D51", bold=True))
    pct = book.add_format(dict(num_format="0.00%"))
    inp = book.add_format(dict(bg_color="#D3E7FF", font_color="#15429B", bold=True))

    def sheet(name, desc, widths):
        ws = book.add_worksheet(name)
        ws.hide_gridlines(2)
        ws.set_row(0, 35)
        ws.freeze_panes(3, 1)
        for col, width in enumerate(widths):
            ws.set_column(col, col, width)
        ws.merge_range(0, 0, 0, len(widths) - 1, desc, title)
        return ws

    ws = sheet(
        "Dashboard",
        "EduGrowth   /   Admissions by sales cycle",
        [24, 19, 17, 18, 17, 18],
    )
    ws.activate()
    ws.write("A3", "Assignment cycle", sub)
    ws.write("B3", "All", inp)
    cycles = sorted(s.cycle.unique())
    ws.data_validation(
        "B3", {"validate": "list", "source": ["All"] + [str(i) for i in cycles]}
    )
    ws.merge_range("C3:F3", "Select a cycle in B3 to update the channel table.", sub)
    ws.write_row(
        "A5", ["Channel", "Assigned", "Won", "Rate", "Day 10 wins", "Day 10 rate"], sub
    )
    n = len(s) + 3
    if public:
        summary = (
            s.groupby(["lead_gen_source", "cycle"])
            .agg(
                assigned=("lead_id", "size"),
                admissions=("conversion", "sum"),
                early=("early", "sum"),
            )
            .reset_index()
        )
        rows = sheet(
            "Cycles", "Channel totals by assignment cycle", [27, 15, 17, 17, 17]
        )
        rows.write_row("A3", ["Channel", "Cycle", "Assigned", "Won", "Day 10"], sub)
        for pos, record in enumerate(summary.itertuples(index=False, name=None), 3):
            rows.write_row(pos, 0, record)
        n = len(summary) + 3
        rows.autofilter(2, 0, n - 1, 4)
    for j, (key, v) in enumerate(s.groupby("lead_gen_source"), 6):
        ws.write("A" + str(j), key)
        for col, field, val in [
            ("B", None, len(v)),
            ("C", "D", v.conversion.sum()),
            ("E", "E", v.early.sum()),
        ]:
            fx = "COUNTIFS(" if not field else f"SUMIFS(Leads!${field}$4:${field}${n},"
            fx += f"Leads!$B$4:$B${n},A{j}"
            cycle_range = f"Leads!$C$4:$C${n}"
            if public:
                metric = field or "C"
                fx = f"SUMIFS(Cycles!${metric}$4:${metric}${n},Cycles!$A$4:$A${n},A{j}"
                cycle_range = f"Cycles!$B$4:$B${n}"
            ws.write_formula(
                f"{col}{j}",
                f'=IF($B$3="All",{fx}),{fx},{cycle_range},VALUE($B$3)))',
                None,
                int(val),
            )
        for col, col2, vv in [("D", "C", v.conversion), ("F", "E", v.early)]:
            ws.write_formula(f"{col}{j}", f"=IFERROR({col2}{j}/B{j},0)", pct, vv.mean())
    end = 5 + s.lead_gen_source.nunique()
    ws.write(f"A{end+1}", "Total", sub)
    for k, value in [("B", len(s)), ("C", s.conversion.sum()), ("E", s.early.sum())]:
        ws.write_formula(f"{k}{end+1}", f"=SUM({k}6:{k}{end})", sub, int(value))
    for k, c, v in [("D", "C", s.conversion), ("F", "E", s.early)]:
        ws.write_formula(
            f"{k}{end+1}", f"=IFERROR({c}{end+1}/B{end+1},0)", pct, v.mean()
        )
    chart = book.add_chart({"type": "column"})
    for k, color in [(3, "#12826C"), (5, "#786ABD")]:
        chart.add_series(
            {
                "name": ["Dashboard", 4, k],
                "categories": ["Dashboard", 5, 0, end - 1, 0],
                "values": ["Dashboard", 5, k, end - 1, k],
                "fill": {"color": color},
            }
        )
    chart.set_y_axis({"num_format": "0%", "min": 0})
    chart.set_legend({"position": "bottom"})
    chart.set_size({"width": 735, "height": 274})
    ws.insert_chart("A14", chart)
    ws.merge_range(
        "A30:F30",
        "Day 10 includes conversions up to ten elapsed days after assignment.",
        sub,
    )
    if public:
        ws.merge_range(
            "A32:F32",
            "The other sheets show all cycles. The dashboard reads the aggregate Cycles sheet.",
        )
        return
    ws.merge_range(
        "A32:F32",
        "The remaining tabs show the full snapshot. Use Excel 2021 or later for XLOOKUP.",
    )
    lead = sheet(
        "Leads", "Sales Journey   /   Lead register", [18, 24, 12, 12, 14, 22, 29]
    )
    fields = ["Key", "Channel", "Cycle", "Won", "Day 10", "Manager", "Reason"]
    managers = sheet("Assignments", "Sales Journey   /   Assignments", [18, 23, 23, 20])
    for i, row in enumerate(s.itertuples(), 4):
        managers.write_row(
            i - 1,
            0,
            [
                i - 3,
                row.jnr_sm_id,
                row.snr_sm_id,
                row.assigned_date.strftime("%Y-%m-%d"),
            ],
        )
        lead.write_row(
            i - 1, 0, [i - 3, row.lead_gen_source, row.cycle, row.conversion, row.early]
        )
        lead.write_formula(
            "F" + str(i),
            f'=IFERROR(_xlfn.XLOOKUP(A{i},Assignments!$A$4:$A${n},Assignments!$B$4:$B${n}),"Review")',
            None,
            row.jnr_sm_id,
        )
        lead.write(
            "G" + str(i), row.reason if isinstance(row.reason, str) else row.outcome
        )
    lead.add_table(
        2,
        0,
        n - 1,
        6,
        {"name": "SalesRegister", "columns": [{"header": k} for k in fields]},
    )
    managers.add_table(
        2,
        0,
        n - 1,
        3,
        {"columns": [{"header": k} for k in ["Key", "Junior", "Senior", "Assigned"]]},
    )
    ch = sheet(
        "Reconcile",
        "Cross-check   /   Excel against the pipeline",
        [29, 17, 18, 18, 16],
    )
    ch.write_row("A3", ["Metric", "Excel", "Pipeline", "Difference", "Status"], sub)
    for j, (label, expr, val) in enumerate(
        [
            ("Assigned", f"COUNT(Leads!A4:A{n})", len(s)),
            ("Converted", f"SUM(Leads!D4:D{n})", s.conversion.sum()),
            ("Won by day 10", f"SUM(Leads!E4:E{n})", s.early.sum()),
            ("Manager lookup failures", f'COUNTIF(Leads!F4:F{n},"Review")', 0),
        ],
        4,
    ):
        ch.write(f"A{j}", label)
        ch.write_formula(f"B{j}", "=" + expr, None, int(val))
        ch.write(f"C{j}", int(val))
        ch.write_formula(f"D{j}", f"=B{j}-C{j}", None, 0)
        ch.write_formula(f"E{j}", f'=IF(D{j}=0,"OK","Review")', None, "OK")
    ch.conditional_format(
        "E4:E7",
        {
            "type": "text",
            "criteria": "containing",
            "value": "Review",
            "format": book.add_format({"bg_color": "#FAD6CD"}),
        },
    )
