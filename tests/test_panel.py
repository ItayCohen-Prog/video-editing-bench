"""Arithmetic fixtures only. No synthetic votes in measured results."""

import numpy as np
import pytest

from training.ballots import analysis, margins
from training.tradeoffs import disagreement
from veb.common import BASE, read
from veb.grade import WEIGHTS
from veb.reward import judge


def test_anonymous_ballots_hold_out_both_briefs():
    table = {
        str(k): {
            "story": str(k // 3),
            "stratum": "fixed" if k % 3 else "disagreement",
            "margins": {"learned": 1.0, "unit_sum": -1.0},
            "choices": ["A", "A", "B", "tie"],
        }
        for k in range(18)
    }
    report = analysis(table)
    assert report["raters"] == 4 and report["ties"] == 18
    m = report["models"]["learned"]
    assert m["fixed"]["raw_agreement"] == pytest.approx(2 / 3)
    assert m["disagreement"]["n"] == 18
    assert m["deployment_scale"] == pytest.approx(np.log(2), abs=0.01)
    assert report["models"]["unit_sum"]["deployment_scale"] == 0
    assert m["all"]["held_out"]["brier"] == pytest.approx(2 / 9, abs=1e-5)
    table["0"]["choices"] = ["B"] * 4
    revised = analysis(table)["models"]["learned"]
    assert revised["fold_scales"]["0"] == m["fold_scales"]["0"]
    assert revised["fold_scales"]["1"] != m["fold_scales"]["1"]
    with pytest.raises(ValueError):
        analysis({"0": table["0"]})


def test_disagreement_is_unlabeled_and_score_is_antisymmetric():
    model = read(BASE / "reward.json")

    def candidate(index, value):
        x = {k: [0.0] * len(v["coefficients"]) for k, v in model.items()}
        x["edit"] = [1.0] * 12
        x["edit"][index] = value
        return {"reward": judge(x), "components": dict.fromkeys(WEIGHTS, 1.0)}

    a, b = candidate(0, 0), candidate(8, 0.5)
    decision = disagreement(["one", "two"], {"one": {"grade": a}, "two": {"grade": b}})
    assert decision == ["one", "two"]
    estimates = margins(a, b)
    assert estimates["learned"] > 0 > estimates["unit_residual"]
    assert estimates["checks"] == 0
    assert estimates == {k: -v for k, v in margins(b, a).items()}


def test_packet_verification_and_side_assignment(suite, oracle, tmp_path):
    from training.ballots import collect, record
    from training.tradeoffs import ballot
    from veb.common import digest, write

    a = "profile-a"
    source = oracle / a
    root = tmp_path / "pool"
    root.mkdir()
    ids = ["short", "original"]
    clips = {}
    for uid in ids:
        dest = root / uid
        dest.mkdir()
        (dest / "edit.mp4").write_bytes((source / "edit.mp4").read_bytes())
        text = (source / "edit.srt").read_text()
        (dest / "edit.srt").write_text(text if uid == "original" else text.split("\n\n")[0])
        clips[uid] = {"video": digest(dest / "edit.mp4"), "captions": digest(dest / "edit.srt")}
    spec = {"story": "profile", "case": a, "ids": ids, "stratum": "fixed"}
    write(
        root / "design.json",
        {
            "suite": read(suite / "suite.json")["id"],
            "clips": clips,
            "pairs": {"one": spec, "two": spec},
        },
    )
    path = tmp_path / "packet"
    ballot(suite, root, path, seed=9)
    with pytest.raises(ValueError):
        record(path, "ABT")
    record(path, "AA")
    with pytest.raises(FileExistsError):
        record(path, "BB")
    rows = collect(root, [path], suite)
    assert sorted(row["choices"][0] for row in rows.values()) == ["A", "B"]
    assert rows["one"]["margins"]["learned"] < 0
    with pytest.raises(ValueError, match="repeated"):
        collect(root, [path, path], suite)
    (path / "review/0-0.mp4").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Review media"):
        collect(root, [path], suite)


def test_registered_viewer_study_is_frozen_before_voting():
    from veb.report import evaluator

    folder = BASE.parent / "training"
    study = read(folder / "study.json")
    report = read(folder / "margins.json")
    assert report["judge"] == evaluator()
    signals = report["comparisons"]
    assert len(signals) == len(study["pairs"]) == 18
    assert len({row["story"] for row in signals.values()}) == 6
    assert len({row["case"] for row in signals.values()}) == 12
    assert sum(row["stratum"] == "disagreement" for row in signals.values()) == 6
    for key, row in signals.items():
        assert row["choices"] == [] and row["conflict"]
        assert all(row[k] == value for k, value in study["pairs"][key].items())
        assert row["media"] == [study["media"][uid] for uid in row["ids"]]
    deltas = [row["margins"] for row in signals.values()]
    assert sum(x["learned"] * x["unit_residual"] < 0 for x in deltas) == 7
