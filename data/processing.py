"""Agrégation hebdomadaire, rotation de l'axe et statistiques historiques.

Toutes les fonctions prennent les dates de référence en paramètre explicite
(jamais date.today() en interne) pour rester facilement testables.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

WEEKS_PER_YEAR = 52
DEFAULT_VALUE_COL = "temperature_2m_mean"

WEEKLY_AGG_MODES = [
    ("mean", "Moyenne"),
    ("min", "Minimum"),
    ("max", "Maximum"),
]
DEFAULT_WEEKLY_AGG_MODE = "mean"
_VALID_WEEKLY_AGG_MODES = {mode for mode, _ in WEEKLY_AGG_MODES}

# Colonne journalière source à utiliser selon le mode d'agrégation choisi.
# Le maximum hebdomadaire doit venir du maximum journalier réel
# (temperature_2m_max, ex. pic de chaleur à 40°C), pas du maximum de la
# moyenne journalière (temperature_2m_mean) qui plafonne bien plus bas.
# Symétriquement pour le minimum.
AGG_MODE_VALUE_COLS = {
    "mean": DEFAULT_VALUE_COL,
    "min": "temperature_2m_min",
    "max": "temperature_2m_max",
}


def week_index(d: date) -> int:
    """Jour de l'année groupé en 52 blocs de 7 jours (0..51).

    Le dernier bloc absorbe le(s) jour(s) supplémentaire(s) de fin d'année
    (365e/366e jour). Comportement identique quelle que soit l'année.
    """
    doy = d.timetuple().tm_yday
    return min((doy - 1) // 7, WEEKS_PER_YEAR - 1)


def rotated_week_order(reference_date: date) -> list[int]:
    """Séquence des 52 week_index, se terminant par la semaine de reference_date."""
    cur = week_index(reference_date)
    return [(cur + 1 + i) % WEEKS_PER_YEAR for i in range(WEEKS_PER_YEAR)]


def axis_positions(reference_date: date) -> dict[int, int]:
    """week_index -> position affichée (0..51), pour reference_date donnée."""
    order = rotated_week_order(reference_date)
    return {w: i for i, w in enumerate(order)}


def week_index_label(w: int) -> str:
    """Étiquette lisible pour un week_index, sur une année de référence fixe."""
    d = date(2001, 1, 1) + timedelta(days=w * 7)
    return d.strftime("%d %b")


def weekly_aggregate(
    df: pd.DataFrame,
    date_col: str = "date",
    value_col: str | None = None,
    agg_mode: str = DEFAULT_WEEKLY_AGG_MODE,
) -> pd.DataFrame:
    """Agrège des données journalières en bins hebdomadaires par année.

    agg_mode contrôle la fonction appliquée aux valeurs journalières de
    chaque bin : "mean" (défaut), "min" ou "max". Sauf si value_col est
    explicitement fourni, la colonne source est déterminée par agg_mode via
    AGG_MODE_VALUE_COLS, de sorte que le minimum/maximum hebdomadaire soit
    calculé à partir du minimum/maximum journalier réel (temperature_2m_min/
    max), et non à partir de la moyenne journalière.

    Retourne un DataFrame avec les colonnes ['year', 'week_index',
    'temperature', 'count'] (count = nb de jours ayant contribué au bin,
    indépendant du mode d'agrégation choisi).
    """
    if agg_mode not in _VALID_WEEKLY_AGG_MODES:
        raise ValueError(
            f"agg_mode invalide : {agg_mode!r} (attendu : {sorted(_VALID_WEEKLY_AGG_MODES)})"
        )
    resolved_value_col = value_col or AGG_MODE_VALUE_COLS[agg_mode]

    if df.empty:
        return pd.DataFrame(columns=["year", "week_index", "temperature", "count"])

    d = df.copy()
    dates = pd.to_datetime(d[date_col])
    d["year"] = dates.dt.year
    d["week_index"] = dates.dt.date.map(week_index)

    grouped = (
        d.groupby(["year", "week_index"])
        .agg(
            temperature=(resolved_value_col, agg_mode),
            count=(resolved_value_col, "count"),
        )
        .reset_index()
    )
    return grouped


def build_historical_matrix(
    weekly_df: pd.DataFrame,
    reference_date: date,
    min_days_historical: int = 4,
    min_week_coverage: float = 0.9,
) -> pd.DataFrame:
    """Matrice année x position (0..51) des températures hebdomadaires historiques.

    Exclut l'année en cours (partielle), les bins avec trop peu de jours, et
    les années dont la couverture globale est insuffisante.
    """
    current_year = reference_date.year
    hist = weekly_df[weekly_df["year"] != current_year].copy()
    hist = hist[hist["count"] >= min_days_historical]

    if hist.empty:
        return pd.DataFrame(columns=range(WEEKS_PER_YEAR))

    positions = axis_positions(reference_date)
    hist["position"] = hist["week_index"].map(positions)

    matrix = hist.pivot_table(index="year", columns="position", values="temperature")
    matrix = matrix.reindex(columns=range(WEEKS_PER_YEAR))

    coverage = matrix.notna().sum(axis=1) / WEEKS_PER_YEAR
    matrix = matrix[coverage >= min_week_coverage]
    return matrix


def compute_stats(historical_matrix: pd.DataFrame) -> pd.DataFrame:
    """Moyenne et percentiles 5/95 par position, calculés à travers les années."""
    if historical_matrix.empty:
        empty = pd.DataFrame(
            {"position": range(WEEKS_PER_YEAR), "mean": np.nan, "p5": np.nan, "p95": np.nan}
        )
        return empty

    matrix = historical_matrix.reindex(columns=range(WEEKS_PER_YEAR))
    arr = matrix.to_numpy(dtype=float)

    with np.errstate(all="ignore"):
        mean = np.nanmean(arr, axis=0)
        p5 = np.nanpercentile(arr, 5, axis=0)
        p95 = np.nanpercentile(arr, 95, axis=0)

    return pd.DataFrame({"position": range(WEEKS_PER_YEAR), "mean": mean, "p5": p5, "p95": p95})


def build_current_series(weekly_df: pd.DataFrame, reference_date: date) -> pd.DataFrame:
    """Ligne des 12 derniers mois glissants, projetée sur l'axe tourné.

    Pour chaque position de l'axe, prend la donnée de l'année la plus
    récente disponible pour le week_index correspondant : ceci bascule
    naturellement entre l'année précédente et l'année en cours au niveau
    de la semaine courante, sans calcul explicite de fenêtre de dates.
    Aucun filtre min_days n'est appliqué (contrairement aux stats
    historiques), pour que la ligne aille au plus près d'aujourd'hui.
    """
    cur = week_index(reference_date)
    order = rotated_week_order(reference_date)
    lookup = weekly_df.set_index(["year", "week_index"])["temperature"]

    rows = []
    for pos, w in enumerate(order):
        year = reference_date.year if w <= cur else reference_date.year - 1
        temp = lookup.get((year, w), np.nan)
        rows.append({"position": pos, "week_index": w, "year": year, "temperature": temp})

    return pd.DataFrame(rows)
