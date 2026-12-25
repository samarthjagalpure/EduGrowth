"""Use event-level SQL to create the KPI columns consumed by all reports."""

from pathlib import Path
import pandas as pd


def reconcile(read, sales, education):
    funnel = read("SELECT * FROM funnel_by_lead").rename(columns={"attempted": "lead"})
    actual = funnel.set_index("lead_id").sort_index()
    expected = sales.set_index("lead_id").sort_index()
    pd.testing.assert_index_equal(actual.index, expected.index)
    for source, target in [
        ("first_call", "response_days"),
        ("won_on", "conversion_days"),
    ]:
        actual[target] = (
            pd.to_datetime(actual.pop(source)) - expected.assigned_date
        ).dt.days
    actual["early"] = actual.conversion_days.le(10).astype(int)
    pd.testing.assert_frame_equal(
        actual, expected[actual.columns], check_dtype=False, check_exact=True
    )
    result = sales.set_index("lead_id").copy()
    for key in actual:
        result[key] = actual[key].astype(expected[key].dtype)
    result = result.reset_index()
    segments = (
        read("SELECT * FROM engagement_summary")
        .set_index(["source", "tier"])
        .sort_index()
    )
    check = education.groupby(["source", "tier"]).agg(
        prospects=("converted", "size"),
        conversions=("converted", "sum"),
        scored=("score", "count"),
        mean_score=("score", "mean"),
    )
    pd.testing.assert_frame_equal(
        segments, check, check_index_type=False, check_dtype=False, atol=1e-8, rtol=0
    )
    return result


def export_views(read, folder):
    Path(folder).mkdir(parents=True, exist_ok=True)
    for view in [
        "channel_performance",
        "manager_performance",
        "rejection_summary",
        "engagement_summary",
    ]:
        frame = read("SELECT * FROM " + view)
        frame.sort_values(list(frame)).to_csv(
            Path(folder) / (view + ".csv"), index=False
        )
