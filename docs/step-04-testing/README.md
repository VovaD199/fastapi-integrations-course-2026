# Крок 4. Тести (pytest)

## Мета і результат

На кроках 2 і 3 ви користувалися готовими тестами. Тепер пишете їх самі: на формули ПДВ, «биті» документи, звірку замовлення з рахунком та API. Навіщо це потрібно і як воно працює всередині, пояснює [навчальний файл](study_guide.md); тут зібрано команди й порядок роботи.

Наприкінці кроку в `integration_platform`:

- модуль `analytics` з формулами `vat_on_top` і `vat_included` та функцією `reconcile`, яка знаходить розбіжності між замовленням і рахунком;
- ваші тести: `tests/test_vat.py`, `tests/test_broken_documents.py`, `tests/test_reconciliation.py`, `tests/test_documents_api.py`, `tests/test_api_async.py`;
- скрипт `scripts/check_tests.py`, який псує код і показує, чи помітили це ваші тести;
- CI: GitHub сам перевіряє кожен ваш pull request.

## Де ми в архітектурі

Тести стоять поруч з усіма модулями, а звірка працює після валідації: raw → canonical → **звірка** → аналітика й AI-агент. Схема: [карта архітектури](../architecture/index.html) (GitHub показує лише її код, тому [відкрийте файл локально в браузері](../../README.md#архітектура)).

## Що потрібно перед стартом

- Кроки 2 і 3: `uv run pytest` проходить.
- Знати, чим «ПДВ зверху» відрізняється від «у тому числі ПДВ».
- Docker для цього кроку не потрібен. Нових пакетів теж немає: pytest, httpx та AnyIO вже встановлено.

## Теорія коротко

### Параметризація

Один тест, багато значень. Беріть типове значення, межу правила і особливий випадок:

```python
@pytest.mark.parametrize(
    ("amount", "rate", "vat"),
    [
        ("1000.00", "20", "200.00"),  # typical
        ("1.50", "7", "0.11"),  # exactly half a kopeck
        ("1000.00", "exempt", "0.00"),  # special
    ],
)
def test_vat_on_top(amount: str, rate: str, vat: str) -> None:
    assert vat_on_top(Decimal(amount), VatRate(rate)) == Decimal(vat)
```

### Очікувана відмова

```python
with pytest.raises(ValidationError, match="VAT 150.00 != 170.00"):
    InvoiceLine.model_validate(broken_line)
```

Без `match` тест буде зелений і тоді, коли документ відхилено з іншої причини.

### Фікстури

Фікстура готує дані, а тест просить її іменем параметра. Спільні лежать у `tests/conftest.py`:

| Фікстура | Що дає |
|---|---|
| `client` | `TestClient` з новим застосунком і виконаним `lifespan` |
| `auth_headers` | заголовок із чинним токеном |
| `testdata` | шлях до `testdata/` |

Функція `load_json("vchasno/documents.json")` з того ж файла читає JSON заново під час кожного виклику, тож змінювати результат безпечно.

### Підміна залежності

```python
app.dependency_overrides[get_repository] = lambda: InMemoryDocumentRepository(my_documents)
```

Маршрути, перевірка токена й моделі лишаються справжніми, а вміст сховища задає тест.

## Покроковий розбір

1. **Подивіться, що вже є.**

   ```bash
   uv run pytest                          # усе
   uv run pytest tests/test_models.py -v  # один файл з іменами тестів
   uv run pytest -k "money and not float" # за словами в назві
   uv run pytest --lf                     # лише ті, що впали минулого разу
   ```

   П'ять тестів буде пропущено (`skipped`): це повільна перевірка еталонних тестів, яка працює в CI.

2. **Формули ПДВ.** `analytics/vat.py`:

   ```python
   def vat_on_top(amount: Decimal, rate: VatRate) -> Decimal:
       return round_money(amount * rate.percent / 100)
   ```

   `vat_included` знаходить ПДВ, який уже сидить у сумі «разом». Її ви напишете самі.

3. **Звірка.** `analytics/reconciliation.py`. Спробуйте в `uv run python`:

   ```python
   import json
   from datetime import date

   from integration_platform.analytics import reconcile
   from integration_platform.contracts import SourceSystem
   from integration_platform.ingestion import validate_document

   today = date(2026, 12, 28)
   orders = json.load(open("testdata/erp_1c/purchase_orders.json", encoding="utf-8"))["value"]
   documents = json.load(open("testdata/vchasno/documents.json", encoding="utf-8"))["documents"]
   order = validate_document(SourceSystem.ERP_1C, orders[0], today).document
   invoice = validate_document(SourceSystem.VCHASNO, documents[0], today).document
   reconcile(order, invoice)  # []
   ```

   Візьміть `documents[1]`, і в списку з'являться чотири розбіжності: інший постачальник, два відсутні рядки й один зайвий.

   Функція порівнює постачальника, валюту, а для кожного товару кількість, суму без ПДВ і ПДВ. Гроші мають допуск в одну копійку, кількість його не має. Якщо на кроці 3 ви робили вправу 5, це її докладніша версія: замість рядків тексту вона повертає об'єкти `Discrepancy`, з якими далі працюватиме звіт.

4. **Перевірка тестів.**

   ```bash
   uv run python -m scripts.check_tests vat
   ```

   | Набір | Які тести перевіряє | Помилок |
   |---|---|---|
   | `vat` | `tests/test_vat.py` | 7 |
   | `broken` | `tests/test_broken_documents.py` | 7 |
   | `reconciliation` | `tests/test_reconciliation.py` | 10 |
   | `api` | `tests/test_documents_api.py` | 5 |

   Скрипт копіює `src/` у тимчасову папку, псує там одну функцію і запускає ваш файл тестів. Ваш код він не змінює. «НЕ ПОМІЧЕНО» означає, що бракує прикладу. «Пропущено» означає, що ви переписали функцію і того рядка в ній уже немає. Інший файл можна вказати через `--tests`.

5. **CI.** Скопіюйте готовий файл:

   ```bash
   cp docs/step-04-testing/ci.yml .github/workflows/ci.yml
   ```

   Після `git push` і відкриття pull request унизу його сторінки з'явиться перевірка **CI / test**.

## Стартова версія: спершу тести, потім код

У `main` лежить готова `vat_included`. Щоб написати її самостійно:

```bash
git switch -c step-04-03   # назва гілки з таски 4.3
uv run python -m scripts.start_step 4
```

Спершу напишіть `tests/test_vat.py` і переконайтеся, що тести для `vat_included` червоні. Потім пишіть функцію. Готове рішення: `git show template/main:src/integration_platform/analytics/vat.py` (у самому репозиторії курсу `main` замість `template/main`).

## Типові помилки

| Симптом | Причина | Як виправити |
|---|---|---|
| `fixture 'invoice' not found` | Описка в імені або фікстура лежить в іншому файлі тестів | Перевірити ім'я; спільну фікстуру перенести в `conftest.py` |
| Тест проходить окремо й падає разом з іншими | Спільний словник змінив інший тест | Створювати дані у фікстурі |
| `collected 0 items` | Файл не `test_*.py` або функція не `test_*` | Перейменувати |
| `Regex pattern did not match`, хоча текст такий самий | `match` є регулярним виразом, а `+`, `(`, `.` мають у ньому особливе значення | `match=re.escape("amount + VAT != total")` |
| `async def functions are not natively supported` | Немає мітки | `@pytest.mark.anyio` і фікстура `anyio_backend` |
| `'State' object has no attribute 'started_at'` | `ASGITransport` не запускає `lifespan` | `async with app.router.lifespan_context(app):` |
| `git push` відхилено зі словами `without workflow scope` | Токен не має права змінювати файли workflow | Для GitHub CLI: `gh auth refresh -s workflow`; для власного токена додати дозвіл `workflow` |

## Перевір себе

```bash
uv run pytest                                       # усі тести проходять
uv run ruff check .                                 # All checks passed!
uv run python -m scripts.check_tests vat            # Спіймано 7 з 7.
uv run python -m scripts.check_tests broken         # Спіймано 7 з 7.
uv run python -m scripts.check_tests reconciliation # Спіймано 10 з 10.
uv run python -m scripts.check_tests api            # Спіймано 5 з 5.
```

## Що далі

Крок 5: конектори до 1С, «Вчасно», M.E.Doc та Excel. Вони ходитимуть у мережу, а тести ні: відповіді чужих API підставлятиме respx. Фікстури, параметризація й асинхронні тести знадобляться там щодня.

## Корисні посилання

- [pytest: How-to guides](https://docs.pytest.org/en/stable/how-to/)
- [FastAPI: Testing](https://fastapi.tiangolo.com/tutorial/testing/)
- [FastAPI: Async Tests](https://fastapi.tiangolo.com/advanced/async-tests/)
- [uv: Using uv in GitHub Actions](https://docs.astral.sh/uv/guides/integration/github/)
