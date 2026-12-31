"""Compare shot decisions in source time, independently of the output clock."""

import numpy as np

FIELDS = (
    "support",
    "precision",
    "recall",
    "opener",
    "sequence",
    "edits",
    "pacing",
    "count",
    "runtime",
)


def alignment(ref, out):
    """Lists of half-open (reel, source in, source out) segments in playback order."""
    if not out:
        return np.zeros(len(FIELDS))
    a = np.array([end - start for _, start, end in ref])
    b = np.array([end - start for _, start, end in out])
    overlap = np.array(
        [
            [max(0, min(end, d) - max(start, c)) if reel == r else 0 for r, c, d in out]
            for reel, start, end in ref
        ]
    )
    dice = 2 * overlap / (a[:, None] + b)
    # Dynamic program for maximal ordered, non-repeating shot correspondence.
    best = np.zeros((len(a) + 1, len(b) + 1))
    for i, j in np.ndindex(dice.shape):
        best[i + 1, j + 1] = max(best[i, j + 1], best[i + 1, j], best[i, j] + dice[i, j])
    p = np.minimum(b, overlap.sum(0)).sum() / b.sum()
    r = np.minimum(a, overlap.sum(1)).sum() / a.sum()
    # Compare entry/exit points on the same reel on the scale of a typical shot.
    scale = np.median(a) * 0.15
    edges = np.array(
        [
            [
                np.exp(-np.abs(np.subtract(a1, b1)) / scale) if ra == rb else np.zeros(2)
                for rb, *b1 in out
            ]
            for ra, *a1 in ref
        ]
    )
    grid = np.linspace(0.1, 0.9, 5)
    qa, qb = np.quantile(a, grid), np.quantile(b, grid)
    return np.array(
        [
            2 * p * r / max(1e-8, p + r),
            p,
            r,
            dice[0, 0],
            2 * best[-1, -1] / (len(a) + len(b)),
            (edges.max(1).mean() + edges.max(0).mean()) / 2,
            (np.minimum(qa, qb) / np.maximum(qa, qb)).mean(),
            min(len(a), len(b)) / max(len(a), len(b)),
            min(a.sum(), b.sum()) / max(a.sum(), b.sum()),
        ]
    )


SYNC = ("absolute", "threshold", "lead", "late", "severe")


def delay(seconds):
    t = abs(seconds)
    return np.array(
        [
            min(2, t),
            min(1, t / 0.25),
            min(1, max(0, -seconds) / 0.5),
            min(1, max(0, seconds) / 0.5),
            min(1, max(0, t - 0.125) / 0.375),
        ]
    )
