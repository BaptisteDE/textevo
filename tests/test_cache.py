from datetime import date
from unittest.mock import patch

import pandas as pd
import pytest

from data.cache import cache_path, get_weather_data, load_cache, save_cache

TODAY = date(2026, 8, 26)  # -> latest_available_date = 2026-08-20 (lag=6j)


def _df(dates, temps):
    return pd.DataFrame(
        {
            "date": pd.to_datetime(dates),
            "temperature_2m_mean": temps,
            "temperature_2m_max": [t + 5 for t in temps],
            "temperature_2m_min": [t - 5 for t in temps],
        }
    )


def test_cache_path_is_stable_for_rounded_coordinates(tmp_path):
    p1 = cache_path(44.8378, -0.5792, tmp_path, precision=2)
    p2 = cache_path(44.8351, -0.5799, tmp_path, precision=2)
    assert p1 == p2  # arrondis à 2 décimales -> même fichier


def test_save_and_load_cache_roundtrip(tmp_path):
    path = tmp_path / "weather_test.parquet"
    df = _df(["2020-01-01", "2020-01-02"], [10.0, 11.0])
    save_cache(df, path)
    loaded = load_cache(path)
    assert loaded is not None
    assert len(loaded) == 2


def test_load_cache_missing_file_returns_none(tmp_path):
    assert load_cache(tmp_path / "does_not_exist.parquet") is None


def test_load_cache_ignores_outdated_schema_missing_min_max(tmp_path):
    """Un cache écrit avant l'ajout de temperature_2m_max/min (ancien schéma)
    doit être ignoré, pour forcer un fetch complet plutôt que de garder
    silencieusement des colonnes manquantes."""
    path = tmp_path / "weather_old_schema.parquet"
    legacy_df = pd.DataFrame(
        {"date": pd.to_datetime(["2020-01-01"]), "temperature_2m_mean": [10.0]}
    )
    save_cache(legacy_df, path)
    assert load_cache(path) is None


@patch("data.cache.fetch_daily_temperature")
def test_get_weather_data_refetches_when_cache_has_outdated_schema(mock_fetch, tmp_path):
    path = cache_path(44.84, -0.58, tmp_path)
    legacy_df = pd.DataFrame(
        {"date": pd.to_datetime(["2020-01-01"]), "temperature_2m_mean": [10.0]}
    )
    save_cache(legacy_df, path)
    mock_fetch.return_value = _df(["1940-01-01", "1940-01-02"], [1.0, 2.0])

    result = get_weather_data(44.84, -0.58, tmp_path, history_start=date(1940, 1, 1), today=TODAY)

    mock_fetch.assert_called_once()
    assert "temperature_2m_max" in result.columns
    assert "temperature_2m_min" in result.columns


@patch("data.cache.fetch_daily_temperature")
def test_get_weather_data_fetches_full_history_when_no_cache(mock_fetch, tmp_path):
    mock_fetch.return_value = _df(["1940-01-01", "1940-01-02"], [1.0, 2.0])

    result = get_weather_data(44.84, -0.58, tmp_path, history_start=date(1940, 1, 1), today=TODAY)

    assert mock_fetch.call_count == 1
    called_start = mock_fetch.call_args.args[2]
    called_end = mock_fetch.call_args.args[3]
    assert called_start == date(1940, 1, 1)
    assert called_end == date(2026, 8, 20)  # latest_available_date(TODAY)
    assert len(result) == 2
    path = cache_path(44.84, -0.58, tmp_path)
    assert path.exists()


@patch("data.cache.fetch_daily_temperature")
def test_get_weather_data_skips_fetch_when_cache_already_covers_range(mock_fetch, tmp_path):
    path = cache_path(44.84, -0.58, tmp_path)
    # Cache "au-delà" de la plage requise -> pas de fetch nécessaire.
    save_cache(_df(["2026-08-31"], [15.0]), path)

    # history_start = date en cache : pas de backfill à faire non plus.
    result = get_weather_data(44.84, -0.58, tmp_path, history_start=date(2026, 8, 31), today=TODAY)

    mock_fetch.assert_not_called()
    assert len(result) == 1


@patch("data.cache.fetch_daily_temperature")
def test_get_weather_data_incremental_fetch_merges_with_existing(mock_fetch, tmp_path):
    path = cache_path(44.84, -0.58, tmp_path)
    save_cache(_df(["2020-01-01", "2020-01-02"], [1.0, 2.0]), path)
    mock_fetch.return_value = _df(["2020-01-02", "2020-01-03"], [2.5, 3.0])

    # history_start = date en cache : seul le fetch vers l'avant se déclenche.
    result = get_weather_data(44.84, -0.58, tmp_path, history_start=date(2020, 1, 1), today=TODAY)

    assert mock_fetch.call_count == 1
    # Dédoublonnage sur 'date' : la valeur la plus récente (2.5) l'emporte.
    row = result[result["date"] == pd.Timestamp("2020-01-02")].iloc[0]
    assert row["temperature_2m_mean"] == pytest.approx(2.5)
    assert len(result) == 3


@patch("data.cache.fetch_daily_temperature")
def test_get_weather_data_backfills_when_history_start_predates_cache(mock_fetch, tmp_path):
    """Reproduit le cas réel rencontré : un cache créé avec un historique
    plus court que `history_start` doit être complété en arrière, pas
    silencieusement conservé tel quel."""
    path = cache_path(44.84, -0.58, tmp_path)
    save_cache(_df(["2015-01-01", "2015-01-02"], [1.0, 2.0]), path)

    backfill_df = _df(["1940-01-01"], [-2.0])
    forward_df = _df(["2015-01-02", "2015-01-03"], [2.5, 3.0])
    mock_fetch.side_effect = [backfill_df, forward_df]

    result = get_weather_data(44.84, -0.58, tmp_path, history_start=date(1940, 1, 1), today=TODAY)

    assert mock_fetch.call_count == 2
    backfill_call_args = mock_fetch.call_args_list[0].args
    assert backfill_call_args[2] == date(1940, 1, 1)
    assert backfill_call_args[3] == date(2014, 12, 31)
    assert pd.Timestamp("1940-01-01") in result["date"].values
    assert len(result) == 4
