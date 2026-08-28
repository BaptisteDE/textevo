"""Construction de la figure Plotly : historique gris + moyenne/percentiles +
année en cours en rouge, toutes projetées sur le même axe hebdomadaire tourné.
"""
from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go

from data.processing import WEEKS_PER_YEAR, rotated_week_order, week_index_label


def build_figure(
    historical_matrix: pd.DataFrame,
    stats_df: pd.DataFrame,
    current_df: pd.DataFrame,
    reference_date: date,
    agg_mode_label: str = "Moyenne",
) -> go.Figure:
    order = rotated_week_order(reference_date)
    x_labels = [week_index_label(w) for w in order]
    x = list(range(WEEKS_PER_YEAR))

    fig = go.Figure()

    for year, row in historical_matrix.iterrows():
        fig.add_trace(
            go.Scatter(
                x=x,
                y=row.reindex(x).tolist(),
                mode="lines",
                line=dict(color="lightgray", width=1),
                name=str(year),
                showlegend=False,
                hoverinfo="skip",
            )
        )

    if not stats_df.empty:
        stats = stats_df.set_index("position").reindex(x)
        fig.add_trace(
            go.Scatter(
                x=x,
                y=stats["p95"].tolist(),
                mode="lines",
                line=dict(color="dimgray", width=1, dash="dot"),
                name="Percentile 95",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=x,
                y=stats["p5"].tolist(),
                mode="lines",
                line=dict(color="dimgray", width=1, dash="dot"),
                name="Percentile 5",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=x,
                y=stats["mean"].tolist(),
                mode="lines",
                line=dict(color="black", width=2),
                name=f"{agg_mode_label} historique",
            )
        )

    if not current_df.empty:
        current = current_df.set_index("position").reindex(x)
        fig.add_trace(
            go.Scatter(
                x=x,
                y=current["temperature"].tolist(),
                mode="lines",
                line=dict(color="red", width=3),
                name="12 derniers mois",
            )
        )

    fig.update_layout(
        xaxis=dict(
            tickmode="array",
            tickvals=list(range(0, WEEKS_PER_YEAR, 4)),
            ticktext=[x_labels[i] for i in range(0, WEEKS_PER_YEAR, 4)],
            title="Semaine",
        ),
        yaxis=dict(title=f"Température ({agg_mode_label.lower()}) (°C)"),
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(t=60, b=40, l=60, r=20),
    )
    return fig
