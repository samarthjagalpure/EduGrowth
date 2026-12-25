import pandas as pd


def check(test, msg):
    if not test:
        raise ValueError(msg)


def validate(l, a, c, d, r, x):
    for frame in [l, a, c, d, r]:
        check(
            frame.lead_id.notna().all() and not frame.lead_id.eq("Unknown").any(),
            "Missing lead ID",
        )
        check(frame.lead_id.isin(l.lead_id).all(), "Orphan lead reference")
        if frame is not c:
            check(frame.lead_id.is_unique, "Duplicate key outside call history")
    check(set(a.lead_id) == set(l.lead_id), "Assignment mismatch")
    check(
        x["Prospect ID"].is_unique and x["Prospect ID"].notna().all(),
        "Invalid prospect key",
    )
    check(x.Converted.isin([0, 1]).all(), "Invalid conversion label")
    check(
        c.call_status.isin(["successful", "unsuccessful"]).all(),
        "Unrecognized call status",
    )
    stages = ["lead", "awareness", "consideration", "conversion"]
    check(c.lead_stage.isin(stages).all(), "Unrecognized funnel stage")
    for frame, col in [
        (a, "assigned_date"),
        (c, "call_done_date"),
        (d, "demo_watched_date"),
    ]:
        frame[col] = pd.to_datetime(frame[col], format="%m/%d/%Y", errors="raise")
        check(frame[col].notna().all(), f"Missing {col}")
    assign = a.set_index("lead_id")
    check(
        c.jnr_sm_id.eq(c.lead_id.map(assign.jnr_sm_id)).all(),
        "Check manager assignment",
    )
    check(
        c.call_done_date.ge(c.lead_id.map(assign.assigned_date)).all(),
        "Call before assignment",
    )
    check(
        d.demo_watched_date.ge(d.lead_id.map(assign.assigned_date)).all(),
        "Demo before assignment",
    )
    return stages
