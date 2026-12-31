"""Fit a weakly supervised edit residual with human-calibrated offsets held fixed."""

from collections import defaultdict
from pathlib import Path

import numpy as np

from veb.common import BASE, read, write
from veb.editorial import EDIT
from veb.reward import contributions

ROOT = Path(__file__).parent


def pairs(rows):
    for name, table in rows.items():
        for tag, right in table.items():
            if tag == "control":
                continue
            if "+" in tag:
                a, b = tag.split("+")
                yield name, b, table[a], right
                yield name, a, table[b], right
            else:
                yield name, tag, table["control"], right


def residual(train, prior):
    x, offset = [], []
    for _, _, a, b in pairs(train):
        x.append(np.subtract(a["edit"], b["edit"]))
        offset.append(sum(contributions(a, prior).values()) - sum(contributions(b, prior).values()))
    # Positive-only increments on editorial evidence, L2 penalty in normalized units.
    x = np.stack(x)
    scale = np.maximum(0.10, np.sqrt((x * x).mean(0)))
    z = x / scale
    w = np.zeros(len(EDIT))
    ridge = 0.05
    step = 1 / (np.linalg.norm(z, ord=2) ** 2 / (4 * len(z)) + ridge)
    for _ in range(1000):
        d = np.clip(z @ w + offset, -35, 35)
        gradient = ridge * w - z.T @ (1 / (1 + np.exp(d))) / len(z)
        w = np.maximum(0, w - step * gradient)
    return {"features": EDIT, "coefficients": (w / scale).round(9).tolist(), "factor": 1}


def evaluate(test, model, challenge=False):
    rows = defaultdict(list)
    interventions = defaultdict(list)
    casewise = defaultdict(list)
    distinct = defaultdict(list)
    conflicting = duplicates = 0
    for name, fault, left, right in pairs(test):
        if challenge and fault == "hold":
            continue
        a, b = contributions(left, model), contributions(right, model)
        diffs = {k: a[k] - b[k] for k in a}
        d = sum(diffs.values())
        signal = np.subtract(left["edit"], right["edit"])
        repeated = (
            challenge and left.get("hashes") is not None and left["hashes"] == right["hashes"]
        )
        duplicates += int(repeated)
        conflicting += int(signal.min() < 0 < signal.max())
        margins = {
            "full": d,
            "edge_only": right["edge"] - left["edge"],
            "coverage": signal[EDIT.index("coverage")],
            "equal_features": float(signal.sum()),
            "equal_residual_with_heads": float(
                signal.sum() + sum(v for k, v in diffs.items() if k != "edit")
            ),
            **{f"without_{k}": d - v for k, v in diffs.items()},
        }
        for k, v in margins.items():
            rows[k].append(0.5 if abs(v) < 1e-8 else float(v > 0))
            if not repeated:
                distinct[k].append(rows[k][-1])
        interventions[fault].append(rows["full"][-1])
        casewise[name].append(rows["full"][-1])
    return {
        "pairs": len(rows["full"]),
        "conflicting_edit_features": conflicting,
        "byte_identical": duplicates if challenge else None,
        "distinct_agreement": {k: float(np.mean(v)) for k, v in distinct.items()}
        if challenge
        else None,
        "renders": sum(map(len, test.values())),
        "agreement": {k: float(np.mean(v)) for k, v in rows.items()},
        "per_intervention": {k: float(np.mean(v)) for k, v in interventions.items()},
        "per_case": {k: float(np.mean(v)) for k, v in casewise.items()},
    }


def fit(panels):
    train = read(ROOT / "development.json")
    test = read(ROOT / "test.json")
    if {s.split("-")[0] for s in test} & {s.split("-")[0] for s in train}:
        raise ValueError("Test story in training")
    model = {k: v for k, v in panels.items() if k != "adverts"}
    model["edit"] = residual(train, model)
    return model, {
        "train_pairs": len(list(pairs(train))),
        "test": evaluate(test, model),
        "challenge": evaluate(read(ROOT / "challenge.json"), model, True),
    }


if __name__ == "__main__":
    model, metrics = fit(read(BASE / "panels.json"))
    write(BASE / "reward.json", model)
    write(ROOT / "joint.json", metrics)
