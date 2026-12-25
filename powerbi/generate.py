"""Create a portable PBIP with a self-contained import snapshot and PBIR pages."""

from pathlib import Path
import pandas as pd, base64, gzip, json, hashlib
import shutil

p = Path(__file__).resolve().parent


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf8")


def ident(x):
    return hashlib.sha256(x.encode()).hexdigest()[:20]


base = "https://developer.microsoft.com/json-schemas/fabric/item/report/"


def obj(schema, v, **kw):
    return {"$schema": base + schema + "/" + v + "/schema.json", **kw}


write(
    p / "EduGrowth.pbip",
    {
        "version": "1.0",
        "artifacts": [{"report": {"path": "EduGrowth.Report"}}],
        "settings": {"enableAutoRecovery": True},
    },
)
model = p / "EduGrowth.SemanticModel"
write(model / "definition.pbism", {"version": "1.0", "settings": {}})
tables = []


def dataset(name, d):
    keys = list(d)
    kinds = {
        "i": ("int64", "Int64.Type"),
        "f": ("double", "type number"),
        "O": ("string", "type text"),
    }
    cols = []
    pairs = []
    for k in keys:
        dt, m = kinds[d[k].dtype.kind]
        cols.append(dict(name=k, sourceColumn=k, dataType=dt, summarizeBy="none"))
        pairs.append('{"' + k + '", ' + m + "}")
    encoded = base64.b64encode(
        gzip.compress(d.to_json(orient="values").encode(), mtime=0)
    ).decode()
    src = " & ".join(
        '"' + encoded[i : i + 16000] + '"' for i in range(0, len(encoded), 16000)
    )
    query = [
        "let",
        "    Payload = " + src + ",",
        "    Rows = Json.Document(Binary.Decompress(Binary.FromText(Payload, BinaryEncoding.Base64), Compression.GZip)),",
        "    Data = Table.FromRows(Rows, {"
        + ", ".join('"' + k + '"' for k in keys)
        + "}),",
        "    Typed = Table.TransformColumnTypes(Data, {" + ", ".join(pairs) + "})",
        "in",
        "    Typed",
    ]
    tables.append(
        dict(
            name=name,
            columns=cols,
            partitions=[
                dict(name=name, mode="import", source=dict(type="m", expression=query))
            ],
            measures=[],
        )
    )


def input_data(name):
    return pd.read_csv(p.parent / "output" / (name + ".csv"))


journey = input_data("sales")
journey["cycle"] = journey.cycle.map(lambda n: f"Cycle {n}")
journey["engagement"] = journey.engagement.fillna("No demo")
journey["language"] = journey.language.fillna("No demo")
journey["person_key"] = range(1, len(journey) + 1)
links = journey.set_index("lead_id").person_key
dataset(
    "Journey",
    journey.drop(
        columns=[
            "lead_id",
            "calls",
            "successful",
            "repeat_count",
            "gap_sum",
            "gap_n",
            "kept_success",
            "watched_percentage",
            "parent_occupation",
            "gender",
            "age",
            "assigned_date",
            "demo_watched_date",
        ]
    ),
)
education = input_data("education").drop(
    columns=["prospect_key", "no_call", "no_email"]
)
education["band_order"] = education.tier.map(
    {
        v: i
        for i, v in enumerate(
            ["Low", "Cold", "Warm", "Hot", "No web activity", "Unscored"]
        )
    }
)
dataset("Education", education)
for col in tables[1]["columns"]:
    if col["name"] == "tier":
        col["sortByColumn"] = "band_order"
    if col["name"] == "band_order":
        col["isHidden"] = True
dataset("Target", pd.DataFrame({"Percent": list(range(0, 101))}))
dataset("Fee", pd.DataFrame({"Rupees": list(range(0, 100001, 2500))}))
dataset("Budget", pd.DataFrame({"Spend": list(range(0, 1000001, 10000))}))
calls = input_data("interactions")
calls["person_key"] = calls.lead_id.map(links)
calls["date_key"] = calls.call_done_date.str.replace("-", "").astype(int)
dataset("CallLog", calls.drop(columns=["lead_id", "jnr_sm_id", "call_done_date"]))
dates = pd.date_range(calls.call_done_date.min(), calls.call_done_date.max())
dataset(
    "Calendar",
    pd.DataFrame(
        dict(
            date_key=dates.strftime("%Y%m%d").astype(int),
            day=dates.strftime("%Y-%m-%d"),
            week=dates.strftime("%G-W%V"),
            month=dates.strftime("%Y-%m"),
        )
    ),
)
dataset("Managers", journey[["jnr_sm_id", "snr_sm_id"]].drop_duplicates())
dataset("Channels", journey[["lead_gen_source"]].drop_duplicates())
relations = []
for child, parent, col in [
    ("Journey", "Managers", "jnr_sm_id"),
    ("Journey", "Channels", "lead_gen_source"),
    ("CallLog", "Journey", "person_key"),
    ("CallLog", "Calendar", "date_key"),
]:
    relations.append(
        dict(
            name=ident(child + parent),
            fromTable=child,
            fromColumn=col,
            toTable=parent,
            toColumn=col,
            crossFilteringBehavior="oneDirection",
        )
    )
