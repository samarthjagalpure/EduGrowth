import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from .scoring import benchmark


def analyze(s, m, out):
    from .scoring import sensitivity

    stability = sensitivity(m)
    stability.to_csv(out / "sensitivity.csv", index=False)
    cycles = s.groupby("cycle").agg(
        enquiries=("lead_id", "size"),
        demos=("demo", "sum"),
        calls=("calls", "sum"),
        reps=("jnr_sm_id", "nunique"),
        day10=("early", "mean"),
        final=("conversion", "mean"),
    )
    # Standardize to the overall mix of each variable separately.
    for field in ["lead_gen_source", "jnr_sm_id"]:
        rates = s.pivot_table(
            index="cycle", columns=field, values="early", aggfunc="mean"
        )
        weights = s[field].value_counts(normalize=True)
        cycles["adjusted_" + field] = rates.mul(weights, axis=1).sum(
            axis=1, skipna=False
        )
    cycles.to_csv(out / "cycle_review.csv")
    tests = benchmark(m)
    tests.to_csv(out / "ranking.csv", index=False)
    tab = pd.crosstab(s.lead_gen_source, s.conversion)
    chi, p, df, expected = chi2_contingency(tab)
    metrics = s[["response_days", "conversion_days", "watch_pct"]].describe().T
    metrics["IQR"] = metrics["75%"] - metrics["25%"]
    metrics.to_csv(out / "distribution.csv")
    active = m.loc[m.score.notna(), ["visits", "seconds", "pages", "converted"]]
    active.corr(method="spearman").to_csv(out / "correlations.csv")
    return dict(
        stability=stability.to_dict("records"),
        ranks=tests.to_dict("records"),
        stats=dict(chi=chi, p=p, df=int(df), minimum=float(expected.min())),
        distribution=metrics.reset_index().to_dict("records"),
    )
