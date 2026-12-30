"""Tests for the NBU practice script. No real network: httpx.MockTransport serves recorded JSON."""

import json
from datetime import date
from pathlib import Path

import httpx
import pandas as pd
import pytest

from scripts.nbu_rates import build_client, fetch_rates, to_dataframe

FIXTURES = Path(__file__).parent / "fixtures" / "nbu"


def load(name: str) -> list[dict]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def mock_client(payload: object, status: int = 200, seen: list | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=payload)

    return build_client(transport=httpx.MockTransport(handler))


def test_fetch_rates_sends_expected_query() -> None:
    seen: list[httpx.Request] = []
    with mock_client(load("usd_2026-11-24_2026-11-28.json"), seen=seen) as client:
        records = fetch_rates(client, "USD", date(2026, 11, 24), date(2026, 11, 28))

    assert len(records) == 5
    params = seen[0].url.params
    assert seen[0].url.path == "/NBU_Exchange/exchange_site"
    assert params["start"] == "20261124"
    assert params["end"] == "20261128"
    assert params["valcode"] == "usd"
    assert params["sort"] == "exchangedate"
    assert params["order"] == "asc"
    assert "json" in params  # without it NBU answers with XML


def test_fetch_rates_raises_on_server_error() -> None:
    with mock_client({"error": "boom"}, status=500) as client, pytest.raises(httpx.HTTPStatusError):
        fetch_rates(client, "USD", date(2026, 11, 24), date(2026, 11, 28))


def test_fetch_rates_rejects_reversed_range() -> None:
    with mock_client([]) as client, pytest.raises(ValueError):
        fetch_rates(client, "USD", date(2026, 11, 28), date(2026, 11, 24))


def test_to_dataframe_types_and_order() -> None:
    records = load("usd_2026-11-24_2026-11-28.json")
    df = to_dataframe(records[::-1])  # the order of the answer is not our order

    assert list(df.columns) == ["exchangedate", "cc", "rate", "calcdate"]
    assert pd.api.types.is_datetime64_any_dtype(df["exchangedate"])
    assert df["exchangedate"].iloc[0] == pd.Timestamp("2026-11-24")
    assert df["rate"].iloc[1] == pytest.approx(45.3541)

    # 01.12 is the first of December: without an explicit format pandas reads 12 January.
    december = to_dataframe([records[0] | {"exchangedate": "01.12.2026"}])
    assert december["exchangedate"].iloc[0] == pd.Timestamp("2026-12-01")


def test_weekend_rate_repeats_last_calculation() -> None:
    """28.11.2026 is a Saturday: NBU repeats the rate calculated on 26.11."""
    df = to_dataframe(load("usd_2026-11-24_2026-11-28.json"))
    saturday = df[df["exchangedate"] == pd.Timestamp("2026-11-28")].iloc[0]

    assert saturday["calcdate"] == pd.Timestamp("2026-11-26")
    assert saturday["rate"] == df["rate"].iloc[3]


def test_to_dataframe_handles_daily_endpoint_shape() -> None:
    """The daily endpoint has no calcdate and sometimes special=null: missing columns become NaN."""
    df = to_dataframe(load("all_2026-12-01_sample.json"))

    assert len(df) == 5
    assert df["calcdate"].isna().all()

    # The range endpoint quotes the yen per 10 units; our rate is always per one unit.
    yen = {"exchangedate": "24.11.2026", "cc": "JPY", "rate": 2.8336, "units": 10}
    df = to_dataframe([yen | {"rate_per_unit": 0.28336, "calcdate": "23.11.2026"}])
    assert df["rate"].iloc[0] == pytest.approx(0.28336)


def test_to_dataframe_empty() -> None:
    assert to_dataframe([]).empty
