import pandas as pd
import numpy as np
from .scoring import score
from .validate import check


def journey(l, a, c, d, r, stages):
    d["watch_valid"] = d.watched_percentage.between(0, 100).astype(int)
    d["watch_pct"] = d.watched_percentage.where(d.watch_valid == 1)
    d["engagement"] = (
        pd.cut(
            d.watch_pct,
            [-1, 25, 50, 75, 100],
            labels=["0–25%", "26–50%", "51–75%", "76–100%"],
        )
        .astype("string")
        .fillna("Review")
    )
    reasons = {
        "reasons_for_not_interested_in_demo": "lead",
        "reasons_for_not_interested_to_consider": "awareness",
        "reasons_for_not_interested_to_convert": "consideration",
    }
    check(set(r.columns) == {"lead_id", *reasons}, "Unexpected rejection schema")
    check(
        r[list(reasons)].notna().sum(axis=1).eq(1).all(),
        "Expected one reason per rejected lead",
    )
    r = r.melt("lead_id", var_name="drop_stage", value_name="reason").dropna()
    r.drop_stage = r.drop_stage.map(reasons)
    r.reason = r.reason.replace({"Can't afford": "Cannot afford"})
    c["repeat_flag"] = c.duplicated().astype(int)
    c.insert(0, "interaction_id", np.arange(1, len(c) + 1))
    c = c.sort_values(["lead_id", "call_done_date", "interaction_id"])
    c["gap_days"] = c.groupby("lead_id").call_done_date.diff().dt.days
    c["success"] = c.call_status.eq("successful").astype(int)
    sales = (
        l.merge(a, on="lead_id")
        .merge(d, on="lead_id", how="left")
        .merge(r, on="lead_id", how="left")
    )
    g = c.groupby("lead_id")
    sales["calls"] = sales.lead_id.map(g.size()).fillna(0).astype(int)
    sales["successful"] = sales.lead_id.map(g.success.sum()).fillna(0).astype(int)
    sales["repeat_count"] = sales.lead_id.map(g.repeat_flag.sum()).fillna(0).astype(int)
    sales["gap_sum"] = sales.lead_id.map(g.gap_days.sum()).fillna(0).astype(int)
    sales["response_days"] = (
        sales.lead_id.map(g.call_done_date.min()) - sales.assigned_date
    ).dt.days
    for i, s in enumerate(stages):
        sales[s] = sales.lead_id.isin(c.loc[c.lead_stage == s, "lead_id"]).astype(int)
        if i:
            check((sales[s] <= sales[stages[i - 1]]).all(), "Skipped funnel stage")
    first = c.pivot_table(
        index="lead_id", columns="lead_stage", values="call_done_date", aggfunc="min"
    ).reindex(columns=stages)
    check(
        not first.diff(axis=1).lt(pd.Timedelta(0)).any().any(), "Stage order reversed"
    )
    last = sales[stages].sum(axis=1).map(dict(enumerate(stages, 1)))
    check(
        (sales.drop_stage.isna() | sales.drop_stage.eq(last)).all(),
        "Rejection stage mismatch",
    )
    won = c[(c.lead_stage == "conversion") & (c.call_reason == "successful_conversion")]
    sales["conversion_days"] = (
        sales.lead_id.map(won.groupby("lead_id").call_done_date.min())
        - sales.assigned_date
    ).dt.days
    check(
        sales.conversion.eq(sales.conversion_days.notna()).all(), "Conversion mismatch"
    )
    sales["early"] = sales.conversion_days.le(10).astype(int)
    sales["kept_success"] = (
        sales.lead_id.map(c[c.repeat_flag == 0].groupby("lead_id").success.sum())
        .fillna(0)
        .astype(int)
    )
    a["first_days"] = a.lead_id.map(sales.set_index("lead_id").response_days)
    a["won_days"] = a.lead_id.map(sales.set_index("lead_id").conversion_days)
    sales["demo"] = sales.demo_watched_date.notna().astype(int)
    sales["contacted"] = sales.successful.gt(0).astype(int)
    sales["gap_n"] = (sales.calls - 1).clip(lower=0)
    sales["age_band"] = pd.cut(
        sales.age, [0, 18, 21, 24, 100], labels=["≤18", "19–21", "22–24", "25+"]
    ).astype(str)
    sales["outcome"] = np.select(
        [sales.conversion.eq(1), sales.reason.notna(), sales.calls.eq(0)],
        ["Converted", "Rejected", "No interaction"],
        "Open",
    )
    check(
        not ((sales.conversion == 1) & sales.reason.notna()).any(),
        "Conflicting lead outcomes",
    )
    return sales, c, d, r


def education(x):
    m = x[
        [
            "Lead Source",
            "What is your current occupation",
            "Specialization",
            "TotalVisits",
            "Total Time Spent on Website",
            "Page Views Per Visit",
            "Converted",
            "Do Not Call",
            "Do Not Email",
        ]
    ].copy()
    m.columns = [
        "source",
        "occupation",
        "specialization",
        "visits",
        "seconds",
        "pages",
        "converted",
        "no_call",
        "no_email",
    ]
    m.insert(0, "prospect_key", np.arange(1, len(m) + 1))
    m.source = m.source.replace({"google": "Google", "bing": "Bing"})
    for k in ["source", "occupation", "specialization"]:
        m[k] = m[k].fillna("Unknown")
    # The scoring function is independent of conversion labels and CRM notes.
    score(m)
    return m
