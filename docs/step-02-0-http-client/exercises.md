# Крок 2·0. Вправи

Розв'язки: [solutions/solutions.md](solutions/solutions.md).

## Базовий рівень

### Вправа 1. Порівняння валют

Отримайте курси EUR і PLN за 24–28.11.2026 і зведіть їх в одну таблицю: рядок на дату, колонки `EUR` і `PLN`.

**Очікуваний результат:** DataFrame з 5 рядками і двома колонками курсів.

<details>
<summary>Підказка</summary>

Викличте `fetch_rates` двічі, об'єднайте через `pd.concat`, потім `pivot(index="exchangedate", columns="cc", values="rate")`.
</details>

### Вправа 2. Курси всіх валют на дату

Додайте до `scripts/nbu_rates.py` функцію `fetch_daily(client, on: date) -> list[dict]`, яка використовує ендпоінт `/NBUStatService/v1/statdirectory/exchange`. Напишіть для неї тест на фікстурі `tests/fixtures/nbu/all_2026-12-01_sample.json`.

**Очікуваний результат:** тест перевіряє параметр `date=20261201` у запиті і 5 записів у відповіді.

<details>
<summary>Підказка</summary>

Скопіюйте `test_fetch_rates_sends_expected_query` і змініть шлях та параметри.
</details>

## Просунутий рівень

### Вправа 3. Сума рахунку в гривнях

Рахунок від постачальника виставлено 28.11.2026 на 1200.00 EUR. Напишіть функцію `amount_in_uah(amount, currency, doc_date, rates_df)`, яка повертає суму в гривнях за курсом НБУ на дату документа. Якщо на дату документа курсу немає, береться останній відомий курс до цієї дати.

**Очікуваний результат:** тест, де для дати без курсу береться попередній, проходить; сума округлена до копійок.

<details>
<summary>Підказка</summary>

Відфільтруйте `rates_df` до `exchangedate <= doc_date`, візьміть останній рядок. Для грошей використайте `Decimal` і `quantize(Decimal("0.01"))`; детально Decimal розберемо на кроці 3.
</details>
