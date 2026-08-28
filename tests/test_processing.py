from datetime import date

import numpy as np
import pandas as pd
import pytest

from data.processing import (
    WEEKS_PER_YEAR,
    build_current_series,
    build_historical_matrix,
    compute_stats,
    rotated_week_order,
    week_index,
    weekly_aggregate,
)


def test_week_index_bounds_non_leap_year():
    assert week_index(date(2025, 1, 1)) == 0
    assert week_index(date(2025, 12, 31)) == WEEKS_PER_YEAR - 1


def test_week_index_bounds_leap_year():
    assert week_index(date(2024, 1, 1)) == 0
    assert week_index(date(2024, 12, 31)) == WEEKS_PER_YEAR - 1


def test_week_index_never_exceeds_last_bin():
    for d in (date(2025, 12, 25), date(2025, 12, 31), date(2024, 12, 31)):
        assert 0 <= week_index(d) <= WEEKS_PER_YEAR - 1


def test_rotated_week_order_ends_on_reference_week():
    reference_date = date(2026, 8, 26)
    order = rotated_week_order(reference_date)
    assert len(order) == WEEKS_PER_YEAR
    assert order[-1] == week_index(reference_date)
    assert sorted(order) == list(range(WEEKS_PER_YEAR))


def test_weekly_aggregate_groups_by_year_and_week():
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-08"]),
            "temperature_2m_mean": [10.0, 12.0, 20.0],
        }
    )
    result = weekly_aggregate(df)
    row0 = result[(result["year"] == 2020) & (result["week_index"] == 0)].iloc[0]
    assert row0["temperature"] == pytest.approx(11.0)
    assert row0["count"] == 2
    row1 = result[(result["year"] == 2020) & (result["week_index"] == 1)].iloc[0]
    assert row1["temperature"] == pytest.approx(20.0)


def test_weekly_aggregate_empty_input():
    df = pd.DataFrame(columns=["date", "temperature_2m_mean"])
    result = weekly_aggregate(df)
    assert result.empty
    assert list(result.columns) == ["year", "week_index", "temperature", "count"]


def test_weekly_aggregate_max_mode_uses_daily_max_column_not_daily_mean():
    """Le maximum hebdomadaire doit venir du pic journalier réel
    (temperature_2m_max), pas du maximum de la moyenne journalière : sinon
    une vague de chaleur à 40°C (max) mais 22°C (moyenne) ce jour-là
    ressortirait à 22°C au lieu de 40°C."""
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2020-01-01", "2020-01-02"]),
            "temperature_2m_mean": [20.0, 22.0],
            "temperature_2m_max": [25.0, 40.0],
            "temperature_2m_min": [15.0, 16.0],
        }
    )
    result = weekly_aggregate(df, agg_mode="max")
    row0 = result[(result["year"] == 2020) & (result["week_index"] == 0)].iloc[0]
    assert row0["temperature"] == pytest.approx(40.0)
    assert row0["count"] == 2


def test_weekly_aggregate_min_mode_uses_daily_min_column_not_daily_mean():
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2020-01-01", "2020-01-02"]),
            "temperature_2m_mean": [20.0, 22.0],
            "temperature_2m_max": [25.0, 40.0],
            "temperature_2m_min": [15.0, 16.0],
        }
    )
    result = weekly_aggregate(df, agg_mode="min")
    row0 = result[(result["year"] == 2020) & (result["week_index"] == 0)].iloc[0]
    assert row0["temperature"] == pytest.approx(15.0)


def test_weekly_aggregate_invalid_mode_raises():
    df = pd.DataFrame({"date": pd.to_datetime(["2020-01-01"]), "temperature_2m_mean": [10.0]})
    with pytest.raises(ValueError):
        weekly_aggregate(df, agg_mode="median")


def _synthetic_weekly_df(years, base_temp=10.0):
    """Un DataFrame agrégé hebdo avec `count`=7 pour toutes les semaines de
    chaque année listée, température = base_temp + année (pour distinguer)."""
    rows = []
    for year in years:
        for w in range(WEEKS_PER_YEAR):
            rows.append(
                {"year": year, "week_index": w, "temperature": base_temp + year, "count": 7}
            )
    return pd.DataFrame(rows)


def test_build_current_series_switches_between_years():
    reference_date = date(2026, 8, 26)
    cur = week_index(reference_date)
    weekly_df = _synthetic_weekly_df([2025, 2026])

    current = build_current_series(weekly_df, reference_date)

    assert len(current) == WEEKS_PER_YEAR
    # Dernière position = semaine courante -> année en cours.
    last_row = current.iloc[-1]
    assert last_row["week_index"] == cur
    assert last_row["year"] == 2026
    assert last_row["temperature"] == pytest.approx(10.0 + 2026)

    # Première position = semaine pas encore atteinte cette année -> année précédente.
    first_row = current.iloc[0]
    assert first_row["year"] == 2025
    assert first_row["temperature"] == pytest.approx(10.0 + 2025)


def test_build_current_series_missing_data_is_nan():
    reference_date = date(2026, 8, 26)
    weekly_df = _synthetic_weekly_df([2025, 2026])
    # Supprime la donnée de la semaine courante 2026 (ex. pas encore reçue).
    cur = week_index(reference_date)
    weekly_df = weekly_df[~((weekly_df["year"] == 2026) & (weekly_df["week_index"] == cur))]

    current = build_current_series(weekly_df, reference_date)
    assert np.isnan(current.iloc[-1]["temperature"])


def test_build_historical_matrix_excludes_current_year():
    reference_date = date(2026, 8, 26)
    weekly_df = _synthetic_weekly_df([2024, 2025, 2026])

    matrix = build_historical_matrix(weekly_df, reference_date)

    assert 2026 not in matrix.index
    assert set(matrix.index) == {2024, 2025}
    assert list(matrix.columns) == list(range(WEEKS_PER_YEAR))


def test_build_historical_matrix_filters_low_coverage_year():
    reference_date = date(2026, 8, 26)
    weekly_df = _synthetic_weekly_df([2024, 2025])
    # Année 2024 : ne garder que 10 des 52 semaines -> couverture insuffisante.
    keep = weekly_df[(weekly_df["year"] == 2025)]
    sparse = weekly_df[(weekly_df["year"] == 2024)].iloc[:10]
    weekly_df = pd.concat([keep, sparse], ignore_index=True)

    matrix = build_historical_matrix(weekly_df, reference_date, min_week_coverage=0.9)

    assert 2024 not in matrix.index
    assert 2025 in matrix.index


def test_compute_stats_mean_and_percentiles():
    matrix = pd.DataFrame(
        {pos: [10.0, 20.0, 30.0] for pos in range(WEEKS_PER_YEAR)},
        index=[2023, 2024, 2025],
    )
    stats = compute_stats(matrix)
    assert stats["mean"].iloc[0] == pytest.approx(20.0)
    assert stats["p5"].iloc[0] <= stats["mean"].iloc[0] <= stats["p95"].iloc[0]


def test_compute_stats_empty_matrix_returns_nan():
    stats = compute_stats(pd.DataFrame())
    assert len(stats) == WEEKS_PER_YEAR
    assert stats["mean"].isna().all()
