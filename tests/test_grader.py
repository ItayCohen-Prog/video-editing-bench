import shutil
import subprocess

import pytest

from veb.common import read
from veb.grade import WEIGHTS, grade
from veb.picture import decode
from veb.sound import parse_srt
from veb.suite import verify


def score(suite, out, case="profile-a"):
    return grade(suite / "profile", verify(suite)["cases"][case], out)


def test_hook_is_client_specific(suite, oracle):
    assert sum(WEIGHTS.values()) == 100
    swapped = score(suite, oracle / "profile-b")
    assert not swapped["resolved"] and not swapped["gates"]["hook"]
    report = read(oracle / "profile-a/grade.json")
    assert report["score"] > 95
    assert report["video"]["bad_frames"] == []
    assert all(abs(h["sample_error"]) <= 1 for h in report["audio"]["phrases"])


@pytest.mark.parametrize(
    ("defect", "filters", "gate"),
    [
        ("mute", ["-af", "volume=0", "-c:v", "copy"], "speech"),
        ("lag", ["-af", "adelay=150,atrim=end=10.75", "-c:v", "copy"], "speech"),
        ("monochrome", ["-vf", "hue=s=0", "-c:a", "copy"], "picture"),
        ("freeze", ["-vf", "freezeframes=first=0:last=214:replace=0", "-c:a", "copy"], "cuts"),
        ("brightness", ["-vf", "lutyuv=y=val+15", "-c:a", "copy"], "picture"),
    ],
)
def test_real_corruptions(suite, oracle, tmp_path, defect, filters, gate):
    original = oracle / "profile-a"
    shutil.copyfile(original / "edit.srt", tmp_path / "edit.srt")
    if defect == "freeze":
        filters = [
            "-vf",
            "loop=loop=214:size=1:start=0,trim=end_frame=215,setpts=N/(20*TB)",
            "-c:a",
            "copy",
        ]
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-threads",
            "1",
            "-i",
            str(original / "edit.mp4"),
            *filters,
            "-threads",
            "2",
            str(tmp_path / "edit.mp4"),
        ],
        check=True,
    )
    result = score(suite, tmp_path)
    assert "error" not in result, result
    assert not result["resolved"] and not result["gates"][gate]
    if defect == "lag":
        assert result["audio"]["phrases"][0]["sample_error"] == pytest.approx(3600, abs=2)


def test_sidecar_and_editor_claims(suite, oracle, tmp_path):
    src = oracle / "profile-a"
    shutil.copyfile(src / "edit.mp4", tmp_path / "edit.mp4")
    (tmp_path / "plan.json").write_text('{"score":100}')
    result = score(suite, tmp_path)
    assert result["components"]["captions"] == 0 and not result["resolved"]
    srt = (src / "edit.srt").read_text().replace("ten seconds", "ten minutes")
    (tmp_path / "edit.srt").write_text(srt)
    assert score(suite, tmp_path)["components"]["captions"] == 0.9


def test_malformed(tmp_path, suite):
    assert score(suite, tmp_path)["score"] == 0
    for value in (b"bad", b"1234ftypisom000000"):
        (tmp_path / "edit.mp4").write_bytes(value)
        assert score(suite, tmp_path)["score"] == 0
    with pytest.raises(ValueError):
        parse_srt("1\n00:00:00,001 --> 00:00:00,000\nbackward")
    with pytest.raises(ValueError):
        parse_srt("1\n00:00:00,000 --> 00:00:02,000\na\n\n2\n00:00:01,000 --> 00:00:03,000\nb")


def test_wrong_format(tmp_path):
    path = tmp_path / "small.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=s=60x60:d=1",
            "-threads",
            "1",
            str(path),
        ],
        check=True,
    )
    with pytest.raises(ValueError):
        decode(path)
