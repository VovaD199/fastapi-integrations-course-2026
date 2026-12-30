"""How much is an invoice of 1200 EUR dated 28.11.2026 in UAH?"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import httpx
import pandas as pd

COLUMNS = ["exchangedate", "cc", "rate", "calcdate"]


def build_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        base_url="https://bank.gov.ua", timeout=httpx.Timeout(10.0), transport=transport
    )


def fetch_rates(client: httpx.Client, valcode: str, start: date, end: date) -> list[dict]:
    if start > end:
        raise ValueError(f"start {start} is after end {end}")
    params = {
        "start": start.strftime("%Y%m%d"),
        "end": end.strftime("%Y%m%d"),
        "valcode": valcode.lower(),
        "sort": "exchangedate",
        "order": "asc",
        "json": "",
    }
    response = client.get("/NBU_Exchange/exchange_site", params=params)
    response.raise_for_status()
    records = response.json()
    if not isinstance(records, list):
        raise ValueError(f"unexpected NBU response: {records!r}")
    return records


def to_dataframe(records: list[dict]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame.from_records(records)
    if "rate_per_unit" in df.columns:
        df["rate"] = df["rate_per_unit"]
    df = df.reindex(columns=COLUMNS)
    for col in ("exchangedate", "calcdate"):
        df[col] = pd.to_datetime(df[col], format="%d.%m.%Y")
    df["rate"] = pd.to_numeric(df["rate"])
    return df.sort_values("exchangedate").reset_index(drop=True)


def amount_in_uah(amount: Decimal, currency: str, doc_date: date, rates: pd.DataFrame) -> Decimal:
    known = rates[(rates["cc"] == currency) & (rates["exchangedate"] <= pd.Timestamp(doc_date))]
    if known.empty:
        raise LookupError(f"no {currency} rate on or before {doc_date}")
    rate = Decimal(str(known.sort_values("exchangedate").iloc[-1]["rate"]))
    return (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


if __name__ == "__main__":
    with build_client() as client:
        rates = to_dataframe(fetch_rates(client, "EUR", date(2026, 11, 24), date(2026, 11, 28)))
    print(rates.to_string(index=False))
    print(amount_in_uah(Decimal("1200.00"), "EUR", date(2026, 11, 28), rates))  # 59393.04
