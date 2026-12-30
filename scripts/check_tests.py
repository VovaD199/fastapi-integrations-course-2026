"""Test your tests: break the code on purpose and see whether the tests notice.

    uv run python -m scripts.check_tests vat            # tests/test_vat.py
    uv run python -m scripts.check_tests vat --tests path/to/other_tests.py

Every broken version ("mutant") is written to a temporary copy of ``src/``. Your files are never
changed. A mutant is caught if at least one test fails.
"""

from __future__ import annotations

import argparse
import ast
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from scripts.start_step import blank, find_functions

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "integration_platform"
VAT = "analytics/vat.py"
RECONCILIATION = "analytics/reconciliation.py"
MODELS = "contracts/models.py"
REPOSITORY = "documents/repository.py"
DOCUMENTS = "documents/router.py"
QUALITY = "ingestion/quality.py"


@dataclass(frozen=True)
class Mutant:
    """One deliberate mistake in one function.

    Without ``old`` the whole body is replaced by ``new``: this works even if the student wrote
    the function differently. With ``old`` only that fragment is replaced.
    """

    label: str  # what is broken, shown to the student when no test notices it
    path: str
    function: str
    new: str
    old: str = ""

    def apply(self, source: str) -> str | None:
        """Return the broken source, or None if the fragment is not there."""
        if not self.old:
            return blank(source, {self.function: self.new})
        node = find_functions(ast.parse(source)).get(self.function)
        if node is None:
            return None
        lines = source.splitlines(keepends=True)
        start, end = node.lineno - 1, node.end_lineno
        body = "".join(lines[start:end])
        if self.old not in body:
            return None
        return "".join(lines[:start]) + body.replace(self.old, self.new, 1) + "".join(lines[end:])


@dataclass(frozen=True)
class Suite:
    tests: str
    mutants: tuple[Mutant, ...]


def _totals(amount: str = "TOLERANCE", vat: str = "TOLERANCE", total: str = "0") -> str:
    """Body of ``_check_totals`` with the given tolerances."""
    return f"""\
if not lines:
    raise ValueError("document must have at least one line")
if abs(sum(line.amount for line in lines) - amount) > {amount}:
    raise ValueError("sum of line amounts != document amount")
if abs(sum(line.vat for line in lines) - vat) > {vat}:
    raise ValueError("sum of line VAT != document VAT")
if abs(amount + vat - total) > {total}:
    raise ValueError("document amount + VAT != total")"""


