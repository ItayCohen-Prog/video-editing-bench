"""Prepare derived annotation tables. No underlying footage is downloaded."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from urllib.request import urlretrieve

from veb.common import digest, write
from veb.sequence import alignment

AVS = "9cf014ba2c02551f4494cae685607ca3b5328f43"
MEDIT = "87c88bc316ac457088342fa988383f0c3400e091"
OUTPUT = Path(__file__).parent


def fetch(path, url, sha):
    if not path.exists():
        urlretrieve(url, path)
    if digest(path) != sha:
        raise ValueError(f"Annotation digest drift: {path.name}")
    return path


def ticks(stamp):
    h, m, s, f = map(int, stamp.split(":"))
    return 60 * (3600 * h + 60 * m + s) + f


def support(root):
    import duckdb

    path = fetch(
        root / "edit.parquet",
        f"https://huggingface.co/datasets/kattyan/MEDit-Bench/resolve/{MEDIT}/data/train.parquet",
        "0f46bfb60c6ae2c1075af847338f702ed9ac61578ed659592bfe90c05dee2351",
    )
    examples = defaultdict(lambda: defaultdict(dict))
    for source, message, editor, shots in duckdb.read_parquet(str(path)).fetchall():
        examples[source][message][editor] = [
            (0, ticks(a), max(ticks(a) + 1, ticks(b))) for a, b in shots
        ]
    rows = []
    for group, messages in enumerate(examples.values()):
        for key, panel in messages.items():
            for i, ref in panel.items():
                for j, match in panel.items():
                    if i == j:
                        continue
                    x = alignment(ref, match)
                    for other, choices in messages.items():
                        if other != key:
                            rows.append([group, *(x - alignment(ref, choices[j])).round(7)])
    return rows


def offsets(root):
    path = fetch(
        root / "amazon.csv",
        f"https://raw.githubusercontent.com/amazon-science/avgen-eval-toolkit/{AVS}/Human_Annotations/compiled_filtered_scores.csv",
        "e0ccde8a25c0bc98af9b303bb1669213f1c2ea9367c96104ebc18868a601b396",
    )
    groups = defaultdict(dict)
    # Positive values below mean a delay at playback. The source code calls an advance positive.
    shifts = [-1, -0.5, -0.125, 0.045, 0.1, 0.125, 0.25, 0.5, 1, 2]
    with path.open() as f:
        for row in csv.DictReader(f):
            uid, sep, i = row["video_name"].partition("_output_01_")
            if sep:
                groups[uid][str(shifts[int(i[0])])] = float(row["score"])
    return list(groups.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    root = parser.parse_args().cache
    root.mkdir(parents=True, exist_ok=True)
    write(OUTPUT / "support.json", support(root))
    write(OUTPUT / "offsets.json", offsets(root))
