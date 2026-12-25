"""Transparent activity bands and retrospective ranking checks."""

from pathlib import Path
import pandas as pd
import numpy as np
import json

CFG = json.loads(
    (Path(__file__).resolve().parents[1] / "config/scoring.json").read_text(
        encoding="utf8"
    )
)


def points(m, weight):
    cols = ["visits", "seconds", "pages"]
    a = m[cols]
    if a.lt(0).any().any() or sum(weight) != 100 or min(weight) < 0:
        raise ValueError("Check activity or weights")
    return (
        a.div(pd.Series(CFG["caps"])).clip(upper=1).mul(weight).sum(axis=1, min_count=3)
    ).round(1)


def score(m):
    m["score"] = points(m, CFG["weights"]["Balanced"])
    zero = m[["visits", "seconds", "pages"]].eq(0).all(axis=1)
    m["tier"] = (
        pd.cut(
            m.score,
            [0, *CFG["thresholds"], 101],
            right=False,
            labels=["Low", "Cold", "Warm", "Hot"],
        )
        .astype("string")
        .fillna("Unscored")
    )
    m.loc[zero, "tier"] = "No web activity"
    m.loc[zero, "score"] = np.nan


def benchmark(m):
    """Rank active leads only, using seeded random order to break ties."""
    active = m[m.score.notna()].sample(frac=1, random_state=CFG["seed"])
    cut = len(active) // 5
    result = []
    for sample, part in [
        ("Development", active.iloc[cut:]),
        ("Holdout", active.iloc[:cut]),
    ]:
        for name, w in CFG["weights"].items():
            tmp = part.assign(rank_score=points(part, w))
            for source, g in [("All", tmp), *tmp.groupby("source")]:
                if len(g) < 50:
                    continue
                top = g.nlargest(int(np.ceil(0.2 * len(g))), "rank_score")
                wins = int(g.converted.sum())
                result.append(
                    dict(
                        sample=sample,
                        source=source,
                        method=name,
                        n=len(g),
                        wins=wins,
                        selected=len(top),
                        captured=int(top.converted.sum()),
                        rate=top.converted.mean(),
                        capture=top.converted.sum() / wins if wins else None,
                        lift=(
                            top.converted.mean() / g.converted.mean() if wins else None
                        ),
                    )
                )
    return pd.DataFrame(result)


def sensitivity(m, repeats=300):
    """Rank the same prospects under each rule. Shuffled order breaks ties."""
    x = m[m.score.notna()]
    scores = np.stack(
        [points(x, w).to_numpy() for w in CFG["weights"].values()]
        + [x.seconds.to_numpy()]
    )
    size = len(x) // 5
    k = int(np.ceil(size * 0.2))
    results = []
    for seed in range(repeats):
        idx = np.random.RandomState(seed).permutation(len(x))[:size]
        order = np.argsort(-scores[:, idx], axis=1, kind="stable")[:, :k]
        results.append(x.converted.to_numpy()[idx][order].sum(axis=1))
    wins = np.array(results)
    return pd.DataFrame(
        dict(
            strategy=[*CFG["weights"], "Seconds only"],
            splits=repeats,
            selected=k,
            mean_rate=wins.mean(0) / k,
            higher_than_balanced=(wins > wins[:, [0]]).sum(0),
        )
    )