SUITES: dict[str, Suite] = {
    "vat": Suite(
        "tests/test_vat.py",
        (
            Mutant(
                "ПДВ «зверху» округлюється до парного, а не половина вгору",
                VAT,
                "vat_on_top",
                'return (amount * rate.percent / 100).quantize(Decimal("0.01"))',
            ),
            Mutant(
                "ПДВ «зверху» завжди 20 %, хоч яка ставка",
                VAT,
                "vat_on_top",
                "return round_money(amount / 5)",
            ),
            Mutant(
                "ПДВ «всередині» рахується як відсоток від суми з ПДВ",
                VAT,
                "vat_included",
                "return round_money(total * rate.percent / 100)",
            ),
            Mutant(
                "ПДВ «всередині» завжди ділиться на 120, хоч яка ставка",
                VAT,
                "vat_included",
                "return round_money(total * rate.percent / 120)",
            ),
            Mutant(
                "ПДВ «всередині» округлюється до парного, а не половина вгору",
                VAT,
                "vat_included",
                'return (total * rate.percent / (100 + rate.percent)).quantize(Decimal("0.01"))',
            ),
            Mutant(
                "ПДВ «всередині» обрізається до копійок замість округлення",
                VAT,
                "vat_included",
                "return total * rate.percent // (1 + rate.percent / 100) / 100",
            ),
            Mutant(
                "ПДВ «всередині» знаходять навіть там, де ставка «без ПДВ»",
                VAT,
                "vat_included",
                "percent = rate.percent or 20\n"
                "return round_money(total * percent / (100 + percent))",
            ),
        ),
    ),
    "broken": Suite(
        "tests/test_broken_documents.py",
        (
            Mutant(
                "підсумок документа не звіряється з рядками",
                MODELS,
                "_check_totals",
                "return None",
            ),
            Mutant(
                "різниця в 1–2 копійки між рядками й підсумком документа вважається нормальною",
                MODELS,
                "_check_totals",
                _totals(amount='Decimal("0.02")', vat='Decimal("0.02")', total='Decimal("0.02")'),
            ),
            Mutant(
                "ПДВ рядка не перевіряється",
                MODELS,
                "InvoiceLine.amounts_add_up",
                "if abs(round_money(self.quantity * self.price) - self.amount) > 1:\n"
                "    raise ValueError(f\"line '{self.name}': quantity × price != amount\")\n"
                "if self.amount + self.vat != self.total:\n"
                "    raise ValueError(f\"line '{self.name}': amount + VAT != total\")\n"
                "return self",
            ),
            Mutant(
                "кількість × ціна не перевіряється",
                MODELS,
                "InvoiceLine.amounts_add_up",
                "expected_vat = round_money(self.amount * self.vat_rate.percent / 100)\n"
                "if abs(expected_vat - self.vat) > TOLERANCE:\n"
                "    raise ValueError(f\"line '{self.name}': VAT {self.vat} != {expected_vat}\")\n"
                "if self.amount + self.vat != self.total:\n"
                "    raise ValueError(f\"line '{self.name}': amount + VAT != total\")\n"
                "return self",
            ),
            Mutant(
                "продавець і покупець можуть бути однією компанією",
                MODELS,
                "Invoice.totals_match_lines",
                "_check_totals(self.lines, self.amount, self.vat, self.total)\nreturn self",
            ),
            Mutant(
                "сьогоднішня дата вважається майбутньою",
                QUALITY,
                "check_invoice",
                "invoice.doc_date >= today",
                old="invoice.doc_date > today",
            ),
            Mutant(
                "дата в майбутньому не дає попередження",
                QUALITY,
                "check_invoice",
                "if False:",
                old="if invoice.doc_date > today:",
            ),
        ),
    ),
    "reconciliation": Suite(
        "tests/test_reconciliation.py",
        (
            Mutant(
                "інший постачальник не помічається",
                RECONCILIATION,
                "reconcile",
                "if False:",
                old="if order.supplier.tax_id != invoice.seller.tax_id:",
            ),
            Mutant(
                "інша валюта не помічається",
                RECONCILIATION,
                "reconcile",
                "if False:",
                old="if order.currency != invoice.currency:",
            ),
            Mutant(
                "зайвий рядок у рахунку не помічається",
                RECONCILIATION,
                "reconcile",
                "if False:",
                old="if item not in ordered:",
            ),
            Mutant(
                "відсутній рядок не помічається",
                RECONCILIATION,
                "reconcile",
                "",
                old="found.append(Discrepancy(kind=DiscrepancyKind.MISSING_LINE, item=item))",
            ),
            Mutant(
                "різниця рівно в 1 копійку вже вважається розбіжністю",
                RECONCILIATION,
                "reconcile",
                ">= allowed and actual != expected",
                old="> allowed",
            ),
            Mutant(
                "різниця у 2 копійки ще вважається збігом",
                RECONCILIATION,
                "reconcile",
                "else 2 * TOLERANCE",
                old="else TOLERANCE",
            ),
            Mutant(
                "різниця в кількості на 0,01 вважається збігом",
                RECONCILIATION,
                "reconcile",
                "TOLERANCE if kind",
                old="Decimal(0) if kind",
            ),
            Mutant(
                "помічається лише переплата, а недоплата ні",
                RECONCILIATION,
                "reconcile",
                "actual - expected >",
                old="abs(actual - expected) >",
            ),
            Mutant(
                "очікуване й отримане значення переплутано місцями",
                RECONCILIATION,
                "reconcile",
                "add(kind, item, actual, expected)",
                old="add(kind, item, expected, actual)",
            ),
            Mutant(
                "товар, розбитий на два рядки, враховується лише один раз",
                RECONCILIATION,
                "_totals_by_item",
                "item[DiscrepancyKind.QUANTITY] = line.quantity",
                old="item[DiscrepancyKind.QUANTITY] += line.quantity",
            ),
        ),
    ),
    "api": Suite(
        "tests/test_documents_api.py",
        (
            Mutant(
                "offset ігнорується: кожна сторінка перша",
                REPOSITORY,
                "InMemoryDocumentRepository.list",
                "rows[:limit]",
                old="rows[offset : offset + limit]",
            ),
            Mutant(
                "друга сторінка обрізана: limit рахується від початку списку",
                REPOSITORY,
                "InMemoryDocumentRepository.list",
                "rows[offset:limit]",
                old="rows[offset : offset + limit]",
            ),
            Mutant(
                "total показує розмір сторінки, а не всього знайденого",
                REPOSITORY,
                "InMemoryDocumentRepository.list",
                "len(rows[offset : offset + limit])",
                old="len(rows)",
            ),
            Mutant(
                "фільтр за статусом ігнорується",
                REPOSITORY,
                "InMemoryDocumentRepository.list",
                "True or d.status == status",
                old="status is None or d.status == status",
            ),
            Mutant(
                "неіснуючий документ дає не 404",
                DOCUMENTS,
                "get_document",
                "return await repo.get(document_id) or (await repo.get(1))",
            ),
        ),
    ),
}


