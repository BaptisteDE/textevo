"""Cache fichier local (Parquet) pour les données météo par lieu.

Un fichier par couple (lat, lon) arrondi. Le fetch est incrémental dans les
deux sens :
- vers l'avant : ne re-télécharge qu'une petite fenêtre de recouvrement
  (pour absorber les révisions ERA5T -> ERA5) plus les jours manquants récents.
- vers l'arrière (backfill) : si le cache existant démarre après
  `history_start` demandé (ex. cache créé avec un historique plus court),
  complète automatiquement la période manquante en début d'historique.
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from data.open_meteo_client import DAILY_VARS, fetch_daily_temperature, latest_available_date

# Fenêtre de recouvrement re-téléchargée à chaque appel pour absorber les
# révisions tardives des données ERA5T -> ERA5 (finalisées).
OVERLAP_DAYS = 10


def cache_path(lat: float, lon: float, cache_dir: Path, precision: int = 2) -> Path:
    lat_r = round(lat, precision)
    lon_r = round(lon, precision)
    return cache_dir / f"weather_{lat_r:+.{precision}f}_{lon_r:+.{precision}f}.parquet"


def load_cache(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    try:
        df = pd.read_parquet(path)
    except Exception:
        return None
    if df.empty or "date" not in df.columns:
        return None
    if not set(DAILY_VARS).issubset(df.columns):
        # Cache écrit par une version antérieure (ex. sans temperature_2m_max/
        # min) : on l'ignore pour forcer un fetch complet et obtenir le schéma
        # à jour, plutôt que de garder silencieusement des colonnes manquantes.
        return None
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def save_cache(df: pd.DataFrame, path: Path) -> None:
    """Écriture atomique : fichier temporaire puis remplacement."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    df.to_parquet(tmp_path, index=False)
    os.replace(tmp_path, path)


def _merge(frames: list[pd.DataFrame]) -> pd.DataFrame:
    combined = pd.concat(frames, ignore_index=True)
    combined = combined.drop_duplicates(subset="date", keep="last")
    return combined.sort_values("date").reset_index(drop=True)


def get_weather_data(
    lat: float,
    lon: float,
    cache_dir: Path,
    history_start: date = date(1940, 1, 1),
    coord_precision: int = 2,
    today: date | None = None,
) -> pd.DataFrame:
    """Retourne les données journalières de température pour (lat, lon).

    Utilise le cache local si disponible et le complète (fetch incrémental,
    vers l'avant pour les jours récents et vers l'arrière si `history_start`
    demande une période antérieure à ce que le cache contient déjà) plutôt
    que de re-télécharger tout l'historique à chaque appel.
    """
    path = cache_path(lat, lon, cache_dir, coord_precision)
    target_end = latest_available_date(today)
    existing = load_cache(path)

    if existing is None or existing.empty:
        fresh = fetch_daily_temperature(lat, lon, history_start, target_end)
        if not fresh.empty:
            save_cache(fresh, path)
        return fresh

    frames = [existing]
    fetched_any = False

    cached_min = existing["date"].min().date()
    if history_start < cached_min:
        backfill = fetch_daily_temperature(lat, lon, history_start, cached_min - timedelta(days=1))
        if not backfill.empty:
            frames.append(backfill)
            fetched_any = True

    cached_max = existing["date"].max().date()
    new_start = max(cached_max - timedelta(days=OVERLAP_DAYS), history_start)
    if new_start <= target_end:
        forward = fetch_daily_temperature(lat, lon, new_start, target_end)
        if not forward.empty:
            frames.append(forward)
            fetched_any = True

    if not fetched_any:
        # Cache déjà à jour et complet compte tenu du délai de l'API.
        return existing

    merged = _merge(frames)
    save_cache(merged, path)
    return merged
