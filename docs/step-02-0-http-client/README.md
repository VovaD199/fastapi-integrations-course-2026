# Крок 2·0. Практика HTTP-клієнта: курси НБУ → pandas

## Мета і результат

Перш ніж писати власний API, побудемо по інший бік: станемо **клієнтом** чужого API. Заберемо офіційні курси гривні з API Національного банку України і покладемо їх у pandas. Це 1–2 дні практики перед кроком 2.

**Результат:** скрипт `scripts/nbu_rates.py`, який за датами й кодом валюти повертає таблицю курсів, зберігає її в CSV і має тести, що працюють без інтернету.

## Де ми в архітектурі

Це прообраз конектора з кроку 5: запит → JSON → перевірка → таблиця. Скрипт живе в `scripts/`, поза пакетом `integration_platform`, бо це практика, а не частина платформи. Курси НБУ знадобляться пізніше, коли звірятимемо документи в іноземній валюті.

## Що потрібно перед стартом

- Крок 1: `uv sync` проходить, ви вмієте запускати команди через `uv run`.
- Python Fundamentals: функції, словники, списки; базове знайомство з pandas.

## Теорія

### HTTP-запит і відповідь

Клієнт надсилає **метод** (`GET`), **шлях** і **параметри запиту** (`?valcode=usd&start=20261124`). Сервер відповідає **кодом статусу** (`200` — успіх, `4xx` — помилка клієнта, `5xx` — помилка сервера) і **тілом**, у нас це JSON.

### API НБУ

Два корисні ендпоінти, обидва без авторизації:

| Що | Адреса |
|---|---|
| Курси всіх валют на дату | `https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?date=20261201&json` |
| Курс однієї валюти за період | `https://bank.gov.ua/NBU_Exchange/exchange_site?start=20261124&end=20261128&valcode=usd&sort=exchangedate&order=asc&json` |

Відкрийте обидві адреси в браузері: побачите список об'єктів. Зверніть увагу на дві речі, з якими ми зустрінемося ще не раз у 1С і ЕДО:

- дати у форматі `24.11.2026`, а не ISO;
- поля у двох ендпоінтів різні: у другого є `calcdate`, `units`, `enname`, а `special` буває `"N"` або `null`.

### httpx

[httpx](https://www.python-httpx.org/) — HTTP-клієнт, яким ми користуватимемось увесь курс. Головне:

```python
with httpx.Client(base_url="https://bank.gov.ua", timeout=10.0) as client:
    response = client.get("/NBU_Exchange/exchange_site", params={"valcode": "usd", "json": ""})
    response.raise_for_status()  # 4xx/5xx -> виняток, а не "тихі" погані дані
    records = response.json()
```

- `base_url` і `params` замість склеювання рядків: httpx сам закодує параметри.
- `timeout` пишемо явно. httpx без нього чекає 5 секунд, але інші бібліотеки (наприклад `requests`) можуть чекати без обмеження, і завислий сервер зупинить увесь пайплайн.
- `with` закриває з'єднання.

Асинхронний `httpx.AsyncClient`, повторні спроби і пагінацію розберемо на кроці 5.

### Тест без інтернету

Тести не повинні залежати від того, чи працює сайт НБУ. `httpx.MockTransport` підміняє мережу функцією, яка повертає записану заздалегідь відповідь:

```python
def handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=[{"exchangedate": "24.11.2026", "rate": 45.0811, ...}])

client = httpx.Client(base_url="https://bank.gov.ua", transport=httpx.MockTransport(handler))
```

Записані відповіді лежать у `tests/fixtures/nbu/`. На кроці 5 те саме робитимемо зручніше через respx.

## Покроковий розбір

1. **Залежності.** `httpx` і `pandas` уже додані в `pyproject.toml` (`uv add httpx pandas`), виконайте `uv sync`.
2. **Запит.** `fetch_rates()` у [`scripts/nbu_rates.py`](../../scripts/nbu_rates.py) будує параметри, викликає API, перевіряє статус і що відповідь є списком.
3. **Таблиця.** `to_dataframe()` лишає потрібні колонки, перетворює дати з `%d.%m.%Y` у `datetime`, курс у число і сортує за датою.
4. **Запуск.**

   ```bash
   uv run python -m scripts.nbu_rates --valcode USD --start 2026-11-24 --end 2026-11-28
   ```

   Таблиця з'явиться в терміналі і збережеться в `data/local/nbu_rates.csv` (ця папка в `.gitignore`).
5. **Тести.** `uv run pytest tests/test_nbu_rates.py -v`.

Подивіться на рядок за 28.11.2026: це субота, і НБУ повторює курс, розрахований 26.11 (`calcdate`). У звірці первинки важливо, на яку дату брати курс документа, тому такі деталі краще помітити зараз.

## Типові помилки

| Симптом | Причина | Як виправити |
|---|---|---|
| `JSONDecodeError` | Забули параметр `json`, API повернув XML | Додати `"json": ""` у `params` |
| 01.12 стало 12 січня | `pd.to_datetime` без формату прочитав дату як місяць/день | Завжди вказувати `format="%d.%m.%Y"` |
| Скрипт «висить» | Немає `timeout` або він завеликий | `httpx.Client(timeout=10.0)` |
| Тест падає без інтернету | Тест ходить у справжню мережу | `httpx.MockTransport` і фікстура |
| `ModuleNotFoundError: scripts` | Запуск файлу напряму не з кореня | `uv run python -m scripts.nbu_rates` з кореня репозиторію |

## Перевір себе

```bash
uv run python -m scripts.nbu_rates --valcode EUR --start 2026-11-24 --end 2026-11-28
uv run pytest tests/test_nbu_rates.py    # 7 passed
```

## Що далі

Крок 2: тепер ми самі станемо сервером і напишемо API на FastAPI з ендпоінтами `/health`, `/documents` і `/sync/{source}`.

## Корисні посилання

- [httpx: Quickstart](https://www.python-httpx.org/quickstart/)
- [httpx: Mock transports](https://www.python-httpx.org/advanced/transports/#mock-transports)
- [НБУ: Відкриті дані (API)](https://bank.gov.ua/ua/open-data/api-dev)
- [pandas: to_datetime](https://pandas.pydata.org/docs/reference/api/pandas.to_datetime.html)
