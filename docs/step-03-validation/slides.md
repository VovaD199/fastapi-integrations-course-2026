---
marp: true
paginate: true
---

# Крок 3. Валідація та моделі
Pydantic v2 для «брудних» даних українського обліку

---

## Мета і результат

- Типи: ЄДРПОУ, РНОКПП, IBAN, гроші, дати
- Моделі: `Counterparty`, `Invoice`, `InvoiceLine`, `PurchaseOrder`, `StockMovement`
- Три рівні перевірки: `validated` або `quarantined`
- Налаштування через `pydantic-settings`
- Спільні тестові дані `testdata/`

---

## Де ми в архітектурі

Джерела → конектори → **raw → мапер → canonical** → БД → аналітика / AI-агент

Лише мапер знає, що 1С пише `КодПоЄДРПОУ`, а «Вчасно» шле копійки

---

## Кастомний тип

```python
Edrpou = Annotated[str, BeforeValidator(_validate_edrpou)]


class Counterparty(CanonicalModel):
    edrpou: Edrpou | None = None
```

`123458` → помилка: нулі вже загублені
`" 0012 3458 "` → `"00123458"`, контрольна цифра перевірена

---

## Гроші: `Decimal`

```python
>>> 0.1 + 0.2
0.30000000000000004
```

`Money`: `"1 234,56"` → `Decimal("1234.56")`, у JSON `"1234.56"`
Округлення лише через `round_money` (`ROUND_HALF_UP`)

---

## Цифри мають сходитися

```python
@model_validator(mode="after")
def amounts_add_up(self) -> Self:
    if self.amount + self.vat != self.total:
        raise ValueError("amount + VAT != total")
    return self
```

Допуск в 1 копійку для ПДВ · ціна за одиницю: `UnitPrice`, 6 знаків

---

## Raw і canonical

| | Raw | Canonical |
|---|---|---|
| Поля | як у джерела (`alias`) | наші |
| Зайві поля | ігноруємо | помилка |
| Суми | як прийшли | `Money` |
| Де | `ingestion/raw.py` | `contracts/models.py` |

---

## Три рівні перевірки

| Рівень | Приклад | Результат |
|---|---|---|
| Схема | немає `number` | карантин |
| Бізнес-правила | суми не сходяться, ПДВ 18 % | карантин |
| Якість | дата в майбутньому, немає замовлення | перевірено + попередження |

---

## Налаштування

```python
class Settings(BaseSettings):
    jwt_secret_key: SecretStr = Field(default=SecretStr(DEV_JWT_SECRET), min_length=32)
    access_token_expire_minutes: int = Field(30, ge=1)
```

Неправильний `.env` зупиняє старт · `SecretStr` ховає секрет

---

## Типові помилки

- `Decimal(0.1)` замість `Decimal("0.1")`
- `field_validator` для правила з кількох полів
- ЄДРПОУ як число з Excel
- BOM у CSV псує назву першої колонки → `encoding="utf-8-sig"`

---

## Що далі

**Крок 4**: pytest глибше: фікстури, параметризація, тести API на цих самих даних
