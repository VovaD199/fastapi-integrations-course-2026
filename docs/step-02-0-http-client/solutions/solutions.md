# Крок 2·0. Розв'язки вправ

## Вправа 1

```python
from datetime import date

import pandas as pd

from scripts.nbu_rates import build_client, fetch_rates, to_dataframe

start, end = date(2026, 11, 24), date(2026, 11, 28)
with build_client() as client:
    frames = [to_dataframe(fetch_rates(client, code, start, end)) for code in ("EUR", "PLN")]

table = pd.concat(frames).pivot(index="exchangedate", columns="cc", values="rate")
print(table)
```

## Вправа 2

У `scripts/nbu_rates.py`:

```python
DAILY_PATH = "/NBUStatService/v1/statdirectory/exchange"


def fetch_daily(client: httpx.Client, on: date) -> list[dict]:
    """Return raw NBU records for all currencies on one date."""
    response = client.get(DAILY_PATH, params={"date": on.strftime("%Y%m%d"), "json": ""})
    response.raise_for_status()
    return response.json()
```

Тест:

```python
def test_fetch_daily_sends_date() -> None:
    seen: list[httpx.Request] = []
    with mock_client(load("all_2026-12-01_sample.json"), seen=seen) as client:
        records = fetch_daily(client, date(2026, 12, 1))

    assert seen[0].url.path == "/NBUStatService/v1/statdirectory/exchange"
    assert seen[0].url.params["date"] == "20261201"
    assert len(records) == 5
```

## Вправа 3

```python
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd


def amount_in_uah(
    amount: Decimal, currency: str, doc_date: date, rates_df: pd.DataFrame
) -> Decimal:
    known = rates_df[
        (rates_df["cc"] == currency) & (rates_df["exchangedate"] <= pd.Timestamp(doc_date))
    ]
    if known.empty:
        raise LookupError(f"no {currency} rate on or before {doc_date}")
    rate = Decimal(str(known.sort_values("exchangedate").iloc[-1]["rate"]))
    return (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
```

`Decimal(str(...))`, а не `Decimal(float)`: інакше в суму потрапить двійкова похибка float. Тест на дату без курсу: передайте `rates_df` без рядка за `doc_date` і перевірте, що використано курс попереднього дня.
