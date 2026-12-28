# integration_platform

Навчальний проєкт курсу «Інтеграційні сервіси на FastAPI для ERP, ЕДО та AI-агентів».

Платформа забирає дані з 1С/BAS, Excel/CSV, «Вчасно», M.E.Doc/FREDO і YouControl/Opendatabot, перевіряє й нормалізує їх, зберігає в PostgreSQL і MinIO, будує звірку первинки та аналітику, а поверх працює AI-агент. Кроки 1–11 будують модульний моноліт, на кроці 12 він ділиться на сервіси.

## Швидкий старт

Потрібні: Git, [uv](https://docs.astral.sh/uv/), Docker Desktop (або Docker Engine з Compose).

```bash
git clone https://github.com/VovaD199/fastapi-integrations-course-2026.git
cd fastapi-integrations-course-2026
uv sync                        # Python 3.12 + залежності у .venv
uv run pre-commit install      # хуки перед кожним комітом
cp .env.example .env           # локальні налаштування (працює і в PowerShell)
docker compose up -d --wait    # PostgreSQL, Redis, MinIO
uv run pytest                  # усі тести мають пройти
uv run uvicorn integration_platform.main:app --reload   # API: http://127.0.0.1:8000/docs
```

## Архітектура

Інтерактивна карта: [docs/architecture/index.html](docs/architecture/index.html). Завантажте файл і відкрийте в браузері: клік по блоку показує, на якому кроці його будуємо, а повзунок перемикає моноліт (кроки 1–11) і сервіси (кроки 12–13).

## Структура

```
src/integration_platform/
  connectors/   # конектори до джерел (крок 5)
  ingestion/    # валідація, нормалізація, карантин (кроки 3, 8)
  core/         # спільне: налаштування, формат помилок, JWT (крок 2)
  documents/    # API документів (кроки 2, 6)
  agent/        # AI-агент (крок 13)
  contracts/    # спільні типи (ЄДРПОУ, IBAN, Money), канонічні моделі й події (крок 3)
scripts/                # навчальні скрипти поза пакетом (крок 2·0)
tests/
testdata/               # спільні синтетичні дані: 1С, «Вчасно», M.E.Doc, Excel, YouControl
docs/architecture/      # інтерактивна карта архітектури
docs/step-XX-<назва>/   # матеріали кроків: README, вправи, розв'язки, квіз
```

Модулі спілкуються лише через публічний інтерфейс (`__all__` у `__init__.py` модуля). Тест `tests/test_project_structure.py` перевіряє це правило.

## Кроки курсу

| Крок | Тема | Матеріали |
|---|---|---|
| 1 | Середовище розробки | [docs/step-01-environment](docs/step-01-environment/README.md) |
| 2·0 | Практика HTTP-клієнта: курси НБУ → pandas | [docs/step-02-0-http-client](docs/step-02-0-http-client/README.md) |
| 2 | API-сервіси (FastAPI), JWT | [docs/step-02-fastapi](docs/step-02-fastapi/README.md) |
| 3 | Валідація та моделі (Pydantic) | [docs/step-03-validation](docs/step-03-validation/README.md) |
| 4–13 | Тести, конектори, БД, MinIO, ARQ, моніторинг, аналітика, CI, сервіси, AI-агенти | з'являться |

## Стартові версії

Для кроків 2 і 3 головні функції можна написати самому: `uv run python -m scripts.start_step 2` (або `3`) у власній гілці. Подробиці в README кроку.

## Ліцензія

Код поширюється за ліцензією [MIT](LICENSE).
