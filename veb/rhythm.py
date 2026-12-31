"""Clip-level spatial and temporal statistics from a common 5 Hz luma grid."""

import numpy as np
from PIL import Image

NAMES = (
    "detail",
    "contrast",
    "clipping",
    "texture_variation",
    "motion",
    "jerk",
    "freeze",
    "cut_rate",
    "peak_motion",
    "opening_energy",
    "opening_change",
    "range",
    "drift",
    "rhythm",
    "ending_energy",
)


def thumbnail(y):
    return np.asarray(Image.fromarray(y).resize((96, 96), Image.Resampling.BOX))


def describe(samples):
    x = np.asarray(samples, dtype=np.float64) / 255
    if len(x) < 3:
        x = np.concatenate([x, np.repeat(x[-1:], 3 - len(x), axis=0)])
    detail = sum(abs(np.diff(x, axis=i)).mean((1, 2)) for i in (1, 2))
    diff = np.diff(x, axis=0)
    motion = abs(diff).mean((1, 2))
    # Histogram distance separates abrupt scene changes from pans and camera shake.
    hist = np.array([np.bincount((a * 15).astype(int).ravel(), minlength=16) / a.size for a in x])
    cuts = abs(np.diff(hist, axis=0)).sum(1) > 0.7
    return np.array(
        [
            detail.mean(),
            x.std((1, 2)).mean(),
            ((x < 0.075) | (x > 0.91)).mean(),
            detail.std(),
            np.median(motion),
            abs(np.diff(diff, axis=0)).mean(),
            (motion < 0.004).mean(),
            cuts.mean(),
            motion.max(),
            motion[:5].mean(),
            abs(x[:5].mean(0) - x.mean(0)).mean(),
            x.std(0).mean(),
            abs(x[-1] - x[0]).mean(),
            motion.std() / (0.01 + motion.mean()),
            motion[-5:].mean(),
        ]
    )
