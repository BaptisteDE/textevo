"""Client HTTP pour l'API archive (historique) d'Open-Meteo.

API gratuite, sans clé : https://archive-api.open-meteo.com/v1/archive
Documentation : https://open-meteo.com/en/docs/historical-weather-api
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://archive-api.open-meteo.com/v1/archive"
# Les trois variables journalières nécessaires pour que chaque mode
# d'agrégation hebdomadaire (moyenne/min/max) reflète une grandeur physique
# réelle : le maximum hebdomadaire doit venir du maximum journalier réel
# (pic de chaleur), pas du maximum de la moyenne journalière.
DAILY_VARS = ("temperature_2m_mean", "temperature_2m_max", "temperature_2m_min")

# Délai connu de l'API archive (données ERA5) : les derniers jours ne sont
# pas encore disponibles. On se donne une marge de sécurité.
ARCHIVE_LAG_DAYS = 6


class OpenMeteoError(Exception):
    """Erreur définitive : requête invalide (4xx) ou échec après retries."""


def latest_available_date(today: date | None = None, lag_days: int = ARCHIVE_LAG_DAYS) -> date:
    """Dernière date pour laquelle l'API archive a raisonnablement des données."""
    return (today or date.today()) - timedelta(days=lag_days)


def _build_session(max_retries: int) -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=max_retries,
        backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def fetch_daily_temperature(
    lat: float,
    lon: float,
    start_date: date,
    end_date: date,
    session: requests.Session | None = None,
    max_retries: int = 3,
    timeout: float = 30.0,
) -> pd.DataFrame:
    """Récupère les températures journalières (moyenne, max, min) pour une plage de dates.

    Un seul appel HTTP couvre toute la plage demandée (l'API accepte des
    plages de plusieurs décennies) et récupère les trois variables à la fois.
    Retourne un DataFrame avec les colonnes ['date' (datetime64),
    'temperature_2m_mean', 'temperature_2m_max', 'temperature_2m_min'] (float).

    Lève OpenMeteoError si la requête échoue définitivement (coordonnées
    invalides, épuisement des tentatives, etc.).
    """
    if start_date > end_date:
        return pd.DataFrame(columns=["date", *DAILY_VARS])

    owns_session = session is None
    sess = session or _build_session(max_retries)
    try:
        params = {
            "latitude": lat,
            "longitude": lon,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "daily": ",".join(DAILY_VARS),
            "timezone": "UTC",
        }
        try:
            response = sess.get(BASE_URL, params=params, timeout=timeout)
        except requests.RequestException as exc:
            raise OpenMeteoError(f"Échec de la requête vers Open-Meteo : {exc}") from exc

        if response.status_code >= 400:
            raise OpenMeteoError(
                f"Open-Meteo a répondu {response.status_code} : {response.text[:300]}"
            )

        payload = response.json()
        daily = payload.get("daily")
        if not daily or "time" not in daily or any(var not in daily for var in DAILY_VARS):
            raise OpenMeteoError(f"Réponse Open-Meteo inattendue : {payload}")

        df = pd.DataFrame(
            {
                "date": pd.to_datetime(daily["time"]),
                **{var: daily[var] for var in DAILY_VARS},
            }
        )
        return df
    finally:
        if owns_session:
            sess.close()
