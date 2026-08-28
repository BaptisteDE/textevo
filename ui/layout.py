"""Layout Dash : saisie lat/lon, bouton de déclenchement, graphique et statut."""
from __future__ import annotations

from dash import dcc, html

from data.processing import DEFAULT_WEEKLY_AGG_MODE, WEEKLY_AGG_MODES

DEFAULT_LAT = 44.84
DEFAULT_LON = -0.58


def build_layout() -> html.Div:
    return html.Div(
        className="app-container",
        style={"maxWidth": "1100px", "margin": "0 auto", "padding": "24px", "fontFamily": "sans-serif"},
        children=[
            html.H1("Évolution de la température extérieure"),
            html.P(
                "Comparaison des 12 derniers mois glissants à l'historique complet "
                "disponible sur Open-Meteo, par lieu (latitude/longitude)."
            ),
            html.Div(
                style={"display": "flex", "gap": "12px", "alignItems": "flex-end", "flexWrap": "wrap"},
                children=[
                    html.Div(
                        [
                            html.Label("Latitude"),
                            dcc.Input(
                                id="lat-input",
                                type="number",
                                value=DEFAULT_LAT,
                                min=-90,
                                max=90,
                                step=0.01,
                                style={"display": "block"},
                            ),
                        ]
                    ),
                    html.Div(
                        [
                            html.Label("Longitude"),
                            dcc.Input(
                                id="lon-input",
                                type="number",
                                value=DEFAULT_LON,
                                min=-180,
                                max=180,
                                step=0.01,
                                style={"display": "block"},
                            ),
                        ]
                    ),
                    html.Div(
                        [
                            html.Label("Agrégation hebdomadaire"),
                            dcc.Dropdown(
                                id="agg-mode-dropdown",
                                options=[
                                    {"label": label, "value": value}
                                    for value, label in WEEKLY_AGG_MODES
                                ],
                                value=DEFAULT_WEEKLY_AGG_MODE,
                                clearable=False,
                                style={"width": "160px"},
                            ),
                        ]
                    ),
                    html.Button("Afficher / Rafraîchir", id="submit-button", n_clicks=0),
                ],
            ),
            html.Div(id="status-message", style={"marginTop": "12px", "color": "#555"}),
            dcc.Loading(
                type="circle",
                children=dcc.Graph(id="temperature-graph", style={"height": "600px", "marginTop": "16px"}),
            ),
        ],
    )
