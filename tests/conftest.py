import pytest

from veb.report import run
from veb.suite import build


@pytest.fixture(scope="session")
def suite(tmp_path_factory):
    root = tmp_path_factory.mktemp("production") / "suite"
    build(root, only="profile")
    return root


@pytest.fixture(scope="session")
def oracle(suite, tmp_path_factory):
    dest = tmp_path_factory.mktemp("reference") / "renders"
    report = run(suite, dest, "oracle", 40)
    for name, trial in report["trials"].items():
        folder = dest / name
        if not trial["resolved"]:
            pytest.fail(
                f"{name} failed with exit {trial['exit']}\n"
                f"{(folder / 'agent.log').read_text()}\n"
                f"{(folder / 'grade.json').read_text()}"
            )
    return dest
