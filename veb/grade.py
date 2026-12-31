"""Score only the MP4 and SRT. Preserve component evidence for every decision."""

import av

from .editorial import measure
from .picture import decode, inspect_picture, reference
from .reward import judge
from .sound import captions, inspect_sound
from .timeline import expected

WEIGHTS = {
    "duration": 5,
    "dialogue": 12,
    "sync": 12,
    "mix": 5,
    "captions": 12,
    "coverage": 11,
    "cuts": 8,
    "cutaway": 5,
    "color": 4,
    "motion": 4,
    "fidelity": 2,
    "editorial": 20,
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
    refs = reference(folder, timeline)
    visual, video = inspect_picture(frames, refs, timeline)
    sound, audio = inspect_sound(pcm, timeline)
    text, srt = captions(submission / "edit.srt", timeline)
    duration = max(0.0, 1 - abs(len(frames) - len(timeline.frames)) / 10)
    reward = judge(measure(refs, frames, timeline, audio, submission / "edit.srt"))
    scores = {
        "duration": duration,
        **visual,
        **sound,
        "captions": text,
        "editorial": reward["score"],
    }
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
        "reward": reward,
        "audio": audio,
        "srt": srt,
    }
