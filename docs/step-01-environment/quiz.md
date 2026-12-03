# Крок 1. Квіз: середовище розробки

8 питань. Спершу дайте відповідь, потім розгорніть блок і перевірте себе.

### 1. Навіщо в репозиторії файл `uv.lock`?

a) Щоб uv знав, яку версію Python встановити
b) Щоб зафіксувати точні версії всіх залежностей, включно з транзитивними, і отримати однакове середовище в кожного
c) Щоб заборонити оновлювати залежності

<details>
<summary>Відповідь</summary>

**b.** `uv sync` відтворює середовище строго за lock-файлом.
a: версію Python задають `.python-version` і `requires-python`. c: оновлення робиться командою `uv lock --upgrade`, lock-файл його не забороняє.
</details>

### 2. Яка команда додає pytest як інструмент розробника, а не як залежність застосунку?

a) `uv add pytest`
b) `uv add --dev pytest`
c) `pip install pytest`

<details>
<summary>Відповідь</summary>

**b.** `--dev` записує пакет у `[dependency-groups].dev`.
a: пакет потрапить у `[project.dependencies]` і поїде в продакшн. c: pip не оновить `pyproject.toml` і `uv.lock`, тож у колег пакета не буде.
</details>

### 3. Що станеться, якщо pre-commit-хук ruff-format змінив файл під час `git commit`?

a) Коміт створиться з відформатованим файлом
b) Коміт не створиться; треба додати змінені файли через `git add` і повторити коміт
c) Зміни ruff будуть скасовані

<details>
<summary>Відповідь</summary>

**b.** Хук, який змінив файли, вважається неуспішним, щоб ви побачили зміни перед комітом.
a: pre-commit сам не додає файли в індекс. c: виправлення лишаються у робочій копії.
</details>

### 4. Чому `.env` є в `.gitignore`, а `.env.example` закомічений?

a) `.env` містить реальні паролі й ключі, а `.env.example` лише показує, які змінні потрібні
b) `.env.example` потрібен Docker, а `.env` ні
c) Git не вміє зберігати файли, що починаються з крапки

<details>
<summary>Відповідь</summary>

**a.** Секрети не повинні потрапляти в репозиторій, тим паче публічний.
b: Docker Compose читає саме `.env`. c: Git зберігає такі файли, `.gitignore` і `.pre-commit-config.yaml` теж починаються з крапки.
</details>

### 5. Що виведе ruff для цього коду?

```python
import json


def collect_edrpou(code, codes=[]):
    codes.append(code)
    return codes
```

<details>
<summary>Відповідь</summary>

`F401` для невикористаного `json` і `B006` для `codes=[]`. Список створюється один раз, тому ЄДРПОУ з різних документів накопичуються в одному списку: другий виклик `collect_edrpou("00123456")` поверне вже два коди.
</details>

### 6. Де помилка?

Файл `src/integration_platform/agent/tools.py`:

```python
from integration_platform.ingestion.quarantine import QuarantineRecord
```

<details>
<summary>Відповідь</summary>

Модуль `agent` лізе у внутрішній файл модуля `ingestion`. Треба імпортувати через публічний інтерфейс: `from integration_platform.ingestion import QuarantineRecord`, а сам `ingestion` має експортувати цю назву в `__all__`. Інакше на кроці 12, коли `agent` і ядро стануть окремими сервісами, цей імпорт доведеться розплутувати.
</details>

### 7. Що не так у цьому фрагменті `docker-compose.yml`?

```yaml
  postgres:
    image: pgvector/pgvector:pg17
    environment:
      POSTGRES_PASSWORD: SuperSecret_2026
```

<details>
<summary>Відповідь</summary>

Пароль записаний прямо у файлі, який іде в Git. Треба брати його з `.env`: `POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}`. Також бракує volume, тож дані зникнуть після видалення контейнера.
</details>

### 8. Як би ви зробили?

Колега каже: «У мене тести падають з `ModuleNotFoundError: integration_platform`, хоча в тебе все проходить». Як знайти причину і що порадити?

<details>
<summary>Еталонна відповідь</summary>

Найімовірніше, тести запускаються поза віртуальним середовищем проєкту (глобальний `python`/`pytest`), тому пакет не встановлений. Порадити `uv sync` і запуск через `uv run pytest`. Якщо не допомогло, перевірити, чи збігаються `uv.lock` і `.python-version` з репозиторієм (`git status`, `git pull`), бо однакове середовище гарантує саме lock-файл.
</details>
