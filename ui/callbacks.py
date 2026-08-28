"""Callback Dash orchestrant : fetch/cache -> agrégation -> statistiques -> figure."""
from __future__ import annotations

from datetime import date

import plotly.graph_objects as go
from dash import Dash, Input, Output, State

import config
from data.cache import get_weather_data
from data.open_meteo_client import OpenMeteoError
from data.processing import (
    DEFAULT_WEEKLY_AGG_MODE,
    WEEKLY_AGG_MODES,
    build_current_series,
    build_historical_matrix,
    compute_stats,
    weekly_aggregate,
)
from ui.figure import build_figure


def register_callbacks(app: Dash) -> None:
    @app.callback(
        Output("temperature-graph", "figure"),
        Output("status-message", "children"),
        Input("submit-button", "n_clicks"),
        State("lat-input", "value"),
        State("lon-input", "value"),
        State("agg-mode-dropdown", "value"),
        prevent_initial_call=False,
    )
    def update_graph(_n_clicks, lat, lon, agg_mode):
        if lat is None or lon is None:
            return go.Figure(), "Veuillez renseigner une latitude et une longitude."
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            return go.Figure(), "Latitude/longitude hors des bornes valides."

        agg_mode = agg_mode or DEFAULT_WEEKLY_AGG_MODE

        reference_date = date.today()

        try:
            daily_df = get_weather_data(
                lat=lat,
                lon=lon,
                cache_dir=config.CACHE_DIR,
                history_start=date(config.HISTORY_START_YEAR, 1, 1),
                coord_precision=config.CACHE_COORD_PRECISION,
                today=reference_date,
            )
        except OpenMeteoError as exc:
            return go.Figure(), f"Erreur lors de la récupération des données Open-Meteo : {exc}"

        if daily_df.empty:
            return go.Figure(), "Aucune donnée disponible pour ce lieu."

        weekly_df = weekly_aggregate(daily_df, agg_mode=agg_mode)
        historical_matrix = build_historical_matrix(
            weekly_df,
            reference_date,
            min_days_historical=config.MIN_DAYS_HISTORICAL,
            min_week_coverage=config.MIN_WEEK_COVERAGE,
        )
        stats_df = compute_stats(historical_matrix)
        current_df = build_current_series(weekly_df, reference_date)

        agg_mode_label = dict(WEEKLY_AGG_MODES).get(agg_mode, agg_mode)
        fig = build_figure(historical_matrix, stats_df, current_df, reference_date, agg_mode_label)

        last_date = daily_df["date"].max().date()
        n_years = len(historical_matrix)
        status = (
            f"Lieu : {lat:.2f}, {lon:.2f} — dernières données disponibles : "
            f"{last_date.isoformat()} — {n_years} année(s) historique(s) utilisée(s)."
        )
        return fig, status
