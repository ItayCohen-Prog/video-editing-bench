"""Behavior, data separation, calibration and deterministic CPU refits."""

import numpy as np
import pytest

from training import joint, panels
from veb.common import BASE, fingerprint, read, write
from veb.editorial import EDIT
from veb.grade import grade
from veb.ranking import calibrate, folds
from veb.report import evaluator
from veb.study import calibrate as ballot_calibration
from veb.suite import verify


def test_source_disjoint_and_exchangeable():
    groups = np.repeat(np.arange(12), 5)
    data = np.random.default_rng(45).normal(size=(60, 4))
    y = np.array(data[:, 0] + data[:, 1] > 0.2, dtype=float)
    for mask in folds(groups):
        assert not set(groups[mask]) & set(groups[~mask])
    w, scale = calibrate(data, y, groups)
    w2, scale2 = calibrate(-data, 1 - y, groups)
    assert scale == scale2
    assert np.allclose(w, w2)


def test_panel_refits_and_human_ablation():
    saved = read(BASE / "panels.json")
    metrics = read(panels.ROOT / "panels.json")
    for key, refit in (
        ("adverts", panels.adverts),
        ("story", panels.story),
        ("sync", panels.sync),
        ("visual", panels.visual),
    ):
        block, stats = refit()
        assert np.allclose(saved[key]["coefficients"], block["coefficients"], atol=1e-8)
        assert block["factor"] == saved[key]["factor"]
        for baseline, m in stats["models"].items():
            for measure in ("agreement", "brier", "log_loss", "ece"):
                assert m[measure] == pytest.approx(metrics[key]["models"][baseline][measure])
    sync = metrics["sync"]["models"]
    assert sync["full"]["log_loss"] < sync["magnitude"]["log_loss"]
    assert metrics["visual"]["votes"] == 27082
    assert metrics["visual"]["groups"] == 79
    assert metrics["story"]["sources"] == 60


def test_joint_ablations_and_frozen_interventions():
    model, metrics = joint.fit(read(BASE / "panels.json"))
    card = read(BASE / "reward.json")
    assert set(model) == set(card) == {"sync", "edit", "visual", "story"}
    assert np.allclose(card["edit"]["coefficients"], model["edit"]["coefficients"])
    assert len(EDIT) == 12 and all(w > 0 for w in model["edit"]["coefficients"])
    assert metrics == read(joint.ROOT / "joint.json")
    assert metrics["train_pairs"] == 576
    assert metrics["test"]["pairs"] == 432
    assert metrics["challenge"]["pairs"] == 192
    for split in ("test", "challenge"):
        m = metrics[split]["agreement"]
        assert m["full"] > m["edge_only"]
        assert m["full"] > m["coverage"]


def test_caption_effect_independent_of_identical_pixels(suite, oracle, tmp_path):
    src = oracle / "profile-a"
    (tmp_path / "edit.mp4").write_bytes((src / "edit.mp4").read_bytes())
    path = tmp_path / "edit.srt"
    path.write_text((src / "edit.srt").read_text().replace("ten seconds", "eighty minutes"))
    original = read(src / "grade.json")
    case = verify(suite)["cases"]["profile-a"]
    wrong = grade(suite / "profile", case, tmp_path)
    assert original["components"]["fidelity"] == wrong["components"]["fidelity"]
    assert original["reward"]["utility"] > wrong["reward"]["utility"]
    assert original["reward"]["measurements"]["shots"] == wrong["reward"]["measurements"]["shots"]


def test_returned_ballots_by_story(tmp_path):
    # Generated votes exercise arithmetic only and never enter release weights.
    folders = []
    for i in range(3):
        p = tmp_path / str(i)
        p.mkdir()
        order = [1, 0] if i == 1 else [0, 1]
        key = {
            str(j): {
                "name": f"clip{j}",
                "story": f"film{j // 2}",
                "scores": [80, 60],
                "utility": [1, 0],
                "order": order,
                "judge": evaluator(),
            }
            for j in range(12)
        }
        key["0"]["order"] = [0, 1] if i == 0 else [1, 0]
        token = fingerprint(["fixture", key])
        write(p / "key.json", {"mapping": key, "study": "fixture", "token": token})
        votes = ["AB"[item["order"].index(int(i == 2))] for item in key.values()]
        write(p / "votes.json", {"token": token, "votes": votes})
        folders.append(p)
    result = ballot_calibration(folders)
    assert result["scale"] == pytest.approx(np.log(2), abs=0.01)
    assert result["human"]["editorial_only_agreement"] == pytest.approx(2 / 3)
    assert result["out_of_fold"]["log_loss"] < result["uncalibrated"]["log_loss"]
    with pytest.raises(ValueError):
        ballot_calibration([*folders, folders[0]])


def test_disjoint_fault_contrasts_and_matched_norm_ablation():
    from training import contrast

    table = read(joint.ROOT / "test.json")
    for submissions in table.values():
        pairs = list(contrast.comparisons(submissions))
        assert len(set(pairs)) == 120
        assert all(single not in double.split("+") and "+" in double for single, double in pairs)
    stats = contrast.evaluate(table, read(joint.ROOT / "checks.json"), read(BASE / "reward.json"))
    assert stats == read(joint.ROOT / "contrast.json")
    assert stats["all"]["pairs"] == 1440
    assert stats["conflicts"]["pairs"] > 1200
    for subset in stats.values():
        models = subset["models"]
        for comparator in ("unit_sum", "unit_residual", "matched_norm", "edge_loss", "checks"):
            assert models["learned"]["agreement"] > models[comparator]["agreement"]


def test_transfer_keeps_sources_and_faults_disjoint_from_fit():
    from training import contrast, transfer

    train = read(joint.ROOT / "development.json")
    reserve = read(joint.ROOT / "transfer.json")
    familiar = read(joint.ROOT / "test.json")
    sources = {k.rsplit("-", 1)[0] for k in reserve}
    assert len(sources) == 6 and sources.isdisjoint(k.rsplit("-", 1)[0] for k in train | familiar)
    assert not {k for table in train.values() for k in table}.intersection(transfer.FAULTS)
    for table in reserve.values():
        assert len(table) == 17
        assert set(transfer.FAULTS) == {k for k in table if k != "control" and "+" not in k}
        assert len({tuple(v["media"]) for v in table.values()}) == 17
        assert len(list(contrast.comparisons(table))) == 48
    report = contrast.evaluate(reserve, reserve, read(BASE / "reward.json"))
    report["challenge"] = contrast.sensitivity(
        read(joint.ROOT / "challenge.json"), contrast.Neighbors(train)
    )
    assert report == read(joint.ROOT / "generalization.json")
    assert report["all"]["pairs"] == 576
    assert report["challenge"]["knn1"] == pytest.approx(0.69270833)
    with pytest.raises(ValueError, match="overlaps"):
        contrast.evaluate(train, train, read(BASE / "reward.json"))
