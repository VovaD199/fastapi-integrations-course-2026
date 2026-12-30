# Крок 3. Валідація та моделі (Pydantic v2)

## Мета і результат

Дані з 1С, «Вчасно», M.E.Doc і Excel приходять у різних форматах і часто «брудні»: ЄДРПОУ без ведучих нулів, суми `1 234,56`, дати `01122026`. На цьому кроці ми вчимо платформу розуміти ці дані й не пропускати неправильні.

Наприкінці кроку в `integration_platform`:

- пакет `contracts` з типами `Edrpou`, `Ipn`, `UaIban`, `Money`, `UaDate`, `VatRate` і канонічними моделями `Counterparty`, `Invoice`, `InvoiceLine`, `PurchaseOrder`, `StockMovement`;
- raw-моделі для 1С (OData), «Вчасно» і CSV з Excel та мапери raw → canonical у модулі `ingestion`;
- функція `validate_document`, яка проводить документ через три рівні перевірки і каже, чи він `validated`, чи йде в `quarantined`;
- налаштування через `pydantic-settings`: неправильний `.env` зупиняє застосунок на старті;
- спільний набір синтетичних тестових даних у `testdata/`, з яким працюватимуть усі наступні кроки.

## Де ми в архітектурі

Джерела → конектори → **ingestion: raw → canonical (валідація)** → БД → аналітика / AI-агент. Це Anti-Corruption Layer: лише тут платформа знає, як називає поля кожне джерело. Схема: [карта архітектури](../architecture/index.html) (GitHub показує лише її код, тому [відкрийте файл локально в браузері](../../README.md#архітектура)).

## Що потрібно перед стартом

- Крок 2: застосунок запускається, `uv run pytest` проходить.
- Advanced Python: анотації типів, `Enum`, `dataclass`, винятки.
- Знати, що таке ПДВ, ЄДРПОУ та IBAN на рівні бухгалтера-початківця.

## Теорія

### Raw і canonical

Одна й та сама накладна в різних джерелах виглядає по-різному. У 1С сума називається `СумаДокументу` і може включати ПДВ, у «Вчасно» сума в копійках, у M.E.Doc вона лежить у тегу `R04G11` як `18 540,00`. Якщо пускати ці формати далі в систему, кожен модуль мусить знати про всі джерела.

Тому моделей дві:

- **raw** описує, як прийшло з джерела: імена полів як у джерела (через `alias`), мінімум перевірок, зайві поля ігноруються;
- **canonical** описує, як ми це розуміємо: однакові імена, `Decimal` для сум, `date` для дат, перевірені коди, суворі правила.

```python
class ErpCounterpartyRaw(RawModel):  # ingestion/raw.py
    description: str = Field(alias="Description")
    edrpou: str = Field(default="", alias="КодПоЄДРПОУ")


class Counterparty(CanonicalModel):  # contracts/models.py
    name: str = Field(min_length=2)
    edrpou: Edrpou | None = None
```

Між ними стоїть **мапер** (`ingestion/mapping.py`). Ідентифікатори джерел (`Ref_Key` з 1С, `id` з «Вчасно») зберігаються в `ExternalRef(source_system, external_id)`, щоб завжди можна було знайти оригінал.

### Кастомні типи через `Annotated`

Тип у Pydantic v2 можна зібрати з базового типу і валідаторів. Так перевірка ЄДРПОУ пишеться один раз і працює в будь-якій моделі:

```python
Edrpou = Annotated[str, BeforeValidator(_validate_edrpou)]


class Counterparty(BaseModel):
    edrpou: Edrpou
```

`BeforeValidator` отримує сире значення до перевірки типу: він може прибрати пробіли, а може відмовити. Наш `_validate_edrpou`:

1. відмовляє, якщо прийшло число (`123458`): ведучі нулі вже загублені, і відновлювати їх навмання не можна;
2. прибирає пробіли (Excel любить `0012 3458`);
3. перевіряє 8 цифр і **контрольну цифру** за офіційним алгоритмом.

Аналогічно влаштовані `Ipn` (РНОКПП ФОП, 10 цифр з контрольною цифрою) і `UaIban` (UA + 27 цифр, контрольна сума mod-97).

> Зверніть увагу: на кроці 2 у заглушці документів були коди `00123456` і `31234567`. Вони не проходять контрольну суму, і тип `Edrpou` їх більше не пропускає. Ми замінили їх на `00123458` і `31234562`. Саме так валідація й знаходить помилки в даних, які роками лежали в довіднику.

### Гроші: `Decimal`, а не `float`

```python
>>> 0.1 + 0.2
0.30000000000000004
>>> Decimal("0.1") + Decimal("0.2")
Decimal('0.3')
```

Тип `Money` розуміє формати українських вивантажень (`"1 234,56"`, нерозривний пробіл з Excel, `1200`, `120.5`) і повертає `Decimal` рівно з двома знаками після коми. Неоднозначні `"1,234.56"`, `"12,345"` і `"1,000"` (три знаки після коми) він відкидає: краще карантин, ніж сума, помилкова в тисячу разів. У JSON `Money` віддається рядком `"1200.00"`.

Округлення до копійок робимо через `round_money`, тобто `ROUND_HALF_UP`, як у бухгалтерії. Вбудований `round()` для `Decimal` округлює «до парного» (банківське округлення): `round(Decimal("2.665"), 2)` дає `2.66`, а бухгалтер чекає `2.67`.

### Валідатори моделі: цифри мають сходитися

Валідатор поля бачить одне значення, а `model_validator(mode="after")` бачить усю модель після перевірки полів. Тут живуть бізнес-правила:

```python
class InvoiceLine(CanonicalModel):
    ...

    @model_validator(mode="after")
    def amounts_add_up(self) -> Self:
        if abs(round_money(self.quantity * self.price) - self.amount) > TOLERANCE:
            raise ValueError(f"line '{self.name}': quantity × price != amount")
        ...
        return self
```

Правила рядка: кількість × ціна = сума без ПДВ, ПДВ = сума × ставка, сума + ПДВ = разом. Правила документа (`Invoice`, `PurchaseOrder`): суми рядків дорівнюють сумам документа, є хоча б один рядок, продавець і покупець різні. Допуск в одну копійку потрібен, бо джерела округлюють ПДВ построчно.

Ціна за одиницю має окремий тип `UnitPrice`, до 6 знаків після коми. Причина проста: 7 шт по 100 грн з ПДВ — це 583,33 грн без ПДВ, тобто 83,333333 за штуку. Якщо округлити ціну до 83,33, то 7 × 83,33 = 583,31, і справне замовлення потрапить у карантин. До копійок округлюємо суми, а не ціни.

У замовленні 1С `Ціна` × `Кількість` має давати `Сума` рядка. Інакше замовлення йде в карантин, зокрема коли в рядку є знижка: окремого поля для неї платформа поки не читає. Причину видно в `result.errors`: рівень, поле й повідомлення з номером рядка та числами, наприклад `line 1: price 102 × 10 != 900.00 (a discount in 1С or a mistyped price)`.

Канонічні моделі мають `extra="forbid"` (зайве поле — це помилка мапера) і `frozen=True` (після перевірки документ не змінюють випадково).

### Три рівні перевірки

| Рівень | Де | Приклад | Наслідок |
|---|---|---|---|
| 1. Схема | raw-модель | немає поля `number`, сума в копійках прийшла рядком (`"1200.00"`) | `quarantined` |
| 2. Бізнес-правила | canonical-модель | суми рядків не дорівнюють сумі документа, ставка ПДВ 18 % | `quarantined` |
| 3. Якість даних | `ingestion/quality.py` | дата в майбутньому, немає замовлення, документ видалений у 1С, продавець припинений у реєстрі | `validated` з попередженнями |

Третій рівень не відкидає документ: рахунок без замовлення цілком законний, але його варто показати людині. Поля з копійками в raw-моделі «Вчасно» мають тип `StrictInt`. Звичайний `int` у Pydantic мовчки перетворив би рядок `"1200.00"` на `1200` копійок, тобто на 12 грн.

Дані реєстру (YouControl) передаються в перевірку параметром, бо на цьому кроці конектора до реєстру ще немає.

### Налаштування через `pydantic-settings`

На кроці 2 налаштування читалися з `os.environ` вручну. Тепер це модель:

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", frozen=True, hide_input_in_errors=True
    )

    environment: Literal["dev", "test", "prod"] = "dev"
    jwt_secret_key: SecretStr = Field(default=SecretStr(DEV_JWT_SECRET), min_length=32)
    access_token_expire_minutes: int = Field(default=30, ge=1, le=24 * 60)
```

`ACCESS_TOKEN_EXPIRE_MINUTES=thirty` або короткий секрет зупиняють застосунок одразу на старті, а не на першому запиті. `SecretStr` ховає значення в `repr` і логах, `hide_input_in_errors` не дає надрукувати його в тексті помилки валідації, а справжнє значення дістається явно через `.get_secret_value()`. Значення за замовчуванням лежать у публічному репозиторії, тому з `ENVIRONMENT=prod` застосунок не стартує, доки ви не задасте власні `JWT_SECRET_KEY` і `DEMO_PASSWORD`. `get_settings()` обгорнута в `lru_cache`, тож `.env` читається один раз.

## Покроковий розбір

1. **Залежності.**

   ```bash
   uv add pydantic pydantic-settings
   ```

   Pydantic приходив разом із FastAPI, але тепер ми використовуємо його напряму, тому вказуємо явно.

2. **Тестові дані.** Перегляньте `testdata/README.md`: там описано, що в кожному файлі і де «підступи». Усі дані синтетичні, коди вигадані, але мають правильні контрольні суми. Наскрізний кейс: замовлення ЗП-0042 з 1С відповідає рахунку РН-000125 з «Вчасно», ЗП-0043 відповідає податковій накладній № 77 з M.E.Doc, а рахунок РН-000131 від ФОП прийшов без замовлення.

3. **Типи.** `src/integration_platform/contracts/types.py`. Спробуйте їх у REPL:

   ```python
   from pydantic import TypeAdapter
   from integration_platform.contracts import Edrpou, Money, UaDate

   TypeAdapter(Edrpou).validate_python(" 0012 3458 ")  # '00123458'
   TypeAdapter(Money).validate_python("12 050,00")  # Decimal('12050.00')
   TypeAdapter(UaDate).validate_python("01122026")  # date(2026, 12, 1)
   TypeAdapter(Edrpou).validate_python(123458)  # ValidationError
   ```

   `TypeAdapter` перевіряє значення без моделі, і це зручно для експериментів і тестів.

4. **Канонічні моделі.** `contracts/models.py`, а всі публічні імена експортуються з `contracts/__init__.py`. Перелік джерел `SourceSystem` теж переїхав сюди: `ingestion` і `documents` беруть його з `contracts`.

5. **Raw-моделі і мапери.** `ingestion/raw.py` і `ingestion/mapping.py`. Подивіться, як мапер 1С:
   - виймає ПДВ з ціни, якщо в замовленні `СумаВключаєПДВ: true`;
   - розпізнає ФОП: у 1С поле `ІПН` містить і 12-значний номер платника ПДВ, і 10-значний РНОКПП;
   - перетворює ставку `ПДВ20` на `VatRate.STANDARD`.

   Мапер «Вчасно» ділить копійки на 100 і розуміє, що 10 цифр у полі `owner_edrpou` означають ФОП.

6. **Пайплайн.** `ingestion/validation.py`:

   ```python
   import json
   from datetime import date
   from integration_platform.contracts import SourceSystem
   from integration_platform.ingestion import validate_document

   doc = json.load(open("testdata/vchasno/documents.json", encoding="utf-8"))["documents"][0]
   result = validate_document(SourceSystem.VCHASNO, doc, today=date(2026, 12, 28))
   result.outcome  # Outcome.VALIDATED
   result.quality  # [QualityIssue(code='vat_payer_not_confirmed', ...)]
   ```

   Змініть `doc["amount"] = 110000` і подивіться на `result.errors`: документ іде в карантин з причиною на рівні `business`.

7. **Налаштування.** `core/config.py`. Додайте до `.env` новий рядок `ENVIRONMENT=dev` з `.env.example`. Тепер `.env` читається автоматично, тож `--env-file` у команді запуску більше не обов'язковий:

   ```bash
   uv run uvicorn integration_platform.main:app --reload
   ```

   Спробуйте `ACCESS_TOKEN_EXPIRE_MINUTES=0` у `.env`: застосунок не стартує і пояснює чому.

8. **Тести.**

   ```bash
   uv run pytest tests/test_types.py tests/test_models.py tests/test_ingestion.py tests/test_settings.py -v
   ```

   `test_types.py` читає `testdata/dirty/cases.json` і створює тест на кожне «брудне» значення. Щоб додати кейс, достатньо дописати рядок у JSON.

## Стартова версія: напишіть ключовий код самі

У `main` лежить готовий код кроку. Щоб написати головні функції самостійно, створіть свою гілку і приберіть їх тіла:

```bash
git switch -c step-03-02   # назва гілки з таски 3.2
uv run python -m scripts.start_step 3
```

Сигнатури, декоратори й решта коду лишаються, а в кожній функції з'явиться `TODO` із завданням. Тести зараз падають, і це очікувано: ваша мета зробити їх зеленими.

| Порядок | Функція | Файл |
|---|---|---|
| 1 | `parse_amount`, `round_money` | `contracts/types.py` |
| 2 | `edrpou_check_digit`, `_validate_edrpou` | `contracts/types.py` |
| 3 | `InvoiceLine.amounts_add_up`, `_check_totals` | `contracts/models.py` |
| 4 | `invoice_from_vchasno` | `ingestion/mapping.py` |

```bash
uv run pytest tests/test_types.py tests/test_models.py tests/test_ingestion.py
```

Якщо тести API не запускаються з помилкою про ЄДРПОУ, перевірка коду ще має помилку: демо-документи створюються під час запуску застосунку. Вправи кроку робіть після цього.

Коли закінчите, порівняйте свій код з еталоном: `git fetch template`, потім `git diff template/main -- src/`. Підглянути один файл: `git show template/main:src/integration_platform/<шлях>`. (Якщо ви клонували сам репозиторій курсу, замість `template/main` пишіть `main`.) Почати спочатку: `git restore src/` (незбережені зміни в `src/` зникнуть). Комітьте, коли функції вже написані, щоб лінтер не заважав.

## Типові помилки

| Симптом | Причина | Як виправити |
|---|---|---|
| ЄДРПОУ `123458` замість `00123458` | Excel або JSON зберіг код як число | Тип `Edrpou` відмовляє; у джерелі формат колонки «Текстовий» |
| `Decimal('0.1000000000000000055511151231257827021181583404541015625')` | `Decimal(0.1)` з float | `Decimal(str(value))` або `parse_amount` |
| Валідатор моделі не бачить поля | `mode="before"` замість `"after"` | Для бізнес-правил `mode="after"`, там `self` уже перевірений |
| `Extra inputs are not permitted` | Мапер передав поле, якого немає в canonical | Виправити мапер, а не вимикати `extra="forbid"` |
| Тест бачить старі налаштування | `get_settings()` кешована | `Settings(_env_file=None)` у тесті або `get_settings.cache_clear()` |
| `Field required` для першої колонки CSV з Excel, хоча вона є | BOM на початку файла став частиною назви: `'\ufeffРахунок'` | `open(..., encoding="utf-8-sig")` |

## Перевір себе

```bash
uv run pytest          # усі passed; кілька skipped належать кроку 4
uv run ruff check .    # All checks passed!
```

`validate_document` для обох рахунків з `testdata/vchasno/documents.json` повертає `validated`, а для документа з виправленою сумою повертає `quarantined` з причиною.

## Що далі

[Крок 4](../step-04-testing/README.md) паралельний з цим: розберемо pytest детально (фікстури, параметризація, тести API) і доведемо тести до рівня, з яким можна писати конектори. Потім крок 5: конектори, які забиратимуть ці самі дані з 1С, «Вчасно» і M.E.Doc.

## Корисні посилання

- [Pydantic: Models](https://docs.pydantic.dev/latest/concepts/models/)
- [Pydantic: Validators](https://docs.pydantic.dev/latest/concepts/validators/)
- [Pydantic: Types, Annotated](https://docs.pydantic.dev/latest/concepts/types/)
- [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [Python: decimal](https://docs.python.org/3/library/decimal.html)
