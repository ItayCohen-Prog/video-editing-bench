"""Controlled editing experiments. Supervisory labels here are synthetic, never votes."""

import argparse
import random
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from veb.common import SPF, digest, read, write
from veb.editorial import measure
from veb.fidelity import features
from veb.picture import decode, reference
from veb.render import clock, mix
from veb.sound import inspect_sound
from veb.suite import build, wav
from veb.timeline import expected

LESSONS = [
    ("Brush", "smudges", "paint", "bristles", "water", "canvas"),
    ("Compass", "drifts", "north", "needle", "iron", "bearing"),
    ("Pump", "leaks", "air", "valve", "sand", "seal"),
    ("Kite", "dives", "wind", "tail", "rain", "string"),
    ("Hive", "cools", "honey", "comb", "ice", "lid"),
    ("Torch", "dims", "light", "bulb", "dust", "lens"),
    ("Faucet", "drips", "water", "washer", "grit", "pipe"),
    ("Watch", "stops", "time", "spring", "heat", "dial"),
]


def lab(root, lessons=LESSONS, pattern="testsrc2", seed=31):
    from training.assets import voices

    stories = {}
    assets = root / "assets"
    assets.mkdir(parents=True)
    for i, (name, verb, material, part, hazard, test) in enumerate(lessons):
        lines = [
            f"Why this {name}|{verb} again",
            f"A new {name}|could help",
            f"Check the {part}|for wear",
            f"Add {material}|in stages",
            f"Find the {part}|and clean it",
            f"Watch for {hazard}|as you go",
            f"Test the {test}|before use",
            f"Ignore the {test}|every time",
        ]
        stories[name.lower()] = {
            "title": name,
            "screens": [i * 2, i * 2 + 1],
            "takes": [
                [line, title, title]
                for line, title in zip(
                    lines,
                    [name, "Replace", part, material, "Clean", hazard, test, "Skip"],
                    strict=True,
                )
            ],
            "notes": [list("abcde")] * 2,
        }
        for n in (i * 2, i * 2 + 1):
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    f"{pattern}=size=480x322:rate=20:duration=10,hue=h={n * 22}",
                    "-c:v",
                    "libx264",
                    "-threads",
                    "2",
                    str(assets / f"{n}.mp4"),
                ],
                check=True,
            )
    write(root / "stories.json", stories)
    (root / "SOURCES.md").write_text(
        f"Original synthetic eSpeak speech and FFmpeg {pattern} geometry."
    )
    voices(stories, assets / "speech.npz")
    build(root / "development", seed, root / "stories.json")


def export(dest, frames, tape, captions):
    dest.mkdir()
    wav(dest / "audio.wav", tape)
    (dest / "edit.srt").write_text(
        "".join(
            f"{i}\n{clock(a)} --> {clock(b)}\n{text}\n\n"
            for i, (a, b, text) in enumerate(captions, 1)
        )
    )
    with subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "yuv420p",
            "-s",
            "360x640",
            "-r",
            "20",
            "-i",
            "-",
            "-i",
            str(dest / "audio.wav"),
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-threads",
            "2",
            "-preset",
            "ultrafast",
            "-filter_threads",
            "1",
            "-c:a",
            "aac",
            "-aac_coder",
            "fast",
            "-b:a",
            "96k",
            str(dest / "edit.mp4"),
        ],
        stdin=subprocess.PIPE,
    ) as p:
        with p.stdin:
            for image in frames:
                p.stdin.write(image.tobytes())
        if p.wait():
            raise ValueError("Render failed")


