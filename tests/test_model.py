from pathlib import Path

import numpy as np
import pytest

from training.data import GROUPS, HELD_OUT
from training.fit import experiment, split
from veb.common import read
from veb.fidelity import features, model_card, preference, utility


def test_reserved_footage_never_trains():
    groups = split()
    assert sorted(n for group in groups.values() for n in group) == GROUPS
    assert not set(HELD_OUT) & set(GROUPS)
    assert list(map(len, groups.values())) == [52, 18, 18]


def test_model_reproduces():
    model, report = experiment(Path("training/features.csv"))
    frozen = model_card()
    for k in ("weights", "temperature", "scale"):
        np.testing.assert_allclose(model[k], frozen[k], atol=1e-8)
    assert model["data_sha256"] == frozen["data_sha256"]
    metrics = read(Path("training/metrics.json"))
    assert report["split"] == metrics["split"]
    for k in ("agreement", "ece", "log_loss", "brier", "mae_agreement", "pairs"):
        assert report["test"][k] == pytest.approx(metrics["test"][k])
    assert sum(b["n"] for b in report["test"]["reliability"]) == report["test"]["pairs"]


def test_utility_and_anchor():
    ref = list(np.random.default_rng(7).integers(0, 256, (6, 100, 100), dtype=np.uint8))
    model = model_card()
    assert utility(features(ref, ref), model) == 0
    assert np.min(model["weights"]) >= 0
    good, _ = preference(ref, ref, model)
    bad, _ = preference(ref, ref[::-1], model)
    assert good > 0.5 and good > bad
    with pytest.raises(ValueError):
        features(ref, ref[:-1])