def run_tests(source_root: Path, tests: Path) -> tuple[int, str]:
    """Run one test file against the package in ``source_root``; return pytest's exit code."""
    env = os.environ | {"PYTHONPATH": str(source_root), "PYTHONDONTWRITEBYTECODE": "1"}
    command = [sys.executable, "-m", "pytest", str(tests), "-x", "-q", "-p", "no:cacheprovider"]
    if ROOT / "tests" not in tests.parents:
        command += ["-p", "tests.conftest"]  # give shared fixtures to tests stored elsewhere
    result = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", check=False
    )
    return result.returncode, result.stdout + result.stderr


def check(suite: Suite, tests: Path) -> Iterator[tuple[Mutant, str]]:
    """Yield every mutant with 'caught', 'missed' or 'skipped' (the code has been changed)."""
    code, output = run_tests(ROOT / "src", tests)
    if code != 0:
        sys.exit(f"{output}\nСпершу зробіть тести зеленими на справжньому коді.")

    def verdict(mutant: Mutant) -> str:
        broken = mutant.apply((ROOT / "src" / PACKAGE / mutant.path).read_text(encoding="utf-8"))
        if broken is None:
            return "skipped"
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / "src"
            shutil.copytree(ROOT / "src", copy, ignore=shutil.ignore_patterns("__pycache__"))
            (copy / PACKAGE / mutant.path).write_text(broken, encoding="utf-8")
            code, output = run_tests(copy, tests)
        if code not in (0, 1):  # 0 all passed, 1 some failed; the rest is a broken run
            sys.exit(f"{output}\nТести не запустилися на варіанті «{mutant.label}».")
        return "caught" if code == 1 else "missed"

    with ThreadPoolExecutor(max_workers=4) as pool:  # each mutant has its own copy of src/
        yield from zip(suite.mutants, pool.map(verdict, suite.mutants), strict=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Check that the tests notice broken code")
    parser.add_argument("suite", choices=SUITES)
    parser.add_argument("--tests", help="another test file instead of the default one")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # Ukrainian text in a Windows console

    suite = SUITES[args.suite]
    tests = (ROOT / (args.tests or suite.tests)).resolve()
    if not tests.exists():
        sys.exit(f"Немає файла {tests}")
    counts = {"caught": 0, "missed": 0, "skipped": 0}
    marks = {"caught": "спіймано   ", "missed": "НЕ ПОМІЧЕНО", "skipped": "пропущено  "}
    for mutant, verdict in check(suite, tests):
        counts[verdict] += 1
        print(f"{marks[verdict]} {mutant.label}", flush=True)
    print(f"\nСпіймано {counts['caught']} з {counts['caught'] + counts['missed']}.")
    if counts["skipped"]:
        print(f"Пропущено {counts['skipped']}: у вашому коді немає рядка, який тут псують.")
    if counts["missed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
