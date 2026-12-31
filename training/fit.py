"""Fit a constrained Bradley-Terry ranker, calibrate and evaluate by source."""

import argparse
import csv
from itertools import combinations
from pathlib import Path

import numpy as np

from training.data import GROUPS, REV
from veb.common import digest, write
from veb.fidelity import FEATURES, utility


def split():
    groups = np.random.default_rng(904).permutation(GROUPS).tolist()
    return {"train": groups[:52], "calibration": groups[52:70], "test": groups[70:]}


def load(path):
    rows = {n: {} for n in GROUPS}
    with path.open() as f:
        for r in csv.DictReader(f):
            group = rows[int(r["source"])]
            name = r["method"]
            if name in group:
                raise ValueError("Duplicate distortion")
            group[name] = (float(r["score"]), np.array([float(r[k]) for k in FEATURES]))
    if any(len(g) != 14 for g in rows.values()):
        raise ValueError("Incomplete source group")
    return rows


def pairs(rows, groups):
    diffs, gaps, ids, mae = [], [], [], []
    ties = 0
    for n in groups:
        for (a, x), (b, y) in combinations(rows[n].values(), 2):
            if a == b:
                ties += 1
                continue
            # Positive logit means that the lower-loss item is the human winner.
            diffs.append(np.sign(a - b) * (np.log1p(y) - np.log1p(x)))
            mae.append(np.sign(a - b) * (y[0] - x[0]))
            ids.append(n)
            gaps.append(abs(a - b))
    return np.array(diffs), np.array(gaps), np.array(ids), np.array(mae), ties


def fit(train, calibration):
    scale = np.maximum(train.std(0), 1e-6)
    x = train / scale
    # Convex logistic pair loss with a nonnegative coefficient for each damage
    # feature. This prevents a lower error from reducing utility, all else equal.
    regularization = 0.01
    step = 1 / (0.25 * np.linalg.norm(x, ord=2) ** 2 / len(x) + regularization)
    w = np.zeros(x.shape[1])
    for _ in range(4000):
        gradient = regularization * w - x.T @ sigmoid(-x @ w) / len(x)
        update = np.maximum(w - step * gradient, 0)
        if np.max(abs(update - w)) < 1e-10:
            break
        w = update
    logits = (calibration / scale) @ w
    grid = np.geomspace(0.1, 10, 601)
    loss = np.logaddexp(0, -logits[:, None] / grid).mean(0)
    return {
        "features": list(FEATURES),
        "weights": w.tolist(),
        "scale": scale.tolist(),
        "temperature": float(grid[loss.argmin()]),
    }


def sigmoid(x):
    return np.exp(-np.logaddexp(0, -x))


def correct(logits):
    return (logits > 0).astype(float) + 0.5 * (logits == 0)


def interval(values, ids):
    # Source-cluster bootstrap. Correlated pairs must move together.
    groups = np.unique(ids)
    sums = np.array([values[ids == n].sum() for n in groups])
    counts = np.array([(ids == n).sum() for n in groups])
    sample = np.random.default_rng(717).integers(0, len(groups), (5000, len(groups)))
    return np.quantile(sums[sample].sum(1) / counts[sample].sum(1), [0.025, 0.975]).tolist()


def evaluate(test, model):
    x, gaps, ids, mae, ties = test
    logits = (x / model["scale"]) @ model["weights"] / model["temperature"]
    wins = correct(logits)
    conf = sigmoid(abs(logits))
    bins = []
    ece = 0
    for k in range(5):
        idx = np.minimum(((conf - 0.5) * 10).astype(int), 4) == k
        if idx.any():
            acc = float(wins[idx].mean())
            expected = float(conf[idx].mean())
            ece += idx.mean() * abs(acc - expected)
            bins.append(
                {"lower": (5 + k) / 10, "n": int(idx.sum()), "predicted": expected, "actual": acc}
            )
    return {
        "sources": len(np.unique(ids)),
        "pairs": len(x),
        "ties_omitted": ties,
        "agreement": float(wins.mean()),
        "ci95": interval(wins, ids),
        "mae_agreement": float(correct(mae).mean()),
        "single_feature_agreement": {
            name: float(correct(x[:, i]).mean()) for i, name in enumerate(FEATURES)
        },
        "lift_vs_mae_ci95": interval(wins - correct(mae), ids),
        "constant_agreement": 0.5,
        "brier": float(np.mean(sigmoid(-logits) ** 2)),
        "uncalibrated_brier": float(np.mean(sigmoid(-logits * model["temperature"]) ** 2)),
        "log_loss": float(np.logaddexp(0, -logits).mean()),
        "ece": float(ece),
        "reliability": bins,
        "by_gap": {
            name: {"n": int(mask.sum()), "agreement": float(wins[mask].mean())}
            for name, mask in [("below_0.5", gaps < 0.5), ("at_least_0.5", gaps >= 0.5)]
            if mask.any()
        },
        "by_source": {str(n): float(wins[ids == n].mean()) for n in np.unique(ids)},
    }


def experiment(path):
    groups = split()
    rows = load(path)
    train, cal, test = [pairs(rows, g) for g in groups.values()]
    model = fit(train[0], cal[0])
    model["data_sha256"] = digest(path)
    model["revision"] = REV
    report = {
        "split": groups,
        "train_pairs": len(train[0]),
        "calibration_pairs": len(cal[0]),
        "test": evaluate(test, model),
    }
    # Check the deployed scoring function on every held-out pair.
    for n in groups["test"]:
        for (a, x), (b, y) in combinations(rows[n].values(), 2):
            delta = utility(x, model) - utility(y, model)
            if not np.isfinite(delta):
                raise ValueError("Non-finite utility")
    return model, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("training/features.csv"))
    parser.add_argument("--model", type=Path, default=Path("veb/model.json"))
    parser.add_argument("--report", type=Path, default=Path("training/metrics.json"))
    args = parser.parse_args()
    model, report = experiment(args.data)
    write(args.model, model)
    write(args.report, report)
    print(report["test"])
