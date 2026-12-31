"""Compile private answer keys separately from the media and client briefs."""

import random
import re
import wave

import numpy as np

from .common import BASE, FPS, RATE, SPF, digest, fingerprint, read, write
from .graphics import compose, screen_frames
from .timeline import expected

DELIVERY = """Deliver /work/edit.mp4 and /work/edit.srt. Use one H.264 yuv420p 360x640
20 fps CFR stream and one AAC mono 24000 Hz stream, both starting at zero.
All intervals are half-open and measured in frames (1200 samples per frame).
Pick one full take per note in order. Match its title card by meaning. Cut
each phrase exactly on its transcript boundaries. Put one silent frame
between phrases and the specified gap only between takes. Normalize each
phrase to -21 dBFS RMS, peak below -0.5 dBFS. No other audio or padding.
Deliver one verbatim SRT cue per phrase spanning just the speech.
Start the first picture with the first voice. Move each subsequent picture
cut by picture_shift frames relative to its incoming voice (negative is early).
Start each roll at its listed in-frame and add its lift to limited-range Y
without changing chroma. Use hard cuts. Overlay the requested full-frame
cutaway starting at its own in-frame, then resume the underlying roll in
real time. End picture with speech. Do not burn captions into the footage."""


def wav(path, data):
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes(data.astype("<i2").tobytes())


def build_story(folder, story, assets, speech, rng):
    folder.mkdir(parents=True)
    order = list(range(8))
    rng.shuffle(order)
    if len(story["takes"]) != 8 or len(story["screens"]) != 2:
        raise ValueError("Each story needs eight takes and two recordings")
    if len({title for _, title, _ in story["takes"]}) != 8:
        raise ValueError("Use unique roll titles")
    if any(not title or len(title) > 30 for _, title, _ in story["takes"]):
        raise ValueError("Use short nonempty titles")
    plates = [screen_frames(assets / f"{n}.mp4") for n in story["screens"]]
    rolls = {}
    roll_ids = {}
    for i, k in enumerate(order):
        rid = f"roll-{i + 1}"
        roll_ids[k] = rid
        _, title, tag = story["takes"][k]
        lift = rng.choice([0, 12, 20])
        rolls[rid] = {"title": title, "tag": tag, "in": rng.randint(3, 9), "lift": lift}
        compose(folder / f"{rid}.mp4", plates[k % 2], story["title"], title, i, lift)
    rng.shuffle(order)
    tape = []
    cursor = 0
    audio_ids = {}
    takes = {}
    for i, k in enumerate(order):
        aid = f"take-{i + 1}"
        audio_ids[k] = aid
        takes[aid] = []
        phrases = story["takes"][k][0].split("|")
        if len(phrases) != 2:
            raise ValueError("Separate two phrases with |")
        for phrase in phrases:
            pause = rng.randint(6, 16)
            tape.append(np.zeros(pause * SPF))
            cursor += pause
            raw = speech[phrase]
            if raw.dtype != np.int16 or raw.ndim != 1 or len(raw) % SPF or not raw.any():
                raise ValueError("Invalid speech clip")
            end = cursor + len(raw) // SPF
            takes[aid].append({"start": cursor, "end": end, "text": phrase})
            tape.append(raw * rng.uniform(0.37, 0.98))
            cursor = end
    wav(folder / "dialogue.wav", np.concatenate(tape))
    write(folder / "bin.json", {"rolls": rolls, "takes": takes})
    cases = {}
    for variant in range(2):
        ids = story.get("orders", [[0, 2, 3, 5, 6], [1, 2, 4, 5, 6]])[variant]
        if len(ids) != 5 or len(set(ids)) != 5 or len(story["notes"][variant]) != 5:
            raise ValueError("Each client commissions five distinct beats")
        insert = 4 if not variant else 3
        brief = {
            "topic": story["title"],
            "delivery": DELIVERY,
            "notes": story["notes"][variant],
            "gap": [2, 5][variant],
            "picture_shift": [-3, 3][variant],
            "cutaway": {
                "title": story["takes"][insert][1],
                "beat": rng.choice([2, 3, 4]),
                "phrase": 2,
                "frames": rng.choice([10, 12, 14]),
            },
        }
        cases["ab"[variant]] = {
            "brief": brief,
            "key": {
                "pairs": [[audio_ids[k], roll_ids[k]] for k in ids],
                "insert": roll_ids[insert],
            },
        }
    return cases


def build(dest, seed=17, spec=None, only=None):
    spec = spec or BASE / "stories.json"
    assets = spec.parent / "assets"
    stories = read(spec)
    if spec != BASE / "stories.json" and not (
        (spec.parent / "SOURCES.md").is_file() and (spec.parent / "SOURCES.md").read_text().strip()
    ):
        raise ValueError("Private packs need SOURCES.md alongside the spec")
    if only:
        stories = {only: stories[only]}
    dest.mkdir(parents=True, exist_ok=False)
    suite = {"version": 1, "seed": seed, "fps": FPS, "cases": {}, "media": {}}
    with np.load(assets / "speech.npz", allow_pickle=False) as speech:
        for name, story in stories.items():
            if not re.fullmatch("[a-z][a-z0-9-]{0,49}", name):
                raise ValueError("Invalid story name")
            folder = dest / name
            cases = build_story(folder, story, assets, speech, random.Random(f"{seed}/{name}"))

            for suffix, case in cases.items():
                timeline = expected(folder, case)
                if len(timeline.frames) > 400 or timeline.insert.stop > len(timeline.frames):
                    raise ValueError("Edit exceeds delivery bounds")
                suite["cases"][f"{name}-{suffix}"] = {"story": name, **case}
            suite["media"][name] = {p.name: digest(p) for p in sorted(folder.iterdir())}
    suite["id"] = fingerprint(suite)
    write(dest / "suite.json", suite)
    return suite


def verify(root):
    suite = read(root / "suite.json")
    if fingerprint({k: v for k, v in suite.items() if k != "id"}) != suite["id"]:
        raise ValueError("Suite fingerprint mismatch")
    for name, expected_hashes in suite["media"].items():
        files = list((root / name).iterdir())
        if (
            any(p.is_symlink() or not p.is_file() for p in files)
            or {p.name: digest(p) for p in files} != expected_hashes
        ):
            raise ValueError(f"Changed media: {name}")
    return suite
