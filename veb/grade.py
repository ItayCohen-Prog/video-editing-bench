"""Score only the MP4 and SRT. Preserve component evidence for every decision."""

import av

from .picture import decode, inspect_picture
from .sound import captions, inspect_sound
from .timeline import expected

WEIGHTS = {
    "duration": 5,
    "dialogue": 15,
    "sync": 15,
    "mix": 5,
    "captions": 15,
    "coverage": 14,
    "cuts": 8,
    "cutaway": 5,
    "color": 4,
    "motion": 4,
    "fidelity": 10,
}


def failure(reason):
    return {
        "score": 0.0,
        "resolved": False,
        "error": reason,
        "components": dict.fromkeys(WEIGHTS, 0.0),
    }


def grade(folder, case, submission):
    timeline = expected(folder, case)
    try:
        frames, pcm = decode(submission / "edit.mp4")
    except (av.error.FFmpegError, OSError, ValueError, OverflowError) as exc:
        return failure(str(exc) if isinstance(exc, ValueError) else "Missing or undecodable output")
    visual, video = inspect_picture(frames, folder, timeline)
    sound, audio = inspect_sound(pcm, timeline)
    text, srt = captions(submission / "edit.srt", timeline)
    duration = max(0.0, 1 - abs(len(frames) - len(timeline.frames)) / 10)
    scores = {"duration": duration, **visual, **sound, "captions": text}
    score = sum(scores[k] * w for k, w in WEIGHTS.items())
    gates = {
        "hook": video["hook"] and all(p["aligned"] for p in audio["phrases"][:2]),
        "length": duration == 1,
        "speech": scores["sync"] == scores["mix"] == 1,
        "subtitles": text == 1,
        "cuts": scores["cuts"] == scores["cutaway"] == 1,
        "picture": min(scores[k] for k in ("coverage", "motion", "color")) >= 0.98,
        "fidelity": scores["fidelity"] >= 0.5,
    }
    return {
        "score": round(score, 3),
        "resolved": all(gates.values()),
        "gates": gates,
        "components": scores,
        "video": video,
        "audio": audio,
        "srt": srt,
    }