def intervene(tl, ref, faults, seed):
    rng = random.Random(seed)
    y = list(ref)
    rows = [[c.start, c.end, c.text] for c in tl.cues]
    clips = [np.array(mix(c.pcm * 32768)) for c in tl.cues]
    audio = np.zeros(len(y) * SPF, np.int16)
    for c, clip in zip(tl.cues, clips, strict=True):
        audio[c.start * SPF : c.end * SPF] = clip
    cuts = [i for i in range(1, len(y)) if tl.frames[i - 1][0] != tl.frames[i][0]]
    # Independent interventions on speech, picture and the timed sidecar.
    if "opener" in faults:
        n = min(cuts[0], tl.cues[1].end)
        y[:n] = ref[cuts[0] : cuts[0] + n]
        audio[: tl.cues[1].end * SPF] = 0
    if "sequence" in faults:
        pos = [tl.cues[k].start for k in (2, 6)]
        i, j = pos
        n = min(tl.cues[3].end - i, tl.cues[7].end - j)
        y[i : i + n], y[j : j + n] = y[j : j + n], y[i : i + n]
        audio[i * SPF : (i + n) * SPF], audio[j * SPF : (j + n) * SPF] = (
            audio[j * SPF : (j + n) * SPF].copy(),
            audio[i * SPF : (i + n) * SPF].copy(),
        )
    if "splice" in faults:
        for i in cuts[::2]:
            d = rng.randint(3, 7)
            y[i : i + d] = [ref[i - 1]] * d
    if "hold" in faults:
        n = tl.cues[5].start
        y[n : n + 20] = [ref[n]] * 20
    if "insert" in faults:
        y[tl.insert.start : tl.insert.stop] = ref[: len(tl.insert)]
    if "word" in faults:
        for c in rows[1::3]:
            c[2] = "unrelated words"
    if "omit" in faults:
        del rows[2:6]
    if "rush" in faults:
        for c in rows:
            c[1] = c[0] + 3
    if "sub_delay" in faults:
        for c in rows:
            c[0] += 7
            c[1] += 7
    if "delay" in faults:
        audio = np.roll(audio, rng.randint(4, 9) * SPF)
    if "silence" in faults:
        c = tl.cues[6]
        audio[c.start * SPF : c.end * SPF] = 0
    if "pause" in faults:
        t = tl.cues[4].start
        n = rng.randint(10, 16)
        y[t:t] = [y[t - 1]] * n
        audio = np.insert(audio, t * SPF, np.zeros(n * SPF, np.int16))
        for a in rows:
            if a[0] >= t:
                a[0] += n
                a[1] += n
    if "dissolve" in faults:
        t = cuts[0]
        for j in range(4):
            y[t + j] = (
                (5 - j) * ref[t - 1].astype(float) / 6 + (j + 1) * ref[t + j].astype(float) / 6
            ).astype(np.uint8)
    if "roll_slip" in faults:
        t = tl.insert.start
        y[t : t + len(tl.insert)] = y[t + 2 : t + len(tl.insert)] + y[t : t + 2]
    if "jump_back" in faults:
        t = tl.cues[7].start
        y[t : t + 5] = y[t - 5 : t]
    if "truncated" in faults:
        audio[: 4 * SPF] = 0
    if "voice_drift" in faults:
        t = tl.cues[6].start * SPF
        audio[t:] = np.roll(audio[t:], SPF * 2)
    if "sub_drift" in faults:
        for row in rows[4:]:
            row[0] += 2
            row[1] += 2
    if "typo" in faults:
        rows[8][2] = rows[8][2][:-1] + "x"
    if "tail_trim" in faults:
        del y[-3:]
        audio = audio[: -3 * SPF]
    return y, audio, rows


def experiment(args):
    root, dest, name, case, challenge = args
    tl = expected(root / case["story"], case)
    refs = reference(root / case["story"], tl)
    dest.mkdir(parents=True)
    labels = [
        "opener",
        "sequence",
        "splice",
        "hold",
        "insert",
        "word",
        "omit",
        "rush",
        "sub_delay",
        "delay",
        "silence",
        "pause",
    ]
    variants = (
        [()] + [(k,) for k in labels] + list(zip(labels, labels[5:] + labels[:5], strict=True))
    )
    if challenge:
        unseen = [
            "dissolve",
            "roll_slip",
            "jump_back",
            "truncated",
            "voice_drift",
            "sub_drift",
            "typo",
            "tail_trim",
        ]
        variants = [(), ("hold",)] + [(k,) for k in unseen] + [("hold", k) for k in unseen]
    rows = {}
    for faults in variants:
        tag = "+".join(faults) or "control"
        folder = dest / tag
        export(folder, *intervene(tl, refs, faults, name))
        frames, pcm = decode(folder / "edit.mp4")
        audio = inspect_sound(pcm, tl)[1]
        v = measure(refs, frames, tl, audio, folder / "edit.srt")
        n = min(len(frames), len(refs))
        samples = range(0, n, 5)
        v["edge"] = float(
            features([refs[i][:640] for i in samples], [frames[i][:640] for i in samples])[4]
        )
        if challenge:
            v["hashes"] = [digest(folder / k) for k in ("edit.mp4", "edit.srt")]
        del v["shots"]
        rows[tag] = v
    write(dest / "vectors.json", rows)
    print(name, flush=True)
    return name, rows


def generate(root, dest, challenge=False):
    todo = [
        (root, dest / name, name, case, challenge)
        for name, case in read(root / "suite.json")["cases"].items()
    ]
    with ProcessPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(experiment, todo))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("test", type=Path)
    args = parser.parse_args()
    lab(args.cache)
    for split, source in [("development", args.cache / "development"), ("test", args.test)]:
        write(
            Path(__file__).parent / f"{split}.json",
            generate(source, args.cache / "exports" / split),
        )
    write(
        Path(__file__).parent / "challenge.json",
        generate(args.test, args.cache / "exports/challenge", True),
    )
