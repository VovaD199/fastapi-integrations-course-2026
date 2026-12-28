# Крок 1. Розв'язки вправ

## Вправа 1

```bash
docker compose up -d --wait
docker compose exec minio sh -c 'mc alias set local http://localhost:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" && mc mb --ignore-existing local/originals && mc ls local'
docker compose down && docker compose up -d --wait
docker compose exec minio sh -c 'mc alias set local http://localhost:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" && mc ls local'
```

Бакет лишається, бо дані MinIO лежать у volume `minio_data`. Його видаляє лише `docker compose down -v`.

## Вправа 2

```bash
docker compose exec postgres psql -U platform -d integration_platform -c "CREATE SCHEMA IF NOT EXISTS ingestion;" -c "\dn"
```

На кроці 6 схеми створюватимуть міграції Alembic, а не ручні команди.

## Вправа 3

`ruff check` повідомляє:

- `F401` — `os` і `json` імпортовані, але не використовуються (`ruff check --fix` прибере їх сам);
- `B006` — змінний аргумент за замовчуванням. Список `[]` створюється один раз під час визначення функції, тож рядки різних документів накопичуватимуться в одному списку.

```python
def add_line(line: str, lines: list[str] | None = None) -> list[str]:
    lines = [] if lines is None else lines
    lines.append(line)
    return lines
```

## Вправа 4

У `src/integration_platform/contracts/__init__.py` допишіть `TOLERANCE` у два місця, решту файла не змінюйте:

```python
from integration_platform.contracts.models import (
    TOLERANCE,
    Counterparty,
    # ... решта імен без змін
)

__all__ = [
    "TOLERANCE",
    "Counterparty",
    # ... решта імен без змін
]
```

`src/integration_platform/agent/tools.py`:

```python
from decimal import Decimal

from integration_platform.contracts import TOLERANCE


def same_amount(first: Decimal, second: Decimal) -> bool:
    return abs(first - second) <= TOLERANCE
```

Модуль `contracts` імпортує власний внутрішній файл, і це дозволено. Заборонено лише іншим модулям лізти всередину `contracts`.

## Вправа 5

```yaml
  - repo: local
    hooks:
      - id: no-print-in-src
        name: no print() in src
        language: pygrep
        entry: '\bprint\('
        files: ^src/
```

Перевірка: `uv run pre-commit run no-print-in-src --all-files`.