measures = {}


def m(i, k, expr, fmt="#,0"):
    tables[i]["measures"].append(dict(name=k, expression=expr, formatString=fmt))
    measures[k] = tables[i]["name"]


pc = "0.00%"
dec = "0.00"
rs = "₹#,0"
m(0, "Calls per enquiry", "DIVIDE([Calls],[Registered])", dec)
m(1, "Scored prospects", "COUNT(Education[score])")
m(1, "Activity coverage", "DIVIDE([Scored prospects],[Prospects])", pc)
m(0, "Target rate", "SELECTEDVALUE('Target'[Percent],25)/100", pc)
m(0, "Assumed spend", "SELECTEDVALUE('Budget'[Spend],200000)", rs)
m(5, "Calls", "COUNTROWS(CallLog)")
m(5, "Repeats", "SUM(CallLog[repeat_flag])")
m(5, "Distinct call success", "CALCULATE([Call success],CallLog[repeat_flag]=0)", pc)
m(0, "Day 10 wins", "SUM(Journey[early])")
m(0, "Day 10 rate", "DIVIDE([Day 10 wins],[Registered])", pc)
m(0, "Loss to awareness", "[Attempted]-[Aware]")
m(0, "Cycle rank", "RANKX(ALLSELECTED(Journey[cycle]),[Day 10 rate],,DESC,Dense)")
m(0, "Registered", "COUNTROWS(Journey)")
for title, col in [
    ("Admissions", "conversion"),
    ("Attempted", "lead"),
    ("Aware", "awareness"),
    ("Considering", "consideration"),
    ("Viewers", "demo"),
    ("Reached", "contacted"),
]:
    m(0, title, "SUM(Journey[" + col + "])")
for title, a, b in [
    ("Journey rate", "[Admissions]", "[Registered]"),
    ("Call success", "SUM(CallLog[success])", "[Calls]"),
    ("Demo rate", "[Viewers]", "[Registered]"),
    ("First loss", "[Attempted]-[Aware]", "[Attempted]"),
    ("Second loss", "[Aware]-[Considering]", "[Aware]"),
    ("Final loss", "[Considering]-[Admissions]", "[Considering]"),
]:
    m(0, title, f"DIVIDE({a},{b})", pc)
m(0, "Mean gap days", "AVERAGE(CallLog[gap_days])", dec)
m(0, "Days to convert", "AVERAGE(Journey[conversion_days])", dec)
m(0, "First attempt days", "AVERAGE(Journey[response_days])", dec)
m(0, "Watch rate", "AVERAGE(Journey[watch_pct])/100", pc)
m(0, "Rejections", 'CALCULATE([Registered],Journey[outcome]="Rejected")')
m(1, "Prospects", "COUNTROWS(Education)")
m(1, "Converted prospects", "SUM(Education[converted])")
m(1, "Education rate", "DIVIDE([Converted prospects],[Prospects])", pc)
for title, col in [
    ("Avg visits", "visits"),
    ("Avg seconds", "seconds"),
    ("Avg pages", "pages"),
    ("Mean score", "score"),
]:
    m(1, title, "AVERAGE(Education[" + col + "])", dec)
m(
    0,
    "Scenario admissions",
    "ROUND([Registered]*[Target rate],0)",
)
m(0, "Average fee", "SELECTEDVALUE('Fee'[Rupees],25000)", rs)
m(0, "Baseline gross", "[Admissions]*[Average fee]", rs)
m(0, "Scenario gross", "[Scenario admissions]*[Average fee]", rs)
m(0, "Gross change", "[Scenario gross]-[Baseline gross]", rs)
m(
    0,
    "Scenario CAC",
    "DIVIDE([Assumed spend],[Scenario admissions])",
    rs,
)
write(
    model / "model.bim",
    dict(
        compatibilityLevel=1567,
        model=dict(
            culture="en-US",
            defaultPowerBIDataSourceVersion="powerBI_V3",
            sourceQueryCulture="en-US",
            tables=tables,
            relationships=relations,
        ),
    ),
)
r = p / "EduGrowth.Report"
write(
    r / "definition.pbir",
    obj(
        "definitionProperties",
        "2.0.0",
        version="4.0",
        datasetReference=dict(byPath=dict(path="../EduGrowth.SemanticModel")),
    ),
)
r = r / "definition"
# Remove only obsolete generated layouts. Work on a copy for Desktop edits.
if (r / "pages").exists():
    shutil.rmtree(r / "pages")
