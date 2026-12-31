import json
import shutil

import pytest

from veb import driver
from veb.common import read
from veb.report import board, replay, run, summary
from veb.rescue import rescue
from veb.sandbox import attempt
from veb.suite import verify


def test_integrity(suite, oracle, tmp_path):
    assert replay(suite, oracle) == 2
    altered = tmp_path / "altered"
    shutil.copytree(oracle, altered)
    (altered / "profile-b/edit.srt").write_text("tamper")
    with pytest.raises(ValueError, match="drift"):
        replay(suite, altered)
    clone = tmp_path / "pack"
    shutil.copytree(suite, clone)
    (clone / "profile/extra").touch()
    with pytest.raises(ValueError, match="Changed media"):
        verify(clone)


def test_rescue_and_baselines(suite, tmp_path):
    broken = tmp_path / "broken"
    pack = rescue(suite, broken)
    oracle = run(broken, tmp_path / "answer", "oracle", 30)
    assert summary(oracle)["both"] == 1
    smart = run(broken, tmp_path / "smart", "signal", 30)
    simple = run(broken, tmp_path / "simple", "matching", 30)
    assert summary(smart)["quality"] > summary(simple)["quality"]
    for name, case in pack["cases"].items():
        assert read(tmp_path / "smart" / name / "plan.json")["repair"] == case["key"]["repair"]
    assert "signal" in board([smart, simple])
    with pytest.raises(ValueError):
        board([smart, {**simple, "kit": None}])
    with pytest.raises(ValueError):
        summary({**simple, "trials": {}})


def test_no_host_leaks_or_links(suite, tmp_path, monkeypatch):
    monkeypatch.setenv("VEB_API_KEY", "topsecret")
    agent = tmp_path / "agent"
    agent.mkdir()
    (agent / "run.sh").write_text("""set -eu
test ! -e /answer.json
test ! -e /kit/render.py
test ! -e /input/../suite.json
test ! -e /input/../profile
test ! -e /home
test -z "${VEB_API_KEY:-}"
test -r /input/dialogue.wav
test ! -w /input/bin.json
test "$(ls /sys/class/net 2>/dev/null || true)" = ""
python3 -c 'import socket; assert [n for i,n in socket.if_nameindex()]==["lo"]'
ln -s /input/dialogue.wav edit.mp4
mkfifo edit.srt
echo passed
""")
    case = verify(suite)["cases"]["profile-a"]
    dest = tmp_path / "out"
    trial = attempt(suite / "profile", case, dest, "script", 10, agent=agent, kit=False)
    assert trial["status"] == "ok", (dest / "agent.log").read_text()
    assert not (dest / "edit.mp4").is_symlink() and not (dest / "edit.srt").exists()
    (agent / "run.sh").write_text("sleep 10")
    row = attempt(suite / "profile", case, tmp_path / "timeout", "script", 0.15, agent=agent)
    assert row["status"] == "timeout"


def test_chat_shell_roundtrip(suite, tmp_path, monkeypatch):
    turns = iter(
        [
            {"command": "cat /input/brief.json > brief && echo found"},
            {"command": "test -s brief && echo persisted"},
            {"done": True},
        ]
    )

    def respond(config, messages, timeout):
        if len(messages) == 6:
            assert "persisted" in messages[-1]["content"]
        return json.dumps(next(turns)), {"prompt_tokens": 30, "completion_tokens": 10}, "stub"

    monkeypatch.setattr(driver, "request", respond)
    cfg = {"model": "stub", "usd_per_million": {"prompt_tokens": 1, "completion_tokens": 3}}
    trial = attempt(
        suite / "profile",
        verify(suite)["cases"]["profile-a"],
        tmp_path / "chat",
        "chat",
        30,
        driver=cfg,
    )
    assert trial["status"] == "ok" and trial["cost_usd"] == pytest.approx(0.00018)
    assert trial["usage"]["served"] == ["stub"]


def test_blind_packet_scoring_with_fixture_votes(suite, oracle, tmp_path):
    from pathlib import Path

    from veb.common import write
    from veb.study import agreement, packet

    other = tmp_path / "external"
    report = run(suite, other, "external", 40, agent=Path("examples/shell"))
    assert all(t["status"] == "ok" and len(t["artifacts"]) == 2 for t in report["trials"].values())
    packets = []
    for seed in range(2):
        dest = tmp_path / f"rater-{seed}"
        packets.append(dest)
        assert packet(suite, oracle, other, dest, seed) == 2
        assert not (dest / "review/key.json").exists()
        html = (dest / "review/index.html").read_text()
        assert "/*PAYLOAD*/" not in html and "oracle" not in html
        key = read(dest / "key.json")
        votes = ["AB"[item["order"].index(0)] for item in key["mapping"].values()]
        write(dest / "votes.json", {"token": key["token"], "votes": votes})
    result = agreement(packets)
    assert result["decisive_comparisons"] == 4
    assert result["score_agreement"] == result["pairwise_rater_agreement_including_ties"] == 1
    write(dest / "votes.json", {"token": "wrong", "votes": []})
    with pytest.raises(ValueError, match="mismatch"):
        agreement(packets)
