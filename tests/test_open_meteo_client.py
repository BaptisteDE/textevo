from datetime import date
from unittest.mock import MagicMock, patch

import pytest

from data.open_meteo_client import OpenMeteoError, fetch_daily_temperature, latest_available_date


def _mock_response(status_code=200, json_payload=None, text=""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_payload or {}
    resp.text = text
    return resp


def test_latest_available_date_applies_lag():
    today = date(2026, 8, 26)
    assert latest_available_date(today, lag_days=6) == date(2026, 8, 20)


def test_fetch_daily_temperature_returns_empty_df_when_start_after_end():
    df = fetch_daily_temperature(44.84, -0.58, date(2026, 1, 10), date(2026, 1, 1))
    assert df.empty


@patch("requests.Session.get")
def test_fetch_daily_temperature_parses_valid_payload(mock_get):
    payload = {
        "daily": {
            "time": ["2020-01-01", "2020-01-02"],
            "temperature_2m_mean": [5.5, 6.5],
            "temperature_2m_max": [9.0, 10.0],
            "temperature_2m_min": [2.0, 3.0],
        }
    }
    mock_get.return_value = _mock_response(200, payload)

    df = fetch_daily_temperature(44.84, -0.58, date(2020, 1, 1), date(2020, 1, 2))

    assert list(df["temperature_2m_mean"]) == [5.5, 6.5]
    assert list(df["temperature_2m_max"]) == [9.0, 10.0]
    assert list(df["temperature_2m_min"]) == [2.0, 3.0]
    assert len(df) == 2
    mock_get.assert_called_once()


@patch("requests.Session.get")
def test_fetch_daily_temperature_raises_when_a_variable_is_missing(mock_get):
    payload = {
        "daily": {
            "time": ["2020-01-01"],
            "temperature_2m_mean": [5.5],
            # temperature_2m_max / temperature_2m_min manquants
        }
    }
    mock_get.return_value = _mock_response(200, payload)

    with pytest.raises(OpenMeteoError):
        fetch_daily_temperature(44.84, -0.58, date(2020, 1, 1), date(2020, 1, 1))


@patch("requests.Session.get")
def test_fetch_daily_temperature_raises_on_4xx(mock_get):
    mock_get.return_value = _mock_response(400, text="Invalid latitude")

    with pytest.raises(OpenMeteoError):
        fetch_daily_temperature(999, -0.58, date(2020, 1, 1), date(2020, 1, 2))


@patch("requests.Session.get")
def test_fetch_daily_temperature_raises_on_malformed_payload(mock_get):
    mock_get.return_value = _mock_response(200, {"unexpected": "shape"})

    with pytest.raises(OpenMeteoError):
        fetch_daily_temperature(44.84, -0.58, date(2020, 1, 1), date(2020, 1, 2))
