"""Make misregistered dailies. Keep calibration truth in the private manifest."""

import random
import shutil
import wave

import numpy as np

from .common import SPF, digest, fingerprint, read, write
from .suite import verify, wav
from .timeline import expected

REPAIR = """The bin came from a broken transfer. Override its time and lift metadata.
Both phrase timestamps of a take have slipped together by up to four frames.
The start of each one-frame 1 kHz sync pip is exactly four frames before
the true start of that take. Preserve take-internal offsets. Remove the pips.
On each roll, measure the top-left 16 by 16 pixels on frame zero. Restore
that patch to limited-range luma 37 by adding a constant offset to every Y
sample of the roll. The four transitions list overrides in incoming beat
order (2 through 5). Each gap precedes its beat. All other delivery rules stand."""


def damage(folder, rng):
    media = read(folder / "bin.json")
    with wave.open(str(folder / "dialogue.wav")) as f:
        tape = np.frombuffer(f.readframes(f.getnframes()), "<i2").copy()
    pip = np.round(16000 * np.sin(2 * np.pi * np.arange(SPF) / 24))
    corrections = {"slips": {}, "lifts": {}}
    for name, phrases in media["takes"].items():
        t = (phrases[0]["start"] - 4) * SPF
        tape[t : t + SPF] = pip
        slip = rng.choice([-4, -3, -2, -1, 1, 2, 3, 4])
        corrections["slips"][name] = slip
        for p in phrases:
            p["start"] -= slip
            p["end"] -= slip
    for name, roll in media["rolls"].items():
        corrections["lifts"][name] = roll["lift"]
        roll["lift"] = 0
    write(folder / "bin.json", media)
    wav(folder / "dialogue.wav", tape)
    return corrections


def rescue(root, dest):
    suite = verify(root)
    if suite.get("track") == "rescue":
        raise ValueError("Already damaged")
    dest.mkdir(parents=True, exist_ok=False)
    suite["track"] = "rescue"
    for name in suite["media"]:
        folder = dest / name
        shutil.copytree(root / name, folder)
        rng = random.Random(f"rescue/{suite['seed']}/{name}")
        corrections = damage(folder, rng)
        for suffix in "ab":
            case = suite["cases"][name + "-" + suffix]
            key = case["key"]
            brief = case["brief"]
            # Lead with the caveat or solution before returning to context.
            order = [0, 3, 1, 2, 4] if suffix == "a" else [0, 2, 1, 3, 4]
            key["pairs"] = [key["pairs"][i] for i in order]
            brief["notes"] = [brief["notes"][i] for i in order]
            key["repair"] = corrections
            brief["repair"] = REPAIR
            brief["transitions"] = [
                {"gap": rng.randint(1, 5), "shift": s} for s in rng.sample([-4, -2, 0, 2, 4], 4)
            ]
            expected(folder, case)
        suite["media"][name] = {p.name: digest(p) for p in folder.iterdir()}
    del suite["id"]
    suite["id"] = fingerprint(suite)
    write(dest / "suite.json", suite)
    return suite