write(r / "version.json", obj("definition/versionMetadata", "1.0.0", version="2.0.0"))
write(r / "report.json", obj("definition/report", "2.0.0", themeCollection={}))


def projection(k):
    if k in measures:
        entity, kind = measures[k], "Measure"
    else:
        entity, k = k.split(".")
        kind = "Column"
    return dict(
        field={kind: dict(Expression=dict(SourceRef=dict(Entity=entity)), Property=k)},
        queryRef=entity + "." + k,
        nativeQueryRef=k,
    )


def literal(value):
    return {"expr": {"Literal": {"Value": value}}}


def vis(vtype, x, y, w, h, label, sort=None, **roles):
    code = ident(current + str(x) + "-" + str(y))
    qs = {
        role: dict(projections=[projection(k) for k in fields])
        for role, fields in roles.items()
    }
    info = dict(visualType=vtype, query=dict(queryState=qs))
    if sort:
        key, direction = sort
        info["query"]["sortDefinition"] = {
            "sort": [{"field": projection(key)["field"], "direction": direction}]
        }
    if label:
        info["visualContainerObjects"] = {
            "title": [
                {
                    "properties": {
                        "show": literal("true"),
                        "text": literal("'" + label.replace("'", "''") + "'"),
                        "fontColor": {"solid": {"color": literal("'#153746'")}},
                        "fontSize": literal("12D"),
                        "bold": literal("true"),
                    }
                }
            ]
        }
    if vtype == "slicer":
        info["objects"] = {
            "data": [{"properties": {"mode": literal("'Dropdown'")}}],
            "header": [{"properties": {"show": literal("false")}}],
            "selection": [
                {"properties": {"singleSelect": literal("true" if i == 5 else "false")}}
            ],
        }
    if vtype in ("clusteredColumnChart", "clusteredBarChart", "lineChart"):
        info["objects"] = {
            "labels": [{"properties": {"show": literal("true")}}],
            "dataPoint": [
                {
                    "properties": {
                        "defaultColor": {
                            "solid": {
                                "color": literal(
                                    "'#6553A5'" if i in [1, 2] else "'#117D72'"
                                )
                            }
                        }
                    }
                }
            ],
        }
    if vtype == "card":
        info["objects"] = {
            "labels": [
                {
                    "properties": {
                        "labelDisplayUnits": literal("1D"),
                        "fontSize": literal("26D"),
                    }
                }
            ]
        }
    write(
        folder / "visuals" / code / "visual.json",
        obj(
            "definition/visualContainer",
            "2.1.0",
            name=code,
            position=dict(
                x=x, y=y, width=w, height=h, z=y * 1280 + x, tabOrder=y * 1280 + x
            ),
            visual=info,
        ),
    )


