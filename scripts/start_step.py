"""Prepare the starter version of a course step: blank the functions the student writes.

    uv run python -m scripts.start_step 2     # or 2.0, 3, 4

The reference code stays in the course template (`template/main`), or in `main` if you cloned the
course repository itself. Work in your own branch.
"""

from __future__ import annotations

import argparse
import ast
import subprocess
import sys
import textwrap
from pathlib import Path

from scripts.create_tasks import slug

ROOT = Path(__file__).resolve().parents[1]
SRC = "src/integration_platform"

TODO = 'raise NotImplementedError("TODO: напишіть цю функцію")'


def stub(task: str, body: str = TODO) -> str:
    text = textwrap.fill(f"TODO. {task}", width=84)
    return f'"""{text}\n"""\n{body}'


# step -> file -> function or Class.method -> new body. Signatures and decorators stay as in main.
STEPS: dict[str, dict[str, dict[str, str]]] = {
    "2.0": {
        "scripts/nbu_rates.py": {
            "fetch_rates": stub(
                "Перевірте, що start не пізніше за end (інакше ValueError). Надішліть GET на "
                "RANGE_PATH з параметрами start, end, valcode, sort, order, json. Перевірте "
                "статус і те, що відповідь є списком."
            ),
            "to_dataframe": stub(
                "Залиште колонки exchangedate, cc, rate, calcdate. Дати розберіть за форматом "
                "НБУ, курс зробіть числом за одну одиницю валюти, відсортуйте за датою. "
                "Для порожнього списку поверніть порожню таблицю з тими самими колонками."
            ),
        },
    },
    "2": {
        f"{SRC}/core/errors.py": {
            "register_error_handlers": stub(
                "Зареєструйте обробники для AppError, StarletteHTTPException, "
                "RequestValidationError і Exception. Усі відповідають у форматі ErrorResponse.",
                "pass",
            ),
        },
        f"{SRC}/core/security.py": {
            "create_access_token": stub(
                "Зберіть payload із sub (username), iat та exp і підпишіть його через "
                "jwt.encode. now задає момент видачі: якщо його не передано, беріть поточний "
                "час в UTC (тест передає минулий час, щоб отримати прострочений токен). Строк "
                "дії: settings.access_token_expire_minutes. Алгоритм: settings.jwt_algorithm. "
                "Секрет: settings.jwt_secret_key.get_secret_value(), бо SecretStr ховає "
                "значення, доки його не попросять."
            ),
            "get_current_user": stub(
                "Перевірте токен через jwt.decode з явним списком алгоритмів і обов'язковими "
                "exp та sub. На будь-яку помилку відповідайте 401 (_unauthorized). Для "
                "простроченого токена повідомлення: 'Token has expired'."
            ),
            "issue_token": stub(
                "Порівняйте логін і пароль із налаштуваннями через hmac.compare_digest "
                "(порівнюйте байти). Логін і пароль: settings.demo_username та "
                "settings.demo_password.get_secret_value(). Успіх: Token, expires_in у "
                "секундах. Інакше: 401 (_unauthorized)."
            ),
        },
        f"{SRC}/documents/router.py": {
            "list_documents": stub(
                "Візьміть сторінку документів із repo і поверніть DocumentList."
            ),
            "get_document": stub("Поверніть документ з repo або киньте NotFoundError."),
        },
    },
    "3": {
        f"{SRC}/contracts/types.py": {
            "edrpou_check_digit": stub(
                "Порахуйте контрольну цифру ЄДРПОУ. Алгоритм: розділ 3 навчального файлу кроку 3.",
                "return 0",
            ),
            "_validate_edrpou": stub(
                "Очистіть код через _clean_code і перевірте контрольну цифру.", "return value"
            ),
            "parse_amount": stub(
                "Розберіть '1 234,56', '1234.56', int і float у Decimal. "
                "Неоднозначні й некоректні значення (зокрема одночасно ',' і '.') "
                "відхиляйте через ValueError.",
                "return Decimal(str(value))",
            ),
            "round_money": stub("Округліть до копійок за правилом ROUND_HALF_UP.", "return value"),
        },
        f"{SRC}/contracts/models.py": {
            "InvoiceLine.amounts_add_up": stub(
                "Перевірте три правила рядка: кількість × ціна = сума, ПДВ = сума × ставка, "
                "сума + ПДВ = разом. Порушення: ValueError з текстами "
                "'quantity × price != amount', 'VAT {отримано} != {очікувано}', "
                "'amount + VAT != total' (тести шукають саме їх). Для перших двох правил "
                "допуск TOLERANCE; у першому додайте похибку округлення ціни "
                "quantity * PRICE_STEP / 2.",
                "return self",
            ),
            "_check_totals": stub(
                "Перевірте, що є рядки, їхні суми сходяться з сумами документа "
                "(допуск TOLERANCE) і amount + vat == total. Тексти помилок: "
                "'document must have at least one line', 'sum of line amounts != document "
                "amount', 'sum of line VAT != document VAT', "
                "'document amount + VAT != total'.",
                "return None",
            ),
        },
        f"{SRC}/ingestion/mapping.py": {
            "invoice_from_vchasno": stub(
                "Перетворіть raw-документ «Вчасно» на Invoice: копійки поділіть на 100, "
                "продавця й покупця створіть через _party."
            ),
        },
    },
    "4": {
        f"{SRC}/analytics/vat.py": {
            "vat_included": stub(
                "Знайдіть ПДВ, який уже сидить у сумі total. Сума з ПДВ складається зі "
                "100 частин суми без ПДВ і rate.percent частин податку. Округліть через "
                "round_money. Спершу напишіть тести в tests/test_vat.py."
            ),
        },
    },
}


