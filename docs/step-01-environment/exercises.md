# Крок 1. Вправи

Розв'язки: [solutions/solutions.md](solutions/solutions.md). Спершу спробуйте самостійно.

## Базовий рівень

### Вправа 1. Бакет для оригіналів документів

Підніміть інфраструктуру і створіть у MinIO бакет `originals`, у якому на кроці 7 зберігатимуться XML і PDF з «Вчасно» та M.E.Doc.

**Очікуваний результат:** бакет `originals` видно в MinIO Console (http://localhost:9001) і він не зникає після `docker compose down` та `docker compose up -d --wait`.

<details>
<summary>Підказка</summary>

Можна через вебконсоль або через `mc`, який є всередині контейнера: `docker compose exec minio mc alias set local http://localhost:9000 <user> <password>`.
</details>

### Вправа 2. Окрема схема для модуля

Створіть у PostgreSQL схему `ingestion` (на кроці 6 кожен модуль матиме свою схему).

**Очікуваний результат:** `\dn` у psql показує схему `ingestion`.

<details>
<summary>Підказка</summary>

`docker compose exec postgres psql -U platform -d integration_platform`, далі SQL-команда `CREATE SCHEMA ...`.
</details>

### Вправа 3. ruff ловить помилки

Створіть файл `src/integration_platform/ingestion/scratch.py`:

```python
import os
import json


def add_line(line, lines=[]):
    lines.append(line)
    return lines
```

Запустіть `uv run ruff check src` і поясніть кожне зауваження. Виправте код, щоб перевірка пройшла, і видаліть файл.

**Очікуваний результат:** ви можете пояснити, чому `lines=[]` небезпечний для пайплайну, який обробляє багато документів.

<details>
<summary>Підказка</summary>

Подивіться правила `F401` і `B006` у документації ruff.
</details>

## Просунутий рівень

### Вправа 4. Порушення меж модулів

У `src/integration_platform/agent/` створіть `tools.py` з рядком `from integration_platform.contracts.models import Invoice` і запустіть `uv run pytest`. Потім виправте архітектуру так, щоб тест проходив: `Invoice` має бути доступний через публічний інтерфейс `contracts`.

**Очікуваний результат:** `tests/test_project_structure.py::test_modules_use_only_public_interfaces[agent]` спершу падає з поясненням, після виправлення проходить.

<details>
<summary>Підказка</summary>

Створіть `contracts/models.py` з порожнім класом `Invoice`, експортуйте його в `contracts/__init__.py` через `__all__` і змініть імпорт в `agent/tools.py`.
</details>

### Вправа 5. Власний хук: без `print` у коді платформи

Додайте до `.pre-commit-config.yaml` локальний хук, який не дає закомітити `print(` у `src/`. У пайплайні документів ми логуватимемо через structlog (крок 9), а не через `print`.

**Очікуваний результат:** коміт файлу з `print("debug")` у `src/` відхиляється, у `tests/` дозволений.

<details>
<summary>Підказка</summary>

`repo: local`, `language: pygrep`, `entry: '\bprint\('`, `files: ^src/`.
</details>