pages = [
    (
        "01   Admissions overview",
        ["Registered", "Reached", "Admissions", "Journey rate"],
        [
            ("Channels.lead_gen_source", "Admissions"),
            ("Channels.lead_gen_source", "Journey rate"),
        ],
        [
            "Journey.current_city",
            "Registered",
            "Reached",
            "Viewers",
            "Admissions",
            "Journey rate",
        ],
    ),
    (
        "02   Marketing",
        ["Prospects", "Converted prospects", "Education rate", "Avg visits"],
        [("Education.source", "Prospects"), ("Education.occupation", "Education rate")],
        [
            "Education.specialization",
            "Prospects",
            "Converted prospects",
            "Education rate",
            "Avg visits",
            "Avg pages",
        ],
    ),
    (
        "03   Engagement bands",
        ["Mean score", "Avg visits", "Avg seconds", "Avg pages"],
        [("Education.tier", "Prospects"), ("Education.tier", "Education rate")],
        [
            "Education.tier",
            "Mean score",
            "Prospects",
            "Converted prospects",
            "Education rate",
        ],
    ),
    (
        "04   Funnel losses",
        ["Attempted", "Aware", "Considering", "Admissions"],
        [("Journey.drop_stage", "Rejections"), ("Journey.reason", "Rejections")],
        [
            "Channels.lead_gen_source",
            "First loss",
            "Second loss",
            "Final loss",
            "Admissions",
            "Journey rate",
        ],
    ),
    (
        "05   Sales operations",
        ["Calls", "Call success", "Mean gap days", "Watch rate"],
        [("Journey.language", "Viewers"), ("Journey.engagement", "Journey rate")],
        [
            "Managers.jnr_sm_id",
            "Registered",
            "Admissions",
            "Calls",
            "Repeats",
            "First attempt days",
            "Days to convert",
            "Journey rate",
        ],
    ),
    (
        "06   Fee simulation • illustrative assumptions only",
        ["Registered", "Admissions", "Scenario admissions", "Gross change"],
        [],
        [],
    ),
]
pages.extend(
    [
        (
            "07   Assignment cycles",
            ["Registered", "Day 10 wins", "Day 10 rate", "Journey rate"],
            [("Journey.cycle", "Day 10 rate"), ("Journey.cycle", "Demo rate")],
            [
                "Journey.cycle",
                "Registered",
                "Demo rate",
                "Calls per enquiry",
                "Day 10 wins",
                "Day 10 rate",
                "Journey rate",
                "Cycle rank",
            ],
        ),
        (
            "08   Call quality",
            ["Calls", "Repeats", "Call success", "Distinct call success"],
            [("Calendar.week", "Calls"), ("Managers.snr_sm_id", "Call success")],
            [
                "Calendar.day",
                "Calls",
                "Repeats",
                "Call success",
                "Distinct call success",
                "Mean gap days",
            ],
        ),
    ]
)
channel = ("Channels.lead_gen_source", "Channel")
cycle = ("Journey.cycle", "Assignment cycle")
manager = ("Managers.jnr_sm_id", "Sales representative")
source = ("Education.source", "Enquiry source")
occupation = ("Education.occupation", "Occupation")
filters = [
    [channel, cycle, ("Journey.current_city", "City")],
    [source, occupation, ("Education.specialization", "Specialization")],
    [source, occupation, ("Education.tier", "Activity band")],
    [channel, cycle, manager],
    [channel, cycle, manager],
    [
        ("Target.Percent", "Target %  ·  default 25"),
        ("Fee.Rupees", "Fee ₹  ·  default 25,000"),
        ("Budget.Spend", "Spend ₹  ·  default 200,000"),
    ],
    [channel, manager, ("Journey.current_city", "City")],
    [channel, manager, ("Calendar.month", "Call month")],
]
headings = [
    ("Admissions by channel", "Conversion by channel", "City breakdown"),
    (
        "Enquiries by source",
        "Conversion by occupation",
        "Specializations  ·  compare sample sizes before ranking",
    ),
    (
        "Prospects by activity band",
        "Conversion by activity band",
        "Historical outcomes  ·  missing and zero activity stay separate",
    ),
    (
        "Rejections by last stage",
        "Reasons recorded at dropout",
        "Loss rates use the preceding stage as denominator",
    ),
    (
        "Demo participants by language",
        "Conversion by watch band",
        "Sales team  ·  elapsed days from assignment",
    ),
    ("", "", ""),
    (
        "Conversion within ten days",
        "Demo participation by cycle",
        "Batch comparison  ·  cycle and assignment date vary together",
    ),
    (
        "Weekly calls  ·  weeks with records",
        "Call success by senior manager",
        "Daily totals  ·  distinct success excludes exact repeated rows",
    ),
]
order = []
for i, (title, cards, charts, fields) in enumerate(pages):
    current = ident(title)
    order.append(current)
    folder = r / "pages" / current
    write(
        folder / "page.json",
        obj(
            "definition/page",
            "2.0.0",
            name=current,
            displayName=title,
            width=1280,
            height=720,
            displayOption="FitToPage",
        ),
    )
    for j, (field, label) in enumerate(filters[i]):
        vis("slicer", 16 + 420 * j, 8, 406, 78, label, Values=[field])
    for j, key in enumerate(cards):
        vis("card", 16 + j * 315, 92, 303, 101, None, Values=[key])
    for j, (cat, metric) in enumerate(charts):
        typ = "clusteredBarChart"
        sort = (metric, "Descending")
        if i in (2, 6) or (i == 7 and j == 0):
            typ = "lineChart" if i == 7 else "clusteredColumnChart"
            sort = (cat, "Ascending")
        vis(
            typ,
            16 + j * 630,
            201,
            618,
            274,
            headings[i][j],
            sort,
            Category=[cat],
            Y=[metric],
        )
    if i == 5:
        for j, key in enumerate(
            [
                "Target rate",
                "Average fee",
                "Assumed spend",
                "Scenario CAC",
                "Baseline gross",
                "Scenario gross",
            ]
        ):
            vis(
                "card",
                16 + (j % 3) * 420,
                216 + 240 * (j // 3),
                406,
                215,
                None,
                Values=[key],
            )
    else:
        vis("tableEx", 16, 484, 1248, 224, headings[i][2], Values=fields)
write(
    r / "pages/pages.json",
    obj("definition/pagesMetadata", "1.0.0", pageOrder=order, activePageName=order[0]),
)

# Reference sheet for readers working directly in Desktop.
(p / "Measures.dax").write_text(
    "\n\n".join(
        "// " + table["name"] + "\n" + measure["name"] + " = " + measure["expression"]
        for table in tables
        for measure in table["measures"]
    ),
    encoding="utf8",
)