def find_functions(tree: ast.Module) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    found = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            found[node.name] = node
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef):
                    found[f"{node.name}.{item.name}"] = item
    return found


def blank(source: str, bodies: dict[str, str]) -> str:
    """Return ``source`` with the bodies of the named functions replaced."""
    functions = find_functions(ast.parse(source))
    missing = sorted(set(bodies) - set(functions))
    if missing:
        raise KeyError(f"functions not found: {', '.join(missing)}")
    lines = source.splitlines(keepends=True)
    # From the bottom up, so that line numbers above stay valid.
    for name in sorted(bodies, key=lambda n: functions[n].lineno, reverse=True):
        body = functions[name].body
        indent = " " * body[0].col_offset
        new = [f"{indent}{line}\n" for line in bodies[name].splitlines()]
        lines[body[0].lineno - 1 : body[-1].end_lineno] = new
    return "".join(lines)


NOQA = "# ruff: noqa: F401  (стартова версія: ці імпорти вам знадобляться)\n"


def apply(step: str, root: Path = ROOT) -> list[str]:
    """Blank the files of one step under ``root`` and return their paths."""
    results = {
        path: NOQA + blank((root / path).read_text(encoding="utf-8"), bodies).removeprefix(NOQA)
        for path, bodies in STEPS[step].items()
    }
    for path, text in results.items():
        (root / path).write_text(text, encoding="utf-8")
    return list(results)


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True
    )
    return result.stdout.strip()


def reference() -> str:
    """Where the reference code is: the course template in a student's repository, else main."""
    return "template/main" if _git("branch", "--remotes", "--list", "template/main") else "main"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Prepare the starter version of a step")
    parser.add_argument("step", choices=sorted(STEPS))
    step = parser.parse_args(argv).step
    sys.stdout.reconfigure(encoding="utf-8")  # Ukrainian text in a Windows console

    if _git("branch", "--show-current") == "main":
        sys.exit(f"Спочатку створіть свою гілку: git switch -c step-{slug(step)}-02")
    if _git("status", "--porcelain", "--", *STEPS[step]):
        sys.exit("У файлах кроку є незбережені зміни. Закомітьте їх, щоб нічого не втратити.")

    for path in apply(step):
        print(f"{path}: {', '.join(STEPS[step][path])}")
    print(f"\nНапишіть ці функції. Еталон: git show {reference()}:<шлях до файла>")


if __name__ == "__main__":
    main()
