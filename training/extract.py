"""Extract one row per distortion. Cache by source to allow interruption."""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import av

from training.data import GROUPS, labels
from veb.fidelity import FEATURES, features, luma


def samples(path):
    frames = []
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        stream.codec_context.thread_count = 1
        last = None
        for frame in container.decode(stream):
            last = frame
            if frame.time >= 0.5 + len(frames) * 1.6 - 1 / 60:
                if frame.format.name != "yuv444p":
                    raise ValueError(f"Unexpected pixel format {path}: {frame.format}")
                frames.append(luma(frame))
                if len(frames) == 6:
                    break
        if last is None:
            raise ValueError(f"Empty video {path}")
        # Some conference streams terminate before the final sample. Hold the
        # last available picture instead of dropping hard examples.
        if len(frames) < 6:
            frames.extend([luma(last)] * (6 - len(frames)))
    return frames


def group(job):
    root, n, methods = job
    folder = root / str(n)
    cache = folder / "luma-v1.json"
    if cache.is_file():
        return json.loads(cache.read_text())
    ref = samples(folder / "orig.mp4")
    rows = []
    for method, score in methods:
        values = features(ref, samples(folder / f"{method}.mp4"))
        rows.append([n, method, score, *[round(float(v), 7) for v in values]])
    cache.with_suffix(".part").write_text(json.dumps(rows))
    cache.with_suffix(".part").replace(cache)
    return rows


def extract(root, dest, workers):
    scores = labels(root)
    jobs = [(root, n, [(m, s) for (g, m), s in scores.items() if g == n]) for n in GROUPS]
    with ProcessPoolExecutor(workers) as pool:
        results = []
        for group_rows in pool.map(group, jobs):
            results.extend(group_rows)
            print(f"{len(results)} videos", flush=True)
    with dest.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["source", "method", "score", *FEATURES])
        writer.writerows(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--dest", type=Path, default=Path("training/features.csv"))
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    extract(args.root, args.dest, args.workers)
