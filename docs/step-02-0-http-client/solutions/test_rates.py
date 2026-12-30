from datetime import date
from decimal import Decimal

import httpx
import pytest
from rates import amount_in_uah, build_client, fetch_rates, to_dataframe

FRIDAY = {
    "exchangedate": "27.11.2026",
    "cc": "EUR",
    "rate": 49.4942,
    "units": 1,
    "rate_per_unit": 49.4942,
    "calcdate": "26.11.2026",
}


def mock_client(payload: object, status: int = 200) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=payload)

    return build_client(transport=httpx.MockTransport(handler))


def test_server_error_is_not_data() -> None:
    with mock_client({"error": "boom"}, status=500) as client, pytest.raises(httpx.HTTPStatusError):
        fetch_rates(client, "EUR", date(2026, 11, 24), date(2026, 11, 28))


def test_missing_date_uses_previous_rate() -> None:
    with mock_client([FRIDAY]) as client:
        rates = to_dataframe(fetch_rates(client, "EUR", date(2026, 11, 27), date(2026, 11, 27)))
    assert amount_in_uah(Decimal("1200.00"), "EUR", date(2026, 11, 28), rates) == Decimal(
        "59393.04"
    )


def test_no_rate_stops_the_calculation() -> None:
    with pytest.raises(LookupError):
        amount_in_uah(Decimal("1200.00"), "EUR", date(2026, 11, 28), to_dataframe([]))
