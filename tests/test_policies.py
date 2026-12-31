import json
import subprocess
import time

import pytest

from veb import driver
from veb.common import read
from veb.report import replay, rescore
from veb.sandbox import InfrastructureError
from veb.study import compare


def test_text_transport_is_separate_from_the_shell(monkeypatch):
    def respond(argv, **opts):
        assert argv[argv.index("--tools") + 1] == ""
        assert "--safe-mode" in argv and "--strict-mcp-config" in argv
        assert "ANTHROPIC_API_KEY" not in opts["env"]
        assert "untrusted" in opts["input"] and "untrusted" not in str(argv)
        return subprocess.CompletedProcess(
            argv,
            0,
            json.dumps(
                {
                    "is_error": False,
                    "num_turns": 1,
                    "modelUsage": {"served-id": {}},
                    "result": '{"done":true}',
                    "total_cost_usd": 0.02,
                    "usage": {
                        "input_tokens": 30,
                        "output_tokens": 10,
                        "cache_read_input_tokens": 2,
                        "cache_creation_input_tokens": 5,
                    },
                }
            ),
        )

    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
    monkeypatch.setattr(subprocess, "run", respond)
    text, counts, name = driver.request(
        {"transport": "claude", "model": "alias"},
        [{"content": "control"}, {"content": "untrusted"}],
        42,
    )
    assert name == "served-id" and counts == {
        "list_usd": 0.02,
        "prompt_tokens": 37,
        "completion_tokens": 10,
    }
    assert json.loads(text)["done"]


def test_timeout_preserves_receipt_and_kit_policy(suite, tmp_path, monkeypatch):
    def auth(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, '{"authMethod":"claude.ai"}')

    monkeypatch.setattr(subprocess, "run", auth)
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: "fixture")
    monkeypatch.setattr(
        driver,
        "request",
        lambda *a: (
            '{"command":"true"}',
            {"list_usd": 0.03, "prompt_tokens": 2, "completion_tokens": 5},
            "served",
        ),
    )

    def expired(*args, kit):
        assert not kit
        raise subprocess.TimeoutExpired("fixture", 1)

    monkeypatch.setattr(driver, "execute", expired)
    (tmp_path / "brief.json").write_text("{}")
    config = {"transport": "claude", "model": "alias"}
    status, log, cost, usage = driver.converse(
        config, tmp_path, suite / "profile", time.monotonic() + 10, False
    )
    assert status is None and "Wall time exceeded" in log
    assert not usage["complete"] and usage["list_usd"] == 0.03 and cost == 0
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess([], 0, '{"authMethod":"apiKey"}'),
    )
    with pytest.raises(InfrastructureError):
        driver.converse(config, tmp_path, suite / "profile", time.monotonic() + 10)


def test_rescore_frozen_exports(suite, oracle, tmp_path):
    root = tmp_path / "rescored"
    new = rescore(suite, oracle, root)
    assert replay(suite, root) == 2
    assert (
        new["trials"]["profile-a"]["seconds"]
        == read(oracle / "run.json")["trials"]["profile-a"]["seconds"]
    )
    delta = compare(oracle, root, "profile-a")
    assert delta["utility_difference"] == 0
    assert "p_first_given_decisive_vote" not in delta
    (root / "profile-a/agent.log").write_text("altered")
    with pytest.raises(ValueError, match="drift"):
        rescore(suite, root, tmp_path / "tampered")
