"""Step 4: the reference tests pass on our code and notice every deliberate mistake in it."""

import ast
import os
from pathlib import Path

import pytest

from scripts.check_tests import PACKAGE, ROOT, SUITES, check, run_tests

SRC = ROOT / "src"
SOLUTIONS = ROOT / "docs" / "step-04-testing" / "solutions"
only_in_ci = pytest.mark.skipif("CI" not in os.environ, reason="slow: runs in CI or with CI=1")


def test_reference_tests_pass() -> None:
    code, output = run_tests(SRC, SOLUTIONS)
    assert code == 0, output


@pytest.mark.parametrize("name", SUITES)
def test_mutants_are_valid_python(name: str) -> None:
    for mutant in SUITES[name].mutants:
        source = (SRC / PACKAGE / mutant.path).read_text(encoding="utf-8")
        broken = mutant.apply(source)
        if broken is not None:  # None: the student has changed this function
            assert broken != source, mutant.label
            ast.parse(broken)


@only_in_ci
@pytest.mark.parametrize("name", SUITES)
def test_reference_tests_catch_every_mutant(name: str) -> None:
    suite = SUITES[name]
    verdicts = {m.label: v for m, v in check(suite, SOLUTIONS / Path(suite.tests).name)}
    assert "missed" not in verdicts.values(), verdicts
    assert "caught" in verdicts.values()


@only_in_ci
def test_weak_tests_are_reported(tmp_path: Path) -> None:
    weak = tmp_path / "test_weak.py"
    weak.write_text("def test_nothing():\n    assert True\n", encoding="utf-8")
    assert {verdict for _, verdict in check(SUITES["vat"], weak)} == {"missed"}
