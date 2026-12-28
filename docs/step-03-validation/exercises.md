# Крок 3. Вправи

Розв'язки: [solutions/solutions.md](solutions/solutions.md). Кожна вправа перевіряється тестом у `tests/`.

## Базовий рівень

### Вправа 1. Одиниці виміру

У 1С одиниця записана як `шт`, у «Вчасно» як `шт.`, в Excel як `штука`, а в імпортних накладних як `pcs`. Додайте до `contracts/types.py` тип `Unit`, який зводить ці варіанти до одного (`шт`, `кг`, `год`), і використайте його в `InvoiceLine.unit`. Невідома одиниця має давати помилку.

**Очікуваний результат:** тест з параметрами `"шт"`, `"ШТ."`, `" штука "`, `"pcs"` отримує `"шт"`, а `"ящик"` дає `ValidationError` з текстом `unknown unit`.

<details>
<summary>Підказка</summary>

Словник псевдонімів і `Annotated[str, BeforeValidator(...)]`, як у `Edrpou`. Не забудьте `.strip().lower()`.
</details>

### Вправа 2. Сума з «грн»

Суми, скопійовані з PDF, приходять як `"1 234,56 грн"` або `"1234,56грн."`. Додайте ці два кейси в `testdata/dirty/cases.json` (розділ `money`, `valid: true`, `expected: "1234.56"`) і змініть `parse_amount`, щоб вони проходили.

**Очікуваний результат:** `uv run pytest tests/test_types.py` проходить з двома новими тестами, які з'явилися самі з JSON.

<details>
<summary>Підказка</summary>

`str.removesuffix`. Порядок має значення: спершу `"грн."`, потім `"грн"`.
</details>

### Вправа 3. Налаштування для конекторів

На кроці 5 конектор НБУ братиме адресу й таймаут з налаштувань. Додайте до `Settings` поля `nbu_base_url` (тип `HttpUrl`, за замовчуванням `https://bank.gov.ua`) і `request_timeout_seconds` (`float`, більше 0, не більше 60, за замовчуванням 10). Допишіть їх у `.env.example`.

**Очікуваний результат:** тест з `REQUEST_TIMEOUT_SECONDS=2.5` читає `2.5`; `REQUEST_TIMEOUT_SECONDS=0` і `NBU_BASE_URL=bank.gov.ua` дають `ValidationError`.

<details>
<summary>Підказка</summary>

`Field(default=10.0, gt=0, le=60)`. У тесті `monkeypatch.setenv(...)` і `Settings(_env_file=None)`, щоб ваш локальний `.env` не впливав на результат.
</details>

## Просунутий рівень

### Вправа 4. Податкова накладна з M.E.Doc

Напишіть мапер для `testdata/medoc/tax_invoice_77.xml`: XML → dict → raw-модель `MedocTaxInvoiceRaw` → канонічний `Invoice`. Покладіть код у `ingestion/medoc.py`.

**Очікуваний результат:** тест перевіряє номер `ПН-77`, дату `2026-12-01`, разом `18540.00`, ЄДРПОУ продавця `31234562` і суми двох рядків.

<details>
<summary>Підказка</summary>

- `xml.etree.ElementTree.fromstring(bytes)` сам прочитає кодування `windows-1251` з декларації XML, тому передавайте байти, а не рядок.
- Рядки таблиці мають атрибут `ROWNUM`: згрупуйте теги за ним у словники.
- Суми `15 450,00` розбере `Money`, дату `01122026` розбере `UaDate`. ПДВ рядка в XML немає, тож порахуйте його через `round_money`.
</details>
