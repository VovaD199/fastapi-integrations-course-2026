# integration_platform

Навчальний проєкт курсу «Інтеграційні сервіси на FastAPI для ERP, ЕДО та AI-агентів».

Платформа забирає дані з 1С/BAS, Excel/CSV, «Вчасно», M.E.Doc/FREDO і YouControl/Opendatabot, перевіряє й нормалізує їх, зберігає в PostgreSQL і MinIO, будує звірку первинки та аналітику, а поверх працює AI-агент. Кроки 1–11 будують модульний моноліт, на кроці 12 він ділиться на сервіси.

## Для студентів: власний репозиторій

Цей репозиторій є шаблоном курсу. Працюйте у власній копії:

1. Натисніть **Use this template → Create a new repository** ([пряме посилання](https://github.com/VovaD199/fastapi-integrations-course-2026/generate)). Опцію **Include all branches** не вмикайте.
2. Створіть епік і таски кроку. Сам GitHub issues із шаблону не копіює, тож це робить workflow курсу [Create step tasks](.github/workflows/create-step-tasks.yml):
   - **у своїй копії** відкрийте вкладку **Actions**: вона у верхньому рядку репозиторію, поруч із **Code**, **Issues** і **Pull requests** (не в **Settings**);
   - у списку ліворуч виберіть **Create step tasks**;
   - праворуч натисніть **Run workflow**, виберіть номер кроку й підтвердьте зеленою кнопкою **Run workflow**;
   - дочекайтеся зеленої позначки біля запуску.

   Немає вкладки **Actions**? Увімкніть її: **Settings → Actions → General → Allow all actions and reusable workflows**. У самому шаблоні курсу workflow навмисно завершується помилкою, запускайте його лише у своїй копії.
3. Відкрийте епік у вкладці **Issues** і почніть із розділу «Підготовка».

Кожна таска завершується pull request у `main` вашого репозиторію. Кроки, для яких уже є таски, видно у списку вибору в **Run workflow**.

## Швидкий старт

Щоб просто подивитися проєкт без власної копії:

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

Інтерактивна карта: [docs/architecture/index.html](docs/architecture/index.html). На GitHub за цим посиланням видно лише код сторінки, а не саму карту. Щоб побачити карту, відкрийте файл `docs/architecture/index.html` зі свого клону репозиторію в браузері або завантажте його кнопкою **Download raw file** на сторінці файла і відкрийте локально.

Клік по блоку показує, на якому кроці його будуємо, а повзунок перемикає моноліт (кроки 1–11) і сервіси (кроки 12–13).

## Структура

```
src/integration_platform/
  connectors/   # конектори до джерел (крок 5)
  ingestion/    # валідація, нормалізація, карантин (кроки 3, 8)
  core/         # спільне: налаштування, формат помилок, JWT (крок 2)
  documents/    # API документів (кроки 2, 6)
  agent/        # AI-агент (крок 13)
  analytics/    # формули ПДВ і звірка (кроки 4, 10)
  contracts/    # спільні типи (ЄДРПОУ, IBAN, Money), канонічні моделі й події (крок 3)
scripts/                # навчальні скрипти: курси НБУ, стартові версії, створення тасок, перевірка тестів
.github/course/         # тексти епіків і тасок кожного кроку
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
| 4 | Тести (pytest), звірка, CI | [docs/step-04-testing](docs/step-04-testing/README.md) |
| 5–13 | Конектори, БД, MinIO, ARQ, моніторинг, аналітика, контрактні тести, сервіси, AI-агенти | з'являться |

## Стартові версії

Для кроків 2·0, 2, 3 і 4 головні функції можна написати самому: `uv run python -m scripts.start_step 2` (або `2.0`, `3`, `4`) у власній гілці. Подробиці в README кроку.

## Ліцензія

Код поширюється за ліцензією [MIT](LICENSE).
