"""The starter versions of the steps must stay in step with the code."""

import ast

import pytest

from scripts.start_step import ROOT, STEPS, blank

FILES = [(step, path) for step, files in STEPS.items() for path in files]


@pytest.mark.parametrize(("step", "path"), FILES)
def test_starter_applies_to_current_code(step: str, path: str) -> None:
    source = (ROOT / path).read_text(encoding="utf-8")
    ast.parse(blank(source, STEPS[step][path]))  # every function exists, result is valid Python


def test_blank_keeps_signature_and_neighbours() -> None:
    source = 'def a(x: int) -> int:\n    """Doc."""\n    return x\n\n\ndef b():\n    return 2\n'
    assert (
        blank(source, {"a": "pass"})
        == "def a(x: int) -> int:\n    pass\n\n\ndef b():\n    return 2\n"
    )


def test_blank_reports_renamed_function() -> None:
    with pytest.raises(KeyError, match="gone"):
        blank("def a():\n    pass\n", {"gone": "pass"})
