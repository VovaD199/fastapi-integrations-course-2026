"""Create the epic and tasks of a course step as GitHub issues in the student's repository.

GitHub does not copy issues into a repository created from a template, so their texts live in
`.github/course/step-NN/`. The "Create step tasks" workflow runs this script:

    python scripts/create_tasks.py 2      # or 2.0

Standard library only: the workflow does not install the project.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

COURSE = Path(__file__).resolve().parents[1] / ".github" / "course"

LABELS = {
    "epic": ("5319e7", "Епік: один крок курсу"),
    "task": ("1d76db", "Таска для студента"),
    "sp-1": ("ededed", "1 сторіпоінт"),
    "sp-2": ("d4c5f9", "2 сторіпоінти"),
    "sp-3": ("c2a5f0", "3 сторіпоінти"),
    "sp-5": ("a37be0", "5 сторіпоінтів"),
}
STEP_COLOR = "0e8a16"


@dataclass(frozen=True)
class IssueText:
    title: str
    labels: list[str]
    body: str


def parse(text: str) -> IssueText:
    head, _, body = text.partition("\n---\n")
    fields = dict(line.split(": ", 1) for line in head.splitlines())
    return IssueText(fields["title"], fields["labels"].split(", "), body)


def slug(step: int | str) -> str:
    """Suffix of folders, labels and branches: 2 -> "02", "2.0" -> "02-0"."""
    major, _, minor = str(step).partition(".")
    return f"{int(major):02d}" + (f"-{minor}" if minor else "")


def load(step: int | str, course: Path = COURSE) -> tuple[IssueText, list[IssueText]]:
    folder = course / f"step-{slug(step)}"
    tasks = [parse(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("[0-9][0-9].md"))]
    return parse((folder / "epic.md").read_text(encoding="utf-8")), tasks


def render(body: str, repo: str, epic: int, tasks: list[int]) -> str:
    """Fill in links and issue numbers, which are known only in the target repository."""
    body = body.replace("{{repo}}", f"https://github.com/{repo}")
    body = body.replace("{{repo_name}}", repo.split("/")[1]).replace("{{epic}}", f"#{epic}")
    return re.sub(r"\{\{task:(\d+)\}\}", lambda m: f"#{tasks[int(m[1]) - 1]}", body)


class GitHub:
    def __init__(self, repo: str, token: str, api: str) -> None:
        self.base = f"{api}/repos/{repo}"
        self.token = token

    def call(self, method: str, path: str = "", data: dict[str, Any] | None = None) -> Any:
        request = urllib.request.Request(
            self.base + path,
            method=method,
            data=None if data is None else json.dumps(data).encode(),
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read() or b"null")


def ensure_label(github: GitHub, name: str) -> None:
    color, description = LABELS.get(name, (STEP_COLOR, f"Крок {name.removeprefix('step-')}"))
    try:
        github.call("POST", "/labels", {"name": name, "color": color, "description": description})
    except urllib.error.HTTPError as exc:
        if exc.code != 422:  # 422: the label already exists
            raise


def existing_issues(github: GitHub) -> dict[str, dict[str, Any]]:
    """All issues of the repository by title, so that a second run reuses them."""
    found: dict[str, dict[str, Any]] = {}
    page = 1
    while batch := github.call("GET", f"/issues?state=all&per_page=100&page={page}"):
        for issue in batch:
            if "pull_request" not in issue:
                found.setdefault(issue["title"], issue)
        page += 1
    return found


def create(github: GitHub, repo: str, step: int | str) -> int:
    """Create all issues of the step and return the number of the epic."""
    if github.call("GET").get("is_template"):
        sys.exit("Це шаблон курсу. Створіть із нього власний репозиторій: Use this template.")
    if github.call("GET", f"/issues?labels=epic,step-{slug(step)}&state=all"):
        sys.exit(f"Епік кроку {step} уже є в цьому репозиторії, другий не створюю.")

    epic, tasks = load(step)
    for name in dict.fromkeys(name for issue in [epic, *tasks] for name in issue.labels):
        ensure_label(github, name)

    # Texts refer to each other, so first reserve all numbers, then write the bodies.
    # The epic gets its labels last, so a run that failed half-way does not count as done,
    # and the next run picks up the issues that already exist instead of creating copies.
    existing = existing_issues(github)
    epic_issue = existing.get(epic.title) or github.call("POST", "/issues", {"title": epic.title})
    epic_number = epic_issue["number"]
    created = [
        existing.get(task.title)
        or github.call("POST", "/issues", {"title": task.title, "labels": task.labels})
        for task in tasks
    ]
    numbers = [issue["number"] for issue in created]
    for task, issue in zip(tasks, created, strict=True):
        body = render(task.body, repo, epic_number, numbers)
        github.call("PATCH", f"/issues/{issue['number']}", {"body": body})
        try:
            github.call("POST", f"/issues/{epic_number}/sub_issues", {"sub_issue_id": issue["id"]})
        except urllib.error.HTTPError as exc:
            if exc.code != 422:  # 422: already a sub-issue after the failed run
                raise
    body = render(epic.body, repo, epic_number, numbers)
    github.call("PATCH", f"/issues/{epic_number}", {"body": body, "labels": epic.labels})
    return epic_number


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Create GitHub issues of a course step")
    parser.add_argument("step", help="step number, e.g. 2 or 2.0")
    step = parser.parse_args(argv).step
    repo = os.environ["GITHUB_REPOSITORY"]
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    number = create(GitHub(repo, os.environ["GITHUB_TOKEN"], api), repo, step)
    print(f"Готово: https://github.com/{repo}/issues/{number}")


if __name__ == "__main__":
    main()
