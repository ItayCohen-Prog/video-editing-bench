"""Recover editorial decisions from the delivered video, speech and sidecar."""

from collections import Counter
from difflib import SequenceMatcher
from itertools import groupby, pairwise

import numpy as np

from .common import RATE, SPF
from .rhythm import describe, thumbnail
from .sequence import alignment, delay
from .sound import parse_srt

EDIT = (
    "spoken_hook",
    "visual_hook",
    "order",
    "retention",
    "spacing",
    "transitions",
    "coverage",
    "continuity",
    "caption_text",
    "caption_timing",
    "reading_time",
    "av_lock",
)


def recover(reference, frames, ticks):
    """Nearest source fingerprints. Center luma to tolerate color correction."""

    def matrix(images):
        x = np.stack([a[4:640:12, 4::10] for a in images]).reshape(len(images), -1).astype("f")
        return x - x.mean(1, keepdims=True)

    a, b = matrix(reference), matrix(frames)
    distances = (
        np.sum(a * a, axis=1)[None, :] + np.sum(b * b, axis=1)[:, None] - 2 * (b @ a.T)
    ) / a.shape[1]
    return [
        ticks[j] if d < 18**2 else ("unknown", i)
        for i, (j, d) in enumerate(zip(distances.argmin(1), distances.min(1), strict=True))
    ]


def segments(ticks):
    result = []
    for reel, g in groupby(enumerate(ticks), key=lambda x: x[1][0]):
        entries = list(g)
        first = entries[0][0]
        offset = Counter(t - i for i, (_, t) in entries).most_common(1)[0][0]
        result.append((reel, first + offset, first + offset + len(entries)))
    return result


def text_features(path, cues, observed):
    try:
        if path.stat().st_size > 32768:
            raise ValueError
        rows = parse_srt(path.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError):
        return [0.0, 0.0, 0.0]
    # One-to-one text alignment prevents filling the screen with every possibility.
    targets = " ".join(c.text for c in cues).casefold().split()
    actual = " ".join(text for _, _, text in rows).casefold().split()
    if not actual or len(actual) > 4 * len(targets):
        return [0.0, 0.0, 0.0]
    exact = SequenceMatcher(None, targets, actual, autojunk=False).ratio()
    overlap = legible = 0.0
    available = set(range(len(rows)))
    for cue, start in zip(cues, observed, strict=True):
        if start is None or not available:
            continue
        i = max(available, key=lambda i: SequenceMatcher(None, cue.text, rows[i][2]).ratio())
        available.remove(i)
        a, b, text = rows[i]
        t = start * 50
        end = t + 50 * (cue.end - cue.start)
        overlap += max(0, min(b, end) - max(a, t)) / (max(end, b) - min(a, t))
        legible += min(1, (b - a) / (50 * max(1, len(text))))
    return [exact, overlap / len(cues), legible / len(cues)]


def measure(reference, frames, timeline, audio, path):
    ticks = timeline.frames
    placed = recover(reference, frames, ticks)
    ref, out = segments(ticks), segments(placed)
    where = {}
    for i, (rid, t) in enumerate(placed):
        where.setdefault(rid, []).append(i - t)
    offsets = {r: Counter(values).most_common(1)[0][0] for r, values in where.items()}
    obs = [
        None if h["sample_error"] is None else h["at"] + h["sample_error"] / SPF
        for h in audio["phrases"]
    ]
    cues = timeline.cues
    # Remove intentional J/L cuts. Recover retimes relative to each actual roll,
    # so moving sound and picture together incurs no false sync loss.
    lags = []
    for i, at in enumerate(obs):
        onset = cues[i // 2 * 2].start
        j = min(onset + 6, len(ticks) - 1)
        rid, src = ticks[j]
        if at is not None and rid in offsets:
            lags.append((at - cues[i].start - (offsets[rid] + src - j)) * SPF / RATE)
    rank = sum(
        a is not None and b is not None and a < b for i, a in enumerate(obs) for b in obs[i + 1 :]
    )
    pauses = []
    for i, (a, b) in enumerate(pairwise(obs)):
        pauses.append(
            0
            if a is None or b is None
            else np.exp(-abs((b - a) - (cues[i + 1].start - cues[i].start)) / 6)
        )
    cuts = [i for i in range(1, len(ticks)) if ticks[i - 1][0] != ticks[i][0]]
    changes = [i for i in range(1, len(placed)) if placed[i - 1][0] != placed[i][0]]
    closeness = sum(max((np.exp(-abs(c - d) / 4) for d in changes), default=0) for c in cuts)
    flow = sum(r == s and y == x + 1 for (r, x), (s, y) in pairwise(placed))
    values = [
        np.mean(
            [
                0 if v is None else np.exp(-abs(v - c.start) / 5) * min(1.0, h["correlation"] ** 2)
                for c, v, h in zip(cues[:2], obs[:2], audio["phrases"][:2], strict=True)
            ]
        ),
        sum(r == ticks[0][0] for r, _ in placed[:15]) / 15,
        2 * rank / (len(cues) * (len(cues) - 1)),
        1 - obs.count(None) / len(cues),
        np.mean(pauses),
        2 * closeness / (len(cuts) + len(changes)),
        sum(t == p for t, p in zip(ticks, placed, strict=False)) / max(len(ticks), len(placed)),
        min(1, flow / max(1, len(ticks) - len(ref))),
        *text_features(path, cues, obs),
        sum(np.exp(-abs(lag) / 0.12) for lag in lags) / len(cues),
    ]

    def motion(ys):
        return describe([thumbnail(x[:640]) for x in ys[::4]])

    return {
        "edit": np.round(values, 7).tolist(),
        "shots": [list(segment) for segment in out],
        "story": (alignment(ref, out) - np.ones(9)).round(7).tolist(),
        "sync": (sum((delay(t) for t in lags), np.zeros(5)) / len(cues)).round(7).tolist(),
        "visual": (motion(frames) - motion(reference)).round(7).tolist(),
    }
