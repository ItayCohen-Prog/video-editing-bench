"""Bounded MP4 decoding and frame-level source conformance checks."""

from io import BytesIO

import av
import numpy as np

from .common import FPS, RATE
from .fidelity import model_card, preference


def decode(path):
    if not 0 < path.stat().st_size <= 32 * 1024**2:
        raise ValueError("Empty or oversized video")
    raw = path.read_bytes()
    if raw[4:8] != b"ftyp" or raw[8:12] == b"qt  ":
        raise ValueError("Expected an MP4")
    frames = []
    audio = []
    count = 0
    with av.open(
        BytesIO(raw), format="mov", options={"enable_drefs": "0", "use_absolute_path": "0"}
    ) as c:
        if len(c.streams) != 2 or len(c.streams.video) != 1 or len(c.streams.audio) != 1:
            raise ValueError("Expected exactly one video and one audio stream")
        v = c.streams.video[0]
        a = c.streams.audio[0]
        v.codec_context.thread_count = 2
        if (
            v.codec_context.name != "h264"
            or (v.codec_context.width, v.codec_context.height) != (360, 640)
            or a.codec_context.name != "aac"
            or a.codec_context.rate != RATE
            or a.codec_context.channels != 1
            or (v.sample_aspect_ratio and v.sample_aspect_ratio != 1)
        ):
            raise ValueError("Invalid codec, raster or audio layout")
        for f in c.decode():
            if isinstance(f, av.VideoFrame):
                if (
                    len(frames) >= 400
                    or (f.width, f.height) != (360, 640)
                    or f.format.name != "yuv420p"
                    or f.rotation
                    or f.pts is None
                    or abs(f.time * FPS - len(frames)) > 0.02
                ):
                    raise ValueError("Invalid video format or timestamps")
                frames.append(f.to_ndarray())
            else:
                if (
                    count >= 20 * RATE
                    or f.pts is None
                    or abs(f.time * RATE - count) > 1
                    or f.sample_rate != RATE
                    or f.format.name != "fltp"
                    or len(f.layout.channels) != 1
                ):
                    raise ValueError("Invalid audio format or timestamps")
                audio.append(f.to_ndarray()[0])
                count += f.samples
        if not frames or not audio or abs(count - len(frames) * RATE / FPS) > 1024:
            raise ValueError("Missing or unequal streams")
        if v.duration is None or abs(float(v.duration * v.time_base) * FPS - len(frames)) > 0.1:
            raise ValueError("Invalid final frame duration")
    pcm = np.concatenate(audio).astype(float)
    if not np.isfinite(pcm).all():
        raise ValueError("Nonfinite samples")
    return frames, pcm


def reference(folder, timeline):
    needed = {}
    for name, i in timeline.frames:
        needed.setdefault(name, set()).add(i)
    lookup = {}
    for name, indices in needed.items():
        with av.open(str(folder / f"{name}.mp4")) as c:
            c.streams.video[0].codec_context.thread_count = 1
            for i, frame in enumerate(c.decode(video=0)):
                if i in indices:
                    yuv = frame.to_ndarray()
                    yuv[:640] = np.minimum(
                        255, yuv[:640].astype(np.int16) + timeline.rolls[name]["lift"]
                    )
                    lookup[name, i] = yuv
                if i >= max(indices):
                    break
    return [lookup[key] for key in timeline.frames]


def inspect_picture(frames, folder, timeline):
    refs = reference(folder, timeline)
    ok = np.zeros(len(refs), bool)
    color = np.zeros(len(refs), bool)
    motion = np.zeros(len(refs), bool)
    for i, (a, b) in enumerate(zip(refs, frames, strict=False)):
        delta = a.astype(np.int16) - b
        # Check title, insert footage, and moving footer separately. A copied
        # banner must not buy credit for a missing screen recording.
        err = abs(delta)
        ok[i] = all(zone.mean() < 5 for zone in (err[:170], err[170:492], err[492:640]))
        color[i] = abs(delta[:640].mean()) < 3 and err[640:].mean() < 3
        motion[i] = err[525:615].mean() < 3
    cuts = [i for i in range(1, len(refs)) if timeline.frames[i - 1][0] != timeline.frames[i][0]]
    exact = [bool(ok[i - 1 : i + 1].all()) for i in cuts]
    # Reward only aligned pictures. Use a fixed, uniform temporal grid with
    # the same reference coordinates as the deterministic verifier.
    idx = [i for i in range(0, min(len(refs), len(frames)), 5) if ok[i]]
    fidelity = 0.0
    vector = None
    if len(idx) >= 2:
        win, vector = preference(
            [refs[i][:640] for i in idx], [frames[i][:640] for i in idx], model_card()
        )
        fidelity = win * float(ok.mean())
    return {
        "coverage": float(ok.mean()),
        "cuts": sum(exact) / len(cuts),
        "cutaway": float(ok[timeline.insert.start : timeline.insert.stop].mean()),
        "color": float((ok & color).mean()),
        "motion": float((motion & ok).mean()),
        "fidelity": fidelity,
    }, {
        "cuts": cuts,
        "exact": exact,
        "bad_frames": np.flatnonzero(~ok).tolist(),
        "features": vector,
        "decoded": len(frames),
        "expected": len(refs),
        "hook": bool(ok[:12].all()),
    }
