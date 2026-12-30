# Крок 3. Розв'язки вправ

Усі розв'язки перевірено: з ними `uv run pytest` проходить разом з тестами вправ.

## Вправа 1. Одиниці виміру

`contracts/types.py`:

```python
UNIT_ALIASES = {
    "шт": "шт",
    "шт.": "шт",
    "штука": "шт",
    "штук": "шт",
    "pcs": "шт",
    "кг": "кг",
    "кг.": "кг",
    "кілограм": "кг",
    "год": "год",
    "год.": "год",
    "година": "год",
}


def _validate_unit(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("unit must be a string")
    unit = UNIT_ALIASES.get(value.strip().lower())
    if unit is None:
        raise ValueError(f"unknown unit: {value!r}")
    return unit


Unit = Annotated[str, BeforeValidator(_validate_unit)]
```

Експортуйте `Unit` з `contracts/__init__.py` і змініть поле в `InvoiceLine`:

```python
    unit: Unit = "шт"
```

Тест `tests/test_units.py`:

```python
import pytest
from pydantic import ValidationError

from integration_platform.contracts import InvoiceLine

LINE = {
    "name": "Фільтр",
    "quantity": "1",
    "price": "1",
    "amount": "1",
    "vat_rate": "exempt",
    "vat": "0",
    "total": "1",
}


@pytest.mark.parametrize("raw", ["шт", "ШТ.", " штука ", "pcs"])
def test_unit_aliases(raw: str) -> None:
    assert InvoiceLine.model_validate(LINE | {"unit": raw}).unit == "шт"


def test_unknown_unit() -> None:
    with pytest.raises(ValidationError, match="unknown unit"):
        InvoiceLine.model_validate(LINE | {"unit": "ящик"})
```

Чому словник, а не регулярний вираз: список одиниць короткий, і бухгалтер може його прочитати й доповнити. Невідому одиницю краще відправити в карантин, ніж вгадувати.

## Вправа 2. Сума з «грн»

У `testdata/dirty/cases.json`, розділ `money`:

```json
{"input": "1 234,56 грн", "valid": true, "expected": "1234.56", "note": "currency suffix from a PDF"},
{"input": "1234,56грн.", "valid": true, "expected": "1234.56", "note": "suffix with a dot"},
{"input": "1,000 грн", "valid": false, "note": "still ambiguous with a suffix"},
```

У `contracts/types.py` очищення рядка виносимо в одну функцію:

```python
def _clean_amount(value: str) -> str:
    return _SPACES.sub("", value).removesuffix("грн.").removesuffix("грн")
```

У `parse_amount`:

```python
    text = _clean_amount(value)
```

У `parse_money`:

```python
    if isinstance(value, str) and re.search(r"[.,]\d{3,}$", _clean_amount(value)):
```

Пробіли вже прибрані, тож `"1 234,56 грн"` перетворюється на `"1234,56грн"`. Якби спершу знімали `"грн"`, то в `"1234,56грн."` лишилася б крапка, і рядок став би неоднозначним.

Чому змінюємо обидві функції: `parse_money` шукає три знаки після коми **в кінці** рядка. Якщо навчити позначки лише `parse_amount`, то в `"1,000 грн"` кінцем буде `грн`, перевірка нічого не помітить, і тисяча гривень стане однією.

## Вправа 3. Налаштування для конекторів

`core/config.py`:

```python
from pydantic import Field, HttpUrl, SecretStr


class Settings(BaseSettings):
    ...
    nbu_base_url: HttpUrl = HttpUrl("https://bank.gov.ua")
    request_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
```

`.env.example`:

```bash
NBU_BASE_URL=https://bank.gov.ua
REQUEST_TIMEOUT_SECONDS=10
```

Тест:

```python
def test_new_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "2.5")
    settings = Settings(_env_file=None)
    assert settings.request_timeout_seconds == 2.5
    assert str(settings.nbu_base_url) == "https://bank.gov.ua/"


@pytest.mark.parametrize(
    ("name", "value"), [("REQUEST_TIMEOUT_SECONDS", "0"), ("NBU_BASE_URL", "bank.gov.ua")]
)
def test_bad_new_settings(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
```

Зверніть увагу: `HttpUrl` додає `/` у кінці адреси. Будуючи шлях, використовуйте `httpx.URL(...).join(...)` або `base_url` клієнта, а не склеювання рядків.

## Вправа 4. Податкова накладна з M.E.Doc

`ingestion/medoc.py`:

