# Крок 1. Середовище розробки

## Мета і результат

На цьому кроці ми готуємо «майстерню» для всього курсу: Python-проєкт під керуванням uv, автоматичну перевірку стилю через ruff і pre-commit, Git-процес і локальну інфраструктуру (PostgreSQL, Redis, MinIO) в Docker Compose.

**Результат:** репозиторій, у якому одна команда `docker compose up -d --wait` піднімає всю інфраструктуру, `uv run pytest` проходить, а кожен коміт автоматично перевіряється хуками.

## Де ми в архітектурі

Це фундамент під усі блоки карти архітектури: пакети `connectors/`, `ingestion/`, `documents/`, `agent/` і `contracts/` закладаємо вже зараз, щоб на кроці 12 розділити їх на сервіси без переписування.

## Що потрібно перед стартом

- Python на рівні курсу Python Fundamentals: модулі, пакети, імпорти.
- Встановлені Git і Docker Desktop (Windows/macOS) або Docker Engine з плагіном Compose (Linux).
- Акаунт на GitHub.

## Теорія

### uv: один інструмент замість pip, venv і pyenv

[uv](https://docs.astral.sh/uv/) керує версією Python, віртуальним середовищем і залежностями. Усе описано в `pyproject.toml`, а точні версії всіх пакетів зафіксовані в `uv.lock`. Тому в кожного, хто клонує репозиторій, буде однакове середовище.

```bash
uv add httpx              # залежність застосунку -> [project.dependencies]
uv add --dev pytest       # інструмент розробника -> [dependency-groups].dev
uv sync                   # створити/оновити .venv строго за uv.lock
uv run pytest             # запустити команду всередині .venv без activate
```

Poetry вирішує ту саму задачу і часто трапляється в робочих проєктах. Якщо зустрінете його, логіка та сама: `pyproject.toml` + lock-файл. У курсі використовуємо uv (журнал рішень, п. 12).

### ruff: лінтер і форматер

[ruff](https://docs.astral.sh/ruff/) шукає помилки й погані практики (`ruff check`) і форматує код (`ruff format`). Налаштування лежать у `pyproject.toml`:

```toml
[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "W", "F", "I", "B", "UP", "SIM"]
```

Кожна літера в `select` — це набір правил: `F` знаходить невикористані імпорти й змінні, `I` сортує імпорти, `B` ловить типові баги (наприклад, змінний аргумент за замовчуванням), `UP` пропонує сучасний синтаксис Python.

### pre-commit: перевірка до коміту

[pre-commit](https://pre-commit.com/) запускає перевірки щоразу, коли ви робите `git commit`. Якщо перевірка не пройшла, коміт не створюється, а ruff часто сам виправляє файл. Список хуків у `.pre-commit-config.yaml`: прибрати пробіли в кінці рядків, перевірити YAML і TOML, не дати закомітити приватний ключ, запустити ruff.

### Docker Compose як «чорна скринька»

Детально Docker розбирається в курсі DevOps, тут ми використовуємо готовий `docker-compose.yml` (журнал рішень, п. 3). Достатньо знати чотири речі:

- **сервіс** — один контейнер (postgres, redis, minio);
- **порти** `"5432:5432"` відкривають сервіс на вашому комп'ютері;
- **volume** зберігає дані між перезапусками;
- **healthcheck** дозволяє `--wait` чекати, доки сервіс справді готовий.

Секрети (паролі) беруться з файлу `.env`, якого немає в Git. У репозиторії лежить лише шаблон `.env.example`.

## Покроковий розбір

### 1. Клонуємо і встановлюємо залежності

```bash
git clone https://github.com/VovaD199/fastapi-integrations-course-2026.git
cd fastapi-integrations-course-2026
uv sync
```

uv сам завантажить Python 3.12 (версія записана в `.python-version`), створить `.venv` і встановить ruff, pytest і pre-commit.

### 2. Вмикаємо хуки

```bash
uv run pre-commit install
uv run pre-commit run --all-files
```

Перша команда реєструє хук у `.git/hooks`, друга одразу перевіряє весь репозиторій. Усі рядки мають бути `Passed`.

### 3. Піднімаємо інфраструктуру

```bash
cp .env.example .env
docker compose up -d --wait
docker compose ps
```

Усі три сервіси мають статус `healthy`. Що де працює:

| Сервіс | Адреса | Для чого (крок) |
|---|---|---|
| PostgreSQL 17 + pgvector | `localhost:5432` | канонічні дані (6), пошук для агента (13) |
| Redis 7.4 | `localhost:6379` | фонові задачі ARQ (8) |
| MinIO API | `localhost:9000` | оригінали документів (7) |
| MinIO Console | http://localhost:9001 | вебінтерфейс сховища, логін і пароль з `.env` |

> Офіційний образ `minio/minio` більше не публікується, бо community-версію MinIO архівовано. Ми використовуємо `pgsty/minio`, підтримувану спільнотою сумісну збірку з тим самим S3 API і вебконсоллю.

Перевірити PostgreSQL:

```bash
docker compose exec postgres psql -U platform -d integration_platform -c "select version();"
```

### 4. Структура пакета

```
src/integration_platform/
  __init__.py      # __version__
  connectors/      # кожен модуль має __init__.py з __all__
  ingestion/
  documents/
  agent/
  contracts/
```

Правило меж: модуль може імпортувати інший модуль лише через його пакет (`from integration_platform.contracts import Invoice`), а не через внутрішній файл (`from integration_platform.contracts.models import Invoice`). Тоді на кроці 12 ці імпорти стануть HTTP-викликами або подіями, і нам не доведеться розплутувати залежності.

### 5. Запускаємо тести

```bash
uv run pytest
```

`tests/test_project_structure.py` перевіряє, що всі модулі імпортуються, мають `__all__` і не порушують правило меж.

### 6. Git-процес

- `main` завжди робочий, у нього не комітимо напряму.
- Кожен крок або вправа робиться в окремій гілці: `step-01-environment`, `feat/connector-vchasno`.
- Зміни потрапляють у `main` через pull request.
- Повідомлення комітів у стилі [Conventional Commits](https://www.conventionalcommits.org/): `feat: add vchasno connector`, `fix: keep leading zeros in edrpou`, `docs: step 1 readme`, `chore: bump ruff`.

## Типові помилки

| Симптом | Причина | Як виправити |
|---|---|---|
| `port is already allocated` під час `docker compose up` | Порт 5432 зайнятий локальним PostgreSQL | Змінити `POSTGRES_PORT` у `.env`, наприклад на `5433` |
| `pre-commit` нічого не перевіряє під час коміту | Не виконали `pre-commit install` | `uv run pre-commit install` |
| Коміт не створився, ruff «щось змінив» | ruff-format виправив файл | `git add` змінені файли і повторити коміт |
| `ModuleNotFoundError: integration_platform` | Запуск `python`/`pytest` поза `.venv` | Запускати через `uv run ...` |
| Паролі потрапили в Git | Закомітили `.env` | Перевірити `.gitignore`, змінити паролі, видалити файл з історії |

## Перевір себе

```bash
docker compose ps            # три сервіси healthy
uv run ruff check .          # All checks passed!
uv run pytest                # усі тести passed
git log --oneline -1         # ваш коміт пройшов хуки
```

## Що далі

Перед кроком 2 — коротка практика HTTP-клієнта: заберемо курси валют з API НБУ і покладемо їх у pandas. Потім пишемо власний сервіс на FastAPI.

## Корисні посилання

- [uv: Working on projects](https://docs.astral.sh/uv/guides/projects/)
- [ruff: Configuring](https://docs.astral.sh/ruff/configuration/)
- [pre-commit](https://pre-commit.com/)
- [Docker Compose: Quickstart](https://docs.docker.com/compose/gettingstarted/)
- [Conventional Commits](https://www.conventionalcommits.org/uk/v1.0.0/)
