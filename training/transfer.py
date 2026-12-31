"""Six additional production groups, changed test patterns, and held-out fault combinations."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from training.contrast import deterministic
from training.joint import ROOT
from training.lab import export, intervene, lab
from veb.common import digest, read, write
from veb.fidelity import features
from veb.grade import grade
from veb.picture import decode, reference
from veb.timeline import expected

TOPICS = [
    ("Printer", "jams", "paper", "roller", "dirt", "tray"),
    ("Fan", "rattles", "oil", "blade", "lint", "guard"),
    ("Drone", "swerves", "power", "rotor", "gusts", "motor"),
    ("Mouse", "skips", "light", "sensor", "dust", "wheel"),
    ("Speaker", "cracks", "foam", "cone", "heat", "wire"),
    ("Clock", "slows", "charge", "gear", "rust", "hand"),
]
FAULTS = (
    "dissolve",
    "roll_slip",
    "jump_back",
    "truncated",
    "voice_drift",
    "sub_drift",
    "typo",
    "tail_trim",
)


def experiment(args):
    root, dest, name, case = args
    dest.mkdir(parents=True, exist_ok=False)
    folder = root / case["story"]
    tl = expected(folder, case)
    refs = reference(folder, tl)
    rows = {}
    # Each of eight faults appears alone once, and in two combinations.
    for faults in [(), *((f,) for f in FAULTS), *zip(FAULTS, FAULTS[3:] + FAULTS[:3], strict=True)]:
        key = "+".join(faults) or "control"
        out = dest / key
        export(out, *intervene(tl, refs, faults, name))
        result = grade(folder, case, out)
        vector = result["reward"]["measurements"]
        del vector["shots"]
        frames, _ = decode(out / "edit.mp4")
        indices = range(0, min(len(frames), len(refs)), 5)
        vector["edge"] = float(
            features([refs[i][:640] for i in indices], [frames[i][:640] for i in indices])[4]
        )
        vector["checks"] = deterministic(result["components"])
        vector["media"] = [digest(out / file) for file in ("edit.mp4", "edit.srt")]
        rows[key] = vector
    write(dest / "vectors.json", rows)
    print(name, flush=True)
    return name, rows


def generate(path):
    lab(path, lessons=TOPICS, pattern="testsrc", seed=143)
    root = path / "development"
    cases = read(root / "suite.json")["cases"]
    todo = [(root, path / "exports" / name, name, case) for name, case in cases.items()]
    with ProcessPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(experiment, todo))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    write(ROOT / "transfer.json", generate(parser.parse_args().output))
