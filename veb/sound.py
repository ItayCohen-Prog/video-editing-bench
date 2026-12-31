"""Identify takes in the submitted AAC and compare their timing to the brief."""

import re

import numpy as np

from .common import SPF


def locate(pcm, cues):
    # Cross-correlate in the frequency domain. Normalize each offset by its
    # own window energy, so loud wrong takes cannot win by amplitude.
    n = 1 << (len(pcm) + max(len(c.pcm) for c in cues) - 1).bit_length()
    fft = np.fft.rfft(pcm, n)
    energy = np.r_[0, np.cumsum(pcm**2)]
    for cue in cues:
        m = len(cue.pcm)
        if len(pcm) < m:
            yield 0, 0.0, 0.0
            continue
        products = np.fft.irfft(fft * np.fft.rfft(cue.pcm, n).conjugate(), n)[: len(pcm) - m + 1]
        power = energy[m:] - energy[:-m]
        corr = products / np.sqrt(np.maximum(power * sum_squares(cue.pcm), 1e-12))
        k = int(corr.argmax())
        db = 10 * np.log10(max(power[k] / m, 1e-12))
        yield k, float(corr[k]), float(db)


def sum_squares(x):
    return np.sum(x * x)


def inspect_sound(pcm, timeline):
    hits = []
    silence = np.ones(len(pcm), dtype=bool)
    for cue, (sample, r, db) in zip(timeline.cues, locate(pcm, timeline.cues), strict=True):
        matched = r >= 0.82
        delta = sample - cue.start * SPF
        silence[cue.start * SPF : cue.end * SPF] = False
        hits.append(
            {
                "at": cue.start,
                "correlation": round(r, 4),
                "sample_error": delta if matched else None,
                "dbfs": round(db, 2) if matched else None,
                "found": matched,
                "aligned": matched and abs(delta) <= SPF // 2,
                "level": matched and abs(db + 21) <= 1.5,
            }
        )
    gap_db = 10 * np.log10(max(np.mean(pcm[silence] ** 2) if silence.any() else 0, 1e-12))
    peak = float(np.max(abs(pcm)))
    ordered = 0
    previous = -1
    for h in hits:
        if h["found"]:
            t = h["at"] * SPF + h["sample_error"]
            if t > previous:
                previous = t
                ordered += 1
    return {
        "dialogue": ordered / len(hits),
        "sync": sum(h["aligned"] for h in hits) / len(hits),
        "mix": sum(h["level"] for h in hits)
        / len(hits)
        * float(peak <= 10 ** (-0.5 / 20) and gap_db < -40),
    }, {"phrases": hits, "gap_dbfs": round(float(gap_db), 2), "peak": round(peak, 5)}


def timestamp(text):
    match = re.fullmatch(r"(\d\d):([0-5]\d):([0-5]\d),(\d{3})", text)
    if not match:
        raise ValueError("Invalid SRT timestamp")
    h, m, s, ms = map(int, match.groups())
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def parse_srt(text):
    cues = []
    for i, block in enumerate(re.split(r"\n[ \t]*\n+", text.strip()), 1):
        num, timing, phrase = block.split("\n", 2)
        start, end = map(timestamp, timing.split(" --> "))
        if str(i) != num or start >= end or (cues and start < cues[-1][1]):
            raise ValueError("Overlapping or unordered captions")
        cues.append((start, end, " ".join(phrase.split())))
    return cues


def captions(path, timeline):
    try:
        if path.stat().st_size > 32768:
            raise ValueError("SRT too large")
        submitted = parse_srt(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return 0.0, {"error": "missing or malformed SRT"}
    matches = []
    for c in timeline.cues:
        ok = any(
            text == c.text and abs(a - c.start * 50) <= 50 and abs(b - c.end * 50) <= 50
            for a, b, text in submitted
        )
        matches.append(ok)
    return 2 * sum(matches) / (len(submitted) + len(matches)), {
        "matched": matches,
        "count": len(submitted),
    }
