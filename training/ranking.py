"""Pairwise logistic regression. Folds are disjoint by production throughout."""

from itertools import combinations

import numpy as np


def sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -35, 35)))


def coefficients(x, target, ridge=0.15):
    # Invariant under reversing any comparison and flipping its label.
    scale = np.maximum(np.sqrt((x * x).mean(0)), 1e-6)
    z = x / scale
    w = np.zeros(x.shape[1])
    for _ in range(30):
        p = sigmoid(z @ w)
        h = z.T @ (z * (p * (1 - p))[:, None]) / len(z) + ridge * np.eye(len(w))
        step = np.linalg.solve(h, z.T @ (p - target) / len(z) + ridge * w)
        w -= step
        if abs(step).max() < 1e-9:
            break
    return w / scale


def folds(groups):
    unique = np.unique(groups)
    for part in np.array_split(np.random.default_rng(928).permutation(unique), min(6, len(unique))):
        yield np.isin(groups, part)


def calibrate(x, target, groups):
    # Fit scale to cross-fitted logits, never to in-sample logits.
    pred = np.empty(len(x))
    for mask in folds(groups):
        pred[mask] = x[mask] @ coefficients(x[~mask], target[~mask])
    grid = np.arange(0, 4.01, 0.01)
    scores = pred[:, None] * grid
    loss = (np.logaddexp(0, scores) - target[:, None] * scores).mean(0)
    factor = float(grid[loss.argmin()])
    return coefficients(x, target), factor


def stats(labels, probs, groups):
    accuracy = np.where(probs == 0.5, 0.5, np.where(probs > 0.5, labels, 1 - labels))
    majority = labels != 0.5
    # Scores on individual Bernoulli votes, rather than squared error on vote share.
    ll = -(labels * np.log(probs) + (1 - labels) * np.log1p(-probs))
    brier = labels * (1 - probs) ** 2 + (1 - labels) * probs**2
    conf = np.maximum(probs, 1 - probs)
    bins = np.minimum((conf * 10).astype(int), 9)
    rows = []
    for i in np.unique(bins):
        m = bins == i
        rows.append([int(m.sum()), float(conf[m].mean()), float(accuracy[m].mean())])
    return {
        "agreement": float(accuracy.mean()),
        "majority_agreement": float(
            np.mean(np.sign(labels[majority] - 0.5) == np.sign(probs[majority] - 0.5))
        )
        if majority.any()
        else None,
        "log_loss": float(ll.mean()),
        "brier": float(brier.mean()),
        "ece": sum(n * abs(a - b) for n, a, b in rows) / len(labels),
        "bins": rows,
        "group_agreement": [float(accuracy[groups == i].mean()) for i in np.unique(groups)],
    }


def assess(x, y, groups, features, subsets):
    x, y, groups = map(np.asarray, (x, y, groups))
    if len(np.unique(groups)) < 4:
        raise ValueError("Need at least four independent groups")
    metrics = {}
    for name, cols in {"full": list(features), **subsets}.items():
        data = x[:, [list(features).index(k) for k in cols]]
        pred = np.zeros(len(y))
        for m in folds(groups):
            w, factor = calibrate(data[~m], y[~m], groups[~m])
            pred[m] = sigmoid(data[m] @ w * factor)
        metrics[name] = stats(y, pred, groups)
    w, factor = calibrate(x, y, groups)
    # Paired comparisons of group means. Avoid treating repeated votes as new scenes.
    base = np.array(metrics["full"]["group_agreement"])
    ix = np.random.default_rng(972).integers(0, len(base), size=(5000, len(base)))
    for v in metrics.values():
        d = base - v["group_agreement"]
        v["macro_gain_95"] = np.quantile(d[ix].mean(1), [0.025, 0.975]).tolist()
    return {"features": features, "coefficients": w.round(9).tolist(), "factor": factor}, metrics


def inter_rater(votes):
    return float(
        np.mean(
            [
                sum(a == b for a, b in combinations([1] * left + [0] * right, 2))
                / ((left + right) * (left + right - 1) / 2)
                for left, right in votes
                if left + right > 1
            ]
        )
    )
