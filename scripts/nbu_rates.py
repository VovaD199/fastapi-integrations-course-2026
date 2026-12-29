"""Fetch official UAH exchange rates from the National Bank of Ukraine (NBU) into pandas.

Step 2·0 practice: we are an HTTP *client* here. Run:

    uv run python -m scripts.nbu_rates --valcode USD --start 2026-11-24 --end 2026-11-28
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import httpx
import pandas as pd

NBU_BASE_URL = "https://bank.gov.ua"
RANGE_PATH = "/NBU_Exchange/exchange_site"
TIMEOUT = httpx.Timeout(10.0)


def build_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    """Create an HTTP client. Tests pass a mock transport instead of the real network."""
    return httpx.Client(base_url=NBU_BASE_URL, timeout=TIMEOUT, transport=transport)


def fetch_rates(client: httpx.Client, valcode: str, start: date, end: date) -> list[dict]:
    """Return raw NBU records for one currency over a date range (inclusive)."""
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
    response = client.get(RANGE_PATH, params=params)
    response.raise_for_status()
    records = response.json()
    if not isinstance(records, list):
        raise ValueError(f"unexpected NBU response: {records!r}")
    return records


def to_dataframe(records: list[dict]) -> pd.DataFrame:
    """Turn raw records into a tidy table: one row per date, typed columns."""
    columns = ["exchangedate", "cc", "rate", "calcdate"]
    if not records:
        return pd.DataFrame(columns=columns)
    df = pd.DataFrame.from_records(records)
    if "rate_per_unit" in df.columns:  # e.g. the range endpoint quotes the yen per 10 units
        df["rate"] = df["rate_per_unit"]
    df = df.reindex(columns=columns)
    for col in ("exchangedate", "calcdate"):
        df[col] = pd.to_datetime(df[col], format="%d.%m.%Y")
    df["rate"] = pd.to_numeric(df["rate"])
    return df.sort_values("exchangedate").reset_index(drop=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="NBU exchange rates to CSV")
    parser.add_argument("--valcode", default="USD", help="currency code, e.g. USD, EUR, PLN")
    parser.add_argument("--start", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    parser.add_argument("--end", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    parser.add_argument("--out", type=Path, default=Path("data/local/nbu_rates.csv"))
    args = parser.parse_args(argv)

    with build_client() as client:
        df = to_dataframe(fetch_rates(client, args.valcode, args.start, args.end))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(df.to_string(index=False))
    print(f"\nSaved {len(df)} rows to {args.out}")


if __name__ == "__main__":
    main()
