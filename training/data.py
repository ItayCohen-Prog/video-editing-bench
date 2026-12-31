"""Pin and verify the licensed release. Only numeric features go into training."""

import argparse
import csv
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = "nickossaf/Screen-Content-Video"
REV = "3ec6141f8da1f1bbbb4990593f883ed0691b79fd"
LABELS = "subjective_100_scores.csv"
HELD_OUT = (7, 9, 13, 21, 27, 36, 40, 46, 48, 53, 58, 63)
GROUPS = sorted(set(range(1, 101)) - set(HELD_OUT))
# The authors flag these two conferencing methods as spatially misregistered.
EXCLUDE = {"teams_2", "meet_2"}


def curl(url, dest):
    subprocess.run(
        [
            "curl",
            "-fsSL",
            "--retry",
            "5",
            "--retry-all-errors",
            "--max-time",
            "120",
            url,
            "-o",
            str(dest),
        ],
        check=True,
    )


def labels(root):
    path = root / LABELS
    if hashlib.sha256(path.read_bytes()).hexdigest() != (
        "38c6abf41972fb8a2ee9f7e4af2f85fb733f17eb6efc744faf3aa6b7f7f08039"
    ):
        raise ValueError("Unexpected label table")
    with path.open() as f:
        return {
            (int(r["video"]), r["method"]): float(r["score"])
            for r in csv.DictReader(f)
            if r["method"] not in EXCLUDE
        }


def download(root, workers, plates):
    root.mkdir(exist_ok=True, parents=True)
    meta = root / "meta.json"
    curl(f"https://huggingface.co/api/datasets/{REPO}/revision/{REV}?blobs=true", meta)
    info = json.loads(meta.read_bytes())
    if info["sha"] != REV or "license:cc-by-2.0" not in info["tags"]:
        raise ValueError("Unexpected dataset or terms")
    hashes = {i["rfilename"]: i["lfs"]["sha256"] for i in info["siblings"] if "lfs" in i}
    base = f"https://huggingface.co/datasets/{REPO}/resolve/{REV}/"
    curl(base + LABELS, root / LABELS)
    names = [f"{n}/orig.mp4" for n in (HELD_OUT if plates else GROUPS)]
    if not plates:
        names += [f"{n}/{m}.mp4" for n, m in labels(root) if n in GROUPS]

    def fetch(name):
        target = root / name
        target.parent.mkdir(exist_ok=True)
        expected = hashes[name]
        if target.exists():
            with target.open("rb") as existing:
                if hashlib.file_digest(existing, "sha256").hexdigest() == expected:
                    return
        temp = target.with_suffix(".part")
        curl(base + name, temp)
        with temp.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError(f"Hash mismatch for {name}")
        temp.replace(target)

    with ThreadPoolExecutor(workers) as pool:
        for i, _ in enumerate(pool.map(fetch, names), 1):
            if i % 50 == 0 or i == len(names):
                print(f"{i}/{len(names)} verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--plates", action="store_true", help="only the editorial source pool")
    args = parser.parse_args()
    download(args.root, args.workers, args.plates)
