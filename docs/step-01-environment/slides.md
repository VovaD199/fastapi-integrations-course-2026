---
marp: true
paginate: true
---

# Крок 1. Середовище розробки
Однакове середовище для всієї платформи інтеграцій

---

## Мета і результат

- Проєкт відтворюється однією командою
- Код перевіряється до коміту
- PostgreSQL, Redis і MinIO піднімаються через `docker compose up`

---

## Де ми в архітектурі

Джерела → конектори → ingestion → PostgreSQL / MinIO → аналітика → AI-агент

**Крок 1 — фундамент під усе.** Пакети `connectors`, `ingestion`, `documents`, `agent`, `contracts` на кроці 12 стануть сервісами.

---

## uv: опис + lock + середовище

```bash
uv add --dev pytest   # pyproject.toml
uv sync               # .venv строго за uv.lock
uv run pytest         # без activate
```

`pyproject.toml` — що потрібно · `uv.lock` — точні версії · `.python-version` — Python 3.12

---

## ruff ловить справжні баги

```python
def collect_edrpou(code, codes=[]):   # B006
    codes.append(code)
    return codes
```

Другий виклик поверне коди з попереднього документа.

---

## pre-commit: перевірка до коміту

`git commit` → хуки (ruff, YAML, приватні ключі) → ✅ коміт / ❌ виправ і `git add`

```bash
uv run pre-commit install
```

---

## Docker Compose як «чорна скринька»

| Сервіс | Порт | Крок |
|---|---|---|
| PostgreSQL 17 + pgvector | 5432 | 6, 13 |
| Redis | 6379 | 8 |
| MinIO (S3) | 9000 / 9001 | 7 |

Секрети в `.env`, у Git лише `.env.example`

---

## Межі модулів

```python
# ✅ через публічний інтерфейс
from integration_platform.contracts import Invoice

# ❌ всередину чужого модуля
from integration_platform.contracts.models import Invoice
```

Тест `test_modules_use_only_public_interfaces` стежить за правилом

---

## Типові помилки

- `port is already allocated` → змінити порт у `.env`
- `ModuleNotFoundError` → запускати через `uv run`
- Коміт «зник» → хук виправив файл, `git add` і ще раз
- `.env` у Git → прибрати і змінити паролі

---

## Що далі

1–2 дні практики: курси валют з API НБУ → pandas

Потім **крок 2**: власний API на FastAPI