```python
"""M.E.Doc tax invoice XML → canonical Invoice."""

import xml.etree.ElementTree as ET
from decimal import Decimal

from pydantic import Field

from integration_platform.contracts import (
    ExternalRef,
    Invoice,
    InvoiceLine,
    SourceSystem,
    parse_amount,
    parse_money,
    round_money,
)
from integration_platform.ingestion.raw import RawModel


class MedocLineRaw(RawModel):
    name: str = Field(alias="RXXXXG3S")
    unit: str = Field(alias="RXXXXG4S")
    quantity: str = Field(alias="RXXXXG5")
    price: str = Field(alias="RXXXXG6")
    vat_rate: str = Field(alias="RXXXXG008")
    amount: str = Field(alias="RXXXXG10")


class MedocTaxInvoiceRaw(RawModel):
    date: str = Field(alias="HFILL")
    number: str = Field(alias="HNUM")
    seller_name: str = Field(alias="HNAMESEL")
    seller_vat_number: str = Field(alias="HKSEL")
    seller_edrpou: str = Field(alias="HTINSEL")
    buyer_name: str = Field(alias="HNAMEBUY")
    buyer_vat_number: str = Field(alias="HKBUY")
    buyer_edrpou: str = Field(alias="HTINBUY")
    amount: str = Field(alias="R01G7")
    vat: str = Field(alias="R03G11")
    total: str = Field(alias="R04G11")
    lines: list[MedocLineRaw]


def parse_medoc_xml(content: bytes) -> dict:
    """XML → dict for the raw model. ElementTree reads the windows-1251 declaration itself."""
    body = ET.fromstring(content).find("DECLARBODY")
    header: dict = {}
    rows: dict[str, dict[str, str]] = {}
    for element in body:
        if "ROWNUM" in element.attrib:
            rows.setdefault(element.attrib["ROWNUM"], {})[element.tag] = element.text or ""
        else:
            header[element.tag] = element.text or ""
    return header | {"lines": [rows[key] for key in sorted(rows, key=int)]}


def invoice_from_medoc(raw: MedocTaxInvoiceRaw) -> Invoice:
    lines = []
    for line in raw.lines:
        amount = parse_money(line.amount)
        vat = round_money(amount * Decimal(line.vat_rate) / 100)
        lines.append(
            InvoiceLine(
                name=line.name,
                quantity=parse_amount(line.quantity),
                unit=line.unit,
                price=line.price,
                amount=amount,
                vat_rate=line.vat_rate,
                vat=vat,
                total=amount + vat,
            )
        )
    return Invoice.model_validate(
        {
            "number": f"ПН-{raw.number}",
            "doc_date": raw.date,
            "seller": {
                "name": raw.seller_name,
                "edrpou": raw.seller_edrpou,
                "vat_number": raw.seller_vat_number,
                "vat_payer": True,
            },
            "buyer": {
                "name": raw.buyer_name,
                "edrpou": raw.buyer_edrpou,
                "vat_number": raw.buyer_vat_number,
                "vat_payer": True,
            },
            "lines": lines,
            "amount": raw.amount,
            "vat": raw.vat,
            "total": raw.total,
            "ref": ExternalRef(source_system=SourceSystem.MEDOC, external_id=f"J12-{raw.number}"),
        }
    )
```

Тест `tests/test_medoc.py`:

```python
from decimal import Decimal

from integration_platform.ingestion.medoc import (
    MedocTaxInvoiceRaw,
    invoice_from_medoc,
    parse_medoc_xml,
)


def test_medoc_tax_invoice(testdata):
    raw = MedocTaxInvoiceRaw.model_validate(
        parse_medoc_xml((testdata / "medoc" / "tax_invoice_77.xml").read_bytes())
    )
    invoice = invoice_from_medoc(raw)
    assert invoice.number == "ПН-77"
    assert invoice.doc_date.isoformat() == "2026-12-01"
    assert invoice.total == Decimal("18540.00")
    assert invoice.seller.edrpou == "31234562"
    assert [line.amount for line in invoice.lines] == [Decimal("12050.00"), Decimal("3400.00")]
```

Що тут важливо:

- `ET.fromstring` отримує байти, тож кодування `windows-1251` береться з декларації. Якщо спершу зробити `.decode("utf-8")`, кирилиця зламається.
- У XML немає ПДВ рядка, тож мапер рахує його сам. Модель `Invoice` потім перевіряє, що сума ПДВ рядків дорівнює `R03G11`: якщо M.E.Doc округлив інакше, ми це побачимо.
- Номер `77` перетворюється на `ПН-77`, щоб збігатися з тим, як документ записаний в обліку. Таке правило варто узгодити з бухгалтерією і зафіксувати тестом.

## Вправа 5

```python
"""Reconciliation of an ERP order with the supplier's invoice."""

from integration_platform.contracts import TOLERANCE, Invoice, PurchaseOrder


def reconcile(order: PurchaseOrder, invoice: Invoice) -> list[str]:
    expected = {line.name: line for line in order.lines}
    actual = {line.name: line for line in invoice.lines}
    problems = [f"{name}: немає в рахунку" for name in expected.keys() - actual.keys()]
    problems += [f"{name}: немає в замовленні" for name in actual.keys() - expected.keys()]
    for name in expected.keys() & actual.keys():
        want, got = expected[name], actual[name]
        if want.quantity != got.quantity:
            problems.append(f"{name}: кількість {got.quantity}, а замовляли {want.quantity}")
        if abs(want.amount - got.amount) > TOLERANCE:
            problems.append(f"{name}: сума {got.amount}, а в замовленні {want.amount}")
    return sorted(problems)
```

Зіставлення за назвою є спрощенням: два однакові товари в різних рядках словник зіллє, а назви в постачальника часто відрізняються. У справжній системі зіставляють за кодом товару, а коди пов'язують довідником відповідностей.
