import shutil
from pathlib import Path

import numpy as np
import pytest

from training.pack import prepare
from veb.common import read, write
from veb.suite import build, verify, wav


def test_pack_fresh_rushes(tmp_path):
    public = Path("veb")
    story = read(public / "stories.json")["mesh"]
    spec = tmp_path / "stories.json"
    write(spec, {"fresh": story})
    with pytest.raises(ValueError, match="SOURCES"):
        build(tmp_path / "not-built", spec=spec)
    (tmp_path / "SOURCES.md").write_text(
        "Test fixture using public CC BY 2.0 plates and synthetic clips."
    )
    (tmp_path / "screen").mkdir()
    (tmp_path / "voice").mkdir()
    for n in story["screens"]:
        shutil.copyfile(public / f"assets/{n}.mp4", tmp_path / f"screen/{n}.mp4")
    with np.load(public / "assets/speech.npz") as clips:
        for i, (text, _, _) in enumerate(story["takes"], 1):
            for j, phrase in enumerate(text.split("|"), 1):
                wav(tmp_path / f"voice/fresh-{i}-{j}.wav", clips[phrase])
    prepare(tmp_path)
    root = tmp_path / "secure"
    built = build(root, 42, spec)
    assert verify(root) == built
    assert set(built["cases"]) == {"fresh-a", "fresh-b"}
    assert not (root / "fresh/stories.json").exists()
