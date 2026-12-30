"""Issue texts of the steps: every placeholder resolves and every task ends with a pull request."""

import re
from typing import Any

import pytest

from scripts.create_tasks import COURSE, create, load, render, slug

STEPS = [p.name.removeprefix("step-").replace("-", ".") for p in sorted(COURSE.glob("step-*"))]


class FakeGitHub:
    """Remembers issues like GitHub does; numbers start after existing pull requests."""

    def __init__(self, is_template: bool = False, epics: list | None = None) -> None:
        self.info = {"is_template": is_template}
        self.epics = epics or []
        self.issues: dict[int, dict[str, Any]] = {}
        self.sub_issues: list[int] = []

    def call(self, method: str, path: str = "", data: dict | None = None) -> Any:
        if method == "GET":
            if path.startswith("/issues?state=all"):
                return list(self.issues.values()) if path.endswith("&page=1") else []
            return self.epics if path else self.info
        if path == "/issues":
            number = len(self.issues) + 5
            self.issues[number] = {"number": number, "id": number * 100, **data}
            return self.issues[number]
        if path.endswith("/sub_issues"):
            self.sub_issues.append(data["sub_issue_id"])
        elif method == "PATCH":
            self.issues[int(path.rsplit("/", 1)[1])].update(data)
        return {}


@pytest.mark.parametrize("step", STEPS)
def test_step_is_created_without_unresolved_placeholders(step: str) -> None:
    github = FakeGitHub()
    epic_number = create(github, "student/my-course", step)
    _, tasks = load(step)
    assert len(github.issues) == len(tasks) + 1
    assert len(github.sub_issues) == len(tasks)
    for issue in github.issues.values():
        assert "{{" not in issue["body"]
        assert f"step-{slug(step)}" in issue["labels"]
    assert "https://github.com/student/my-course/blob/main/" in github.issues[epic_number]["body"]


@pytest.mark.parametrize("step", STEPS)
def test_every_task_ends_with_a_pull_request(step: str) -> None:
    epic, tasks = load(step)
    for number, task in enumerate(tasks, start=1):
        assert f"`step-{slug(step)}-{number:02d}` у `main`" in task.body
        assert f"Closes {{{{task:{number}}}}}" in task.body
        assert f"| {number} | {{{{task:{number}}}}} |" in epic.body


@pytest.mark.parametrize("step", STEPS)
def test_story_points_add_up(step: str) -> None:
    epic, tasks = load(step)
    points = [int(re.search(r"sp-(\d)", " ".join(task.labels))[1]) for task in tasks]
    assert f"**{sum(points)} сторіпоінт" in epic.body
    for task, value in zip(tasks, points, strict=True):
        assert f"**{value} сторіпоінт" in task.body


def test_links_lead_to_existing_files() -> None:
    root = COURSE.parents[1]
    for path in COURSE.rglob("*.md"):
        for link in re.findall(r"\{\{repo\}\}/blob/main/([^)#]+)", path.read_text("utf-8")):
            assert (root / link).exists(), f"{path.name}: {link}"


@pytest.mark.parametrize(
    "github", [FakeGitHub(is_template=True), FakeGitHub(epics=[{"number": 1}])]
)
def test_refuses_template_and_second_run(github: FakeGitHub) -> None:
    with pytest.raises(SystemExit):
        create(github, "student/my-course", 2)
    assert github.issues == {}


def test_rerun_after_a_failure_creates_no_copies() -> None:
    class Flaky(FakeGitHub):
        fail = True

        def call(self, method: str, path: str = "", data: dict | None = None) -> Any:
            if self.fail and method == "PATCH" and len(self.issues) > 3:
                self.fail = False
                raise ConnectionError("network is down")
            return super().call(method, path, data)

    github = Flaky()
    with pytest.raises(ConnectionError):
        create(github, "student/my-course", 2)
    create(github, "student/my-course", 2)

    _, tasks = load(2)
    assert len(github.issues) == len(tasks) + 1
    assert all("body" in issue for issue in github.issues.values())


def test_slug() -> None:
    assert [slug(2), slug("2"), slug("2.0"), slug(12)] == ["02", "02", "02-0", "12"]


def test_workflow_offers_every_step() -> None:
    workflow = (COURSE.parent / "workflows" / "create-step-tasks.yml").read_text("utf-8")
    options = re.search(r"options: \[(.*)\]", workflow)[1]
    assert sorted(slug(o) for o in re.findall(r'"([\d.]+)"', options)) == sorted(
        slug(step) for step in STEPS
    )


def test_render_numbers() -> None:
    text = render("{{epic}} {{task:2}} {{repo_name}}", "student/my-course", 1, [2, 3])
    assert text == "#1 #3 my-course"
